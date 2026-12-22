"""Authenticated loopback API: existing reads and scoped Developer LAB jobs."""
import data_center_api as center
import dev_api_core
from pathlib import Path
import hmac
import sqlite3
import json
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def reject_constant(_):
    raise ValueError("Non-finite JSON number")


class API:
    def __init__(self,root,*,port=0,discovery_file=None,enable_lab_write=False):
        root=Path(root)
        self.token=secrets.token_urlsafe(32)
        self.lab_token=secrets.token_urlsafe(32) if enable_lab_write else None
        self.file=Path(discovery_file) if discovery_file is not None else root/"LEO-API.json"
        try:
            from dev_api_lab import LabService, ROUTES
        except ModuleNotFoundError as e:
            if e.name!="dev_api_lab":
                raise
            self.lab,self.lab_routes=None,()
        else:
            self.lab=LabService(root)
            self.lab_routes=tuple((method,path) for method,path in ROUTES
                                  if self.lab_token or (method=="GET" and not path.startswith("/jobs/")))
        try:
            import dev_api_modules
        except ModuleNotFoundError as e:
            if e.name!="dev_api_modules":
                raise
            self.dev_modules=None
        else:
            self.dev_modules=dev_api_modules
        self.dev_routes=dict.fromkeys(self.lab_routes,"")
        if self.dev_modules:
            module_routes=self.dev_modules.ROUTES
            self.dev_routes.update(module_routes if isinstance(module_routes,dict) else dict.fromkeys(module_routes,""))
        self.data={}
        self.root=root
        self.analysis=(None, None, "unavailable")
        self.recording=None
        self.hub_panel=None
        self.capture=None
        self.live_match=None
        self.normal_menu_provider=None
        self.lock=threading.Lock()
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                self.request.settimeout(4)
                super().setup()
            def log_message(self,*_):
                pass
            def output(self,status,data):
                body=json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type","application/json; charset=utf-8")
                self.send_header("Content-Length",str(len(body)))
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.end_headers();self.wfile.write(body)
            def authorized(self,scope):
                if (self.headers.get_all("Host")!=[f"127.0.0.1:{owner.port}"] or
                        self.headers.get_all("Origin") is not None):
                    return False
                values=self.headers.get_all("Authorization")
                if not values or len(values)!=1:
                    return False
                auth=values[0].encode("utf-8")
                lab=bool(owner.lab_token and hmac.compare_digest(auth,("Bearer "+owner.lab_token).encode()))
                read=hmac.compare_digest(auth,("Bearer "+owner.token).encode())
                return ({"legacy":read,"read":read or lab,"lab":lab})[scope]
            def developer(self,method,route):
                route,_,query=route.partition("?")
                if len(query)>4096 or "#" in query or not re.fullmatch(r"/[A-Za-z0-9._/-]+",route):
                    return self.output(400,{"error":"invalid_developer_route"})
                body=None
                if method=="POST":
                    if not route.startswith("/lab/"):
                        return self.output(404,{"error":"unknown_endpoint"})
                    content_length=self.headers.get_all("Content-Length")
                    if self.headers.get_all("Transfer-Encoding") is not None:
                        return self.output(400,{"error":"unsupported_transfer_encoding"})
                    if not content_length or len(content_length)!=1 or not re.fullmatch(r"[0-9]{1,6}",content_length[0]):
                        return self.output(400,{"error":"invalid_content_length"})
                    length=int(content_length[0])
                    if length>131072:
                        return self.output(413,{"error":"request_too_large"})
                    if self.headers.get_content_type()!="application/json":
                        return self.output(415,{"error":"json_required"})
                    try:
                        raw=self.rfile.read(length)
                        if len(raw)!=length:
                            return self.output(400,{"error":"incomplete_request"})
                        body=json.loads(raw.decode("utf-8"), parse_constant=reject_constant)
                        if not isinstance(body,dict):
                            raise ValueError("JSON object required")
                    except (UnicodeError,ValueError,RecursionError,TimeoutError):
                        return self.output(400,{"error":"invalid_json"})
                result=dev_api_core.read(owner.root,route,owner.dev_routes) if method=="GET" and not query else None
                if result is None and owner.lab and not query:
                    result=owner.lab.dispatch(method,route,body)
                if result is None and owner.dev_modules and method=="GET":
                    result=owner.dev_modules.route(owner.root,route,query)
                return self.output(*(result or (404,{"error":"unknown_endpoint"})))
            def do_POST(self):
                if not self.path.startswith(dev_api_core.PREFIX+"/") or not self.authorized("lab"):
                    return self.output(403,{"error":"forbidden"})
                return self.developer("POST",self.path[len(dev_api_core.PREFIX):])
            def do_GET(self):
                if self.path.startswith(dev_api_core.PREFIX+"/"):
                    route=self.path[len(dev_api_core.PREFIX):]
                    if not self.authorized("lab" if route.startswith("/jobs/") else "read"):
                        return self.output(403,{"error":"forbidden"})
                    return self.developer("GET",route)
                if not self.authorized("legacy"):
                    return self.output(403,{"error":"forbidden"})
                with owner.lock:
                    model=owner.data
                    match=owner.live_match
                    revision, doc, state = owner.analysis
                    recording = owner.recording
                    panel = owner.hub_panel
                    capture = owner.capture
                fresh = match and time.monotonic()-match["at"]<=5
                live_payload = {k:v for k,v in match.items() if k!="at"} if fresh else None
                route=self.path
                if route=="/v1/offline/modules":
                    from offline_data4 import MODULES
                    return self.output(200,{"schema":"leo.offline.v1","modules":list(MODULES)})
                if re.fullmatch(r"/v1/offline/modules/[a-z]+",route):
                    from offline_data4 import projection
                    try:return self.output(200,projection(owner.root,route.rsplit("/",1)[1]))
                    except KeyError:return self.output(404,{"error":"unknown_offline_module"})
                    except (OSError,ValueError,TypeError,sqlite3.Error):
                        return self.output(503,{"error":"offline_source_unavailable"})
                blocked=route.split("?",1)[0].split("/")
                if route in ("/v1/squad","/v1/tactics"):
                    if owner.normal_menu_provider is None:
                        return self.output(503,{"error":"normal_fm_menu_source_unavailable"})
                    code, answer = owner.normal_menu_provider(route.rsplit("/",1)[1])
                    return self.output(code,answer)
                if (blocked[1:3]==["v1","match"] or
                    blocked[1:3]==["v1","data-center"] and len(blocked)>3 and blocked[3] in
                    {"live","capture","recording","panel"}):
                    return self.output(403,{"error":"outside_3d_only"})
                if re.fullmatch(r"/v1/player/[0-9]{1,9}",route):
                    return self.output(503,{"error":"normal_fm_menu_player_source_unavailable"})
                match=recording=panel=capture=live_payload=None
                paths=route.split("?",1)[0].split("/")
                if paths[1:4]==["v1","home","tools"] and len(paths)==5:
                    if paths[4] in ("get_squad","get_tactics"):
                        if owner.normal_menu_provider is None:
                            return self.output(503,{"error":"normal_fm_menu_source_unavailable"})
                        target="squad" if paths[4]=="get_squad" else "tactics"
                        code, answer = owner.normal_menu_provider(target)
                        return self.output(code, answer)
                    if paths[4] in ("get_match_capture","get_tracking","get_tactic_history"):
                        return self.output(403,{"error":"outside_3d_only"})
                if paths[1:3] in (["v1","home"],["v1","scouting"]):
                    from home_tools import StudioTools,route as tool_route
                    code,payload=tool_route(StudioTools(owner.root,revision,save_doc=doc,capture=capture),route)
                    with owner.lock:
                        changed=owner.analysis[0]!=revision
                    if changed:code,payload=409,{"error":"save_changed"}
                    self.output(code,payload)
                    return
                if paths[1:3]==["v1","data-center"]:
                    try:
                        code, payload = center.read(owner.root, route, revision, doc, recording, live_payload, state, panel=panel,capture=capture)
                    except (ValueError, OverflowError):
                        code,payload = 400,{"error":"invalid_query"}
                    with owner.lock:
                        changed = owner.analysis[0] != revision
                    if changed:
                        code,payload = 409,{"error":"save_changed"}
                    self.output(code,payload)
                    return
                if route=="/v1/status":
                    state=model.get("status",{"save":"loading","live":"unavailable"})
                    live=model.get("tactics")
                    if live and live.get("source")=="live" and time.time()-live["at_epoch"]>130:
                        state={**state,"live":"stale"}
                    self.output(200,{**state,"match_live":"readable" if fresh else "unavailable",
                                     "data_center":center.PREFIX,"home_tools":"/v1/home/tools",
                                     "scouting":"/v1/scouting/search"})
                elif route=="/v1/match/live":
                    if not match or time.monotonic()-match["at"]>5:self.output(503,{"error":"live_match_unavailable"})
                    else:self.output(200,{k:v for k,v in match.items() if k!="at"})
                elif route in {"/v1/squad","/v1/tactics"}:
                    entry=model.get(route.rsplit("/",1)[1])
                    if entry is None:
                        self.output(503,{"error":"source_unavailable"})
                    elif entry.get("source")=="live" and time.time()-entry["at_epoch"]>130:
                        self.output(200,{**entry,"stale":True})
                    else:
                        self.output(200,entry)
                elif re.fullmatch(r"/v1/player/[0-9]{1,9}",route):
                    p=model.get("players",{}).get(route.rsplit("/",1)[1])
                    self.output(200,p) if p else self.output(404,{"error":"not_in_current_squad"})
                else:
                    self.output(404,{"error":"unknown_endpoint"})
        self.server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
        self.port=self.server.server_port
        temp=self.file.with_name(self.file.name+"-"+secrets.token_hex(4)+".tmp")
        try:
            import os
            fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                origin=f"http://127.0.0.1:{self.port}"
                lease={"base_url":origin+"/v1","bearer_token":self.token,
                       "developer_base_url":origin+dev_api_core.PREFIX}
                if self.lab_token:
                    lease["lab_bearer_token"]=self.lab_token
                json.dump(lease,f,indent=2)
            temp.replace(self.file)
        except Exception:
            temp.unlink(missing_ok=True)
            self.server.server_close()
            raise
        threading.Thread(target=self.server.serve_forever,daemon=True,name="LEO localhost API").start()

    def publish(self,data):
        with self.lock:
            self.data=data

    def select_analysis(self, revision):
        with self.lock:
            if self.analysis[0] != revision:
                self.data={}
                self.analysis=(revision,None,"reading" if revision else "unavailable")
                self.recording=None
                self.hub_panel=None
                self.capture=None
                self.live_match=None

    def publish_analysis(self, revision, doc, state="available"):
        with self.lock:
            if revision is not None and revision==self.analysis[0]:
                if doc is not None or self.analysis[1] is None:
                    self.analysis=(revision,doc,state)

    def publish_recording(self, revision, recording):
        return  # The normal-menu edition does not accept 3D sources.

    def publish_capture(self, revision, capture):
        return  # The normal-menu edition does not accept 3D sources.

    def publish_panel(self, revision, panel):
        with self.lock:
            if revision is not None and revision==self.analysis[0]:
                self.hub_panel=panel

    def publish_live(self,match):
        return  # The normal-menu edition does not accept 3D sources.

    def close(self):
        try:
            lease=json.loads(self.file.read_text(encoding="utf-8"))
            if lease.get("bearer_token")==self.token:
                self.file.unlink()
        except (OSError,ValueError):
            pass
        self.server.shutdown()
        self.server.server_close()
        if self.lab is not None:
            self.lab.close()

def model(team,cover,scout_rows,live=None,state="unavailable"):
    """Build snapshots with source/date per endpoint and no suggested bits posing as native inputs."""
    import role_panel as roles
    from team_source import board
    parts={"club":team["club"],"save_date":cover.get("date"),"game_build":cover.get("build"),
           "source":"save"}
    players={}
    roster=[]
    for p in scout_rows:
        row={k:p[k] for k in ("n","name","position","age","ca","pa")}
        roster.append(row)
        players[str(p["n"])]={**parts,**row,"attributes":roles.attributes(p["raw"])}
    result={"squad":{**parts,"players":roster},"players":players,
            "status":{"save":"readable","live":state,"available":["squad"],
                      "not_read_by_api":["training","unverified_player_heatmaps"]}}
    plans=live["plans"] if live else team["tactics"]
    if not plans:
        return result
    payload=[]
    roster_num={p["n"]:p for p in roster}
    for tactic in plans:
        starter=tactic["live_picks"] if live else []
        by={p["slot"]:p for p in starter}
        line={"name":tactic["name"],"mentality":tactic["mentality"],"lineup_alignment":"live" if live else "unknown_save_tactic",
              "phases":{}}
        for phase in ("ip","oop"):
            slots,_=board(tactic,phase)
            role_keys={item["name"]:k for (ph,k),item in roles.catalog().items() if ph==phase}
            public=[]
            for q in slots:
                p=by.get(q["pick"])
                name=p["name"] if p else None
                n=p["n"] if p else None
                attrs=players[str(n)]["attributes"] if n in roster_num else None
                k=role_keys.get(q["role"])
                score=roles.fit(attrs,phase,k) if attrs is not None and k else None
                public.append({"slot":q["slot"]+1,"position":q["pos"],"role":q["role"],"player":name,
                               "player_id":n,"role_fit_20":score})
            line["phases"][phase]={"slots":public,
                "position_coverage":sum(bool(q["position"]) for q in public),
                "role_coverage":sum(bool(q["role"]) for q in public)}
        payload.append(line)
    entry={"club":team["club"],"source":"live" if live else "save",
           "game_date":live["date"] if live else cover.get("date"),"tactics":payload,
           "fit_basis":"LEO-Bewertung aus Attributen im Save, kein FM-Rollenwert.",
           "stale":bool(live and state!="readable")}
    if live:
        timestamp=live["at_epoch"]
        entry.update(at_epoch=timestamp,observed_at=datetime.fromtimestamp(timestamp,timezone.utc).isoformat())
    else:
        entry["saved_selections"]=team["picks"]
    result["tactics"]=entry
    result["status"]["available"].append("tactics")
    return result

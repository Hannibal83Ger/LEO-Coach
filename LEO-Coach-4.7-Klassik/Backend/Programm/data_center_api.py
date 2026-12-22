"""Read-only public projection of the native Data Center's local sources."""
import hashlib
import json
import re
from urllib.parse import parse_qs, urlsplit

PREFIX = "/v1/data-center"
MATCH = re.compile(PREFIX + r"/match/([0-9a-f]{64})(?:/(shots|passes|crosses|actions|paths|maps))?")
RECORD = re.compile(PREFIX + r"/recording(?:/(events|frames))?")
DEFAULT_LIMIT = 50
MAX_LIMIT = 100


def fixture_ref(game):
    return hashlib.sha256(json.dumps(game["key"], separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def page(rows, offset, limit):
    end = offset+limit
    return {"total": len(rows), "offset": offset, "rows": rows[offset:end],
            "next_offset": end if end < len(rows) else None}


def params(query, allowed):
    q = parse_qs(query, keep_blank_values=True, max_num_fields=4)
    if set(q)-allowed or any(len(values)!=1 for values in q.values()):
        raise ValueError("invalid_query")
    def number(key, default, lo, hi):
        val = q.get(key, [str(default)])[0]
        if not re.fullmatch(r"[0-9]{1,6}", val) or not lo<=int(val)<=hi:
            raise ValueError("invalid_query")
        return int(val)
    side = q.get("side", ["own"])[0]
    if side not in ("own", "other"):
        raise ValueError("invalid_query")
    return number("offset",0,0,500000), number("limit",DEFAULT_LIMIT,1,MAX_LIMIT), side


def scene_source(game):
    if not game.get("retained_events"):
        return "unavailable"
    return "local_event_archive" if game.get("scene_source") else "save"


def match_summary(game):
    return {"ref":fixture_ref(game), "date":game["date"], "competition":game.get("competition"),
            "opponent":game.get("opponent"), "venue":game.get("own_side"),
            "score":{"own":game["gf"],"other":game["ga"]},
            "reports":{"own":game.get("own") is not None,"other":game.get("other") is not None},
            "event_source":scene_source(game), "position_paths":len(game.get("event_paths") or {})}


def read(root, route, revision, doc, recording, live, state, *, panel=None, capture=None):
    url = urlsplit(route)
    path, query = url.path, url.query
    if path == PREFIX:
        params(query, set())
        return 200, {"source_policy":"separate_no_implicit_merge",
            "save":{"state":"available" if doc is not None else state,
                    "date":(doc or {}).get("date"),"build":(doc or {}).get("build")},
            "archive":{"state":"fixture_pinned_only","access":PREFIX+"/match/{ref}"},
            "fm_maps":{"state":"check_per_fixture","access":PREFIX+"/match/{ref}/maps"},
            "capture":{"state":"available" if capture else "unavailable","access":PREFIX+"/capture"},
            "recording":{"state":"available" if recording else "unavailable","access":PREFIX+"/recording"},
            "live":{"state":"available" if live else "unavailable","access":"/v1/match/live"},
            "rendered_panel":{"state":"available" if panel else "unavailable","access":PREFIX+"/panel",
                              "scope":"imported_display_report_not_fixture_bound"},
            "matches":PREFIX+"/matches"}
    if path == PREFIX+"/panel":
        params(query,set())
        return (200,panel) if panel else (503,{"error":"rendered_panel_unavailable"})
    if path == PREFIX+"/live":
        params(query,set())
        return (200,live) if live else (503,{"error":"live_match_unavailable"})
    native = re.fullmatch(PREFIX+r"/capture(?:/(players|tactics|events|shots|crosses|assists|routes))?",path)
    if native:
        kind = native[1]
        allowed={"offset","limit"} if kind else set()
        offset,limit,_ = params(query, allowed | ({"uid","phase"} if kind=="routes" else set()))
        if not capture:
            return 503, {"error":"capture_unavailable"}
        base = {k:v for k,v in capture.items() if k not in ("events","players","tactics")}
        if not kind:
            return 200, base | {"counts":{k:len(capture[k]) for k in ("events","players","tactics")},
                                "children":["players","events","shots","crosses","assists","tactics","routes"]}
        if kind=="routes":
            q=parse_qs(query,keep_blank_values=True,max_num_fields=4)
            uid=q.get("uid",[""])[0]
            phase=q.get("phase",["all"])[0]
            if not re.fullmatch(r"[1-9][0-9]{0,15}",uid) or phase not in ("all","MB","OB","unknown"):
                raise ValueError("invalid_query")
            hits=[p for p in capture["players"] if p.get("uid")==int(uid)]
            if len(hits)!=1:return 404,{"error":"capture_player_unavailable"}
            rows=[r for r in hits[0].get("routes",()) if phase=="all" or r[3]==phase]
            base |= {"uid":int(uid),"phase":phase,"direction":"archive_axes_only"}
        elif kind=="players":
            rows=[{k:v for k,v in p.items() if k!="routes"} | {"route_segments":len(p.get("routes",()))} for p in capture["players"]]
        elif kind in capture:
            rows = capture[kind]
        else:
            accept = {"shots":lambda e:1<=e["type"]<=5, "crosses":lambda e:12<=e["type"]<=17,
                      "assists":lambda e:e["assistMarker"]}[kind]
            rows = [e for e in capture["events"] if accept(e)]
        return 200, base | {"kind":kind} | page(rows,offset,limit)
    rec = RECORD.fullmatch(path)
    if rec:
        offset, limit, _ = params(query, {"offset","limit"} if rec[1] else set())
        if not recording: return 503, {"error":"recording_unavailable"}
        base = {"source":"completed_recording",**{k:recording[k] for k in ("match","date","own","home","away","frame_ticks")}}
        if rec[1]:
            return 200, base | {"kind":rec[1]} | page(recording[rec[1]],offset,limit)
        return 200, base | {"event_count":len(recording["events"]),
                            "position_count":len(recording["frames"]),
                            "frame_fields":["tick","clock","period","side","player","phase","x","y"],
                            "players":[{"side":s,"id":p,"name":n} for (s,p),n in recording["names"].items()]}
    match = MATCH.fullmatch(path)
    if not match and path not in (PREFIX+"/matches", PREFIX+"/season"):
        return 404, {"error":"unknown_endpoint"}
    keys = {"offset","limit"}
    if match:
        keys = set() if not match[2] else {"side"} if match[2]=="maps" else {"offset","limit"}
        if match[2] not in ("maps","paths",None): keys.add("side")
    offset, limit, side = params(query, keys)
    if doc is None: return 503, {"error":"save_analysis_unavailable","state":state}
    base = {"source":"save","save_date":doc.get("date"),"build":doc.get("build")}
    if path == PREFIX+"/matches":
        return 200, base | page([match_summary(g) for g in doc["games"]],offset,limit)
    if path == PREFIX+"/season":
        return 200, base | page(doc.get("season") or [],offset,limit)
    game = next((g for g in doc["games"] if fixture_ref(g)==match[1]),None)
    if game is None: return 404, {"error":"fixture_not_in_selected_save"}
    kind = match[2]
    base |= {"fixture":match_summary(game)}
    if not kind:
        return 200, base | {"own":game.get("own"),"other":game.get("other"),
                            "player_reports":game.get("players",[]),"event_players":game.get("event_players",{}),
                            "children":["shots","passes","crosses","actions","paths","maps"]}
    if kind == "maps":
        from fm_retained_maps import load, heat, edges, average_xy
        try:
            packet = load(root,revision,game)
            row = (packet or {}).get("reports",{}).get((game.get("team_id" if side=="own" else "opponent_id"),None))
            if not row: return 503, {"error":"fm_maps_unavailable"}
            return 200, base | {"source":"verified_fm_map_packet", "side":side, "heatmap":heat(row),
                                "pass_edges":edges(row), "average_positions":average_xy(row)}
        except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError):
            return 503, {"error":"fm_maps_invalid"}
    source = scene_source(game)
    if source=="unavailable": return 503, {"error":"fixture_events_unavailable"}
    if kind=="paths":
        paths = game.get("event_paths") or {}
        rows = [{"path":pid,"samples":p["count"],"first_clock":p["first_clock"]}
                for pid,p in sorted(paths.items(), key=lambda item:int(item[0]))]
        return 200, base | {"source":source,"projection":"inventory_only","player_and_scale_verified":False} | page(rows,offset,limit)
    group = game.get("retained_crosses") if kind=="crosses" else game["retained_events"].get(kind)
    if group is None: return 503, {"error":"event_category_unavailable"}
    return 200, base | {"source":source,"side":side,"kind":kind} | page(group.get(side,[]),offset,limit)

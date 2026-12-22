"""Developer-only read projection from the existing offline LEO stores."""
from functools import lru_cache
import json
import re
from pathlib import Path
import sqlite3

from offline_data4 import MODULES, projection
from source_plan341 import accepted

PREFIX = "/api/v1"
VERSION = "1.0.0"
SCHEMA = "leo.developer.v1"
ROUTES = {("GET", "/" + k): v for k,v in {
    "health":"Process health (does not require a snapshot)",
    "status":"Offline source and edition status",
    "version":"Application and API version",
    "modules":"Readable module inventory",
    "capabilities":"Access scopes and restrictions",
    "reader":"Reader metadata for the accepted snapshot",
    "coverage":"Field coverage of stored tactics and selection",
    "tactics":"Stored tactics with both phases, roles and evidence",
    "lineup":"Persisted starters and substitutes",
    "roles":"German FM27 role catalogue",
    "openapi.json":"OpenAPI document for the mounted Developer API",
}.items()}
ROUTES.update({("GET","/reader/coverage"):ROUTES["GET","/coverage"]})
ALIASES = {
    "/reader/status":"/reader", "/roles/dictionary":"/roles",
    "/roles/unknown":"/roles/unknown", "/roles/conflicts":"/roles/conflicts",
    "/roles/evidence":"/roles/evidence", "/roles/coverage":"/roles/coverage",
    "/lineup/starters":"/lineup", "/lineup/substitutes":"/lineup", "/lineup/bench":"/lineup",
    "/snapshots":"/snapshots/current", "/snapshots/current":"/snapshots/current",
    "/diagnostics":"/diagnostics", "/diagnostics/errors":"/diagnostics",
    "/diagnostics/warnings":"/diagnostics",
}
TACTIC_PARTS=("formation","in-possession","out-of-possession","roles","instructions",
              "player-instructions","raw","unknown","synergy")
ROUTES.update({("GET",path):"Offline reader projection" for path in ALIASES})
ROUTES.update({("GET","/tactics/{id}"+suffix):"Stored tactic projection; id is its stored index"
               for suffix in ("",)+tuple("/"+p for p in TACTIC_PARTS)})
TACTIC_ROUTE = re.compile(r"/tactics/([0-9]{1,6})(?:/([a-z-]+))?$")

SOURCE_KEYS = ("game_date","build","saved_at","captured_at","reader","adapter")
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, sqlite3.Error)

@lru_cache(maxsize=1)
def catalogue():
    return json.loads((Path(__file__).parent/"astra_roles"/"Rollen-DE.json").read_bytes())

@lru_cache(maxsize=1)
def role_evidence():
    doc=json.loads((Path(__file__).parent/"astra_roles"/"Rollen-LAB-FM27.json").read_bytes())
    # Only the public evidence fields from the shipped mapping, never local LAB paths.
    return {"build":doc["build"],"rows":[
        {**{k:r[k] for k in ("id","phase","mask","role_key")},
         "evidence":[{k:e[k] for k in ("kind","tactic","slot","abbreviation") if k in e}
                     for e in r["evidence"]]} for r in doc["rows"]]}

def _tactic_detail(t,part):
    slots=t["display"]["slots_by_mb_identity"]
    if part is None:
        return t
    if part in ("in-possession","out-of-possession"):
        ph={"in-possession":"mb","out-of-possession":"ob"}[part]
        return [s[ph] for s in slots]
    if part=="synergy":
        return t["synergy"]
    if part=="formation":
        return {"slot_mapping_mb_to_ob":t["display"]["slot_mapping_mb_to_ob"],
                "slots":[{ph:{"slot":s[ph+"_slot"],"positions":s[ph]["positions"]} for ph in ("mb","ob")} for s in slots]}
    if part=="instructions":
        return {k:v for k,v in t["display"].items() if k.startswith(("mentality","team_instruction"))}
    if part=="player-instructions":
        fields=("physical_slot","individual_instruction_count","individual_instruction_units_raw","role_decoder")
    elif part=="roles":
        fields=("physical_slot","role_label","role_evidence","role_raw_decimal","role_decoder")
    elif part=="raw":
        return t["display"]  # Keep the existing safe display projection, not raw save bytes.
    elif part=="unknown":
        return [{"phase":ph,"slot":s[ph+"_slot"],"role_raw_decimal":s[ph]["role_raw_decimal"],
                 "positions":s[ph]["positions"],"role_label":s[ph]["role_label"]}
                for s in slots for ph in ("mb","ob")
                if s[ph]["role_label"].endswith("?") or any(p.get("status")!="mapped_known_position" for p in s[ph]["positions"])]
    else:
        raise ValueError("Unsupported section")
    return [{ph:{k:s[ph].get(k) for k in fields} for ph in ("mb","ob")} for s in slots]

def openapi(lab_routes=()):
    paths={}
    entries=list(ROUTES.items())
    items=lab_routes.items() if isinstance(lab_routes,dict) else ((key,"") for key in lab_routes)
    entries.extend(items)
    import re
    for (method,path),desc in entries:
        scope="LAB" if method=="POST" or path.startswith("/jobs/") else "READ"
        operation={"summary":desc or path,"security":[{"labBearer" if scope=="LAB" else "readBearer":[]}],
                   "x-leo-scope":scope,"responses":{"200":{"description":"Result"},
                       "403":{"description":"Invalid authorization or loopback origin"},
                       "404":{"description":"Unknown route or resource"},
                       "503":{"description":"Required local data unavailable"}}}
        if method=="POST":
            operation["requestBody"]={"required":True,"content":{"application/json":{"schema":{"type":"object"}}}}
            operation["responses"]["202"]={"description":"LAB job accepted"}
        params=re.findall(r"\{([^}]+)\}",path)
        if params:
            operation["parameters"]=[dict(name=p,**{"in":"path"},required=True,schema={"type":"string"}) for p in params]
        paths.setdefault(path,{})[method.lower()]=operation
    return {"openapi":"3.1.0","info":{"title":"LEO Coach Developer API","version":VERSION},
            "servers":[{"url":PREFIX}],"paths":paths,"components":{"securitySchemes":{
                "readBearer":{"type":"http","scheme":"bearer"},
                "labBearer":{"type":"http","scheme":"bearer"}}}}

def _source(doc):
    return {key:doc.get("source",{}).get(key) for key in SOURCE_KEYS}

def _phase(t,source,team):
    from astra_roles.adapter import individual_candidates,position_roles
    from astra_tactic_candidates import hypotheses
    from role_synergy41 import evaluate
    from manual_tactics import visible_roles
    build=source.get("build")
    decoded=individual_candidates(t,source,team)
    cross={}
    for ph in ("mb","ob"):
        cross[ph]=position_roles(decoded,ph,visible_roles(t,build,ph))
    records=[]
    decoder_rows={(r["phase"],r["slot"]):r for r in decoded["slots"]}
    for pair in t["display"]["slots_by_mb_identity"]:
        record={k:pair[k] for k in ("mb_slot","ob_slot")}
        for ph in ("mb","ob"):
            row=dict(pair[ph])
            label,verification=cross[ph][pair[ph+"_slot"]+1]
            row.update(role_label=label, role_evidence=verification,
                       role_raw_decimal=str(row["role_raw"]),
                       role_decoder=decoder_rows.get((ph,pair[ph+"_slot"])))
            record[ph]=row
        records.append(record)
    try:
        trial=hypotheses(t,build)
    except (ValueError,TypeError,KeyError):
        trial=[]
    return dict(identity=t["identity"], display={**t["display"],"slots_by_mb_identity":records,
                "team_instruction_test_candidates":[r for r in trial if r["candidates"]]},
                team_standards=t.get("team_standards"),decoder_status=decoded["status"],
                synergy=evaluate(t,source,team,decoded))

def read(root,path,lab_routes=()):
    target=TACTIC_ROUTE.fullmatch(path)
    if target and target[2] is not None and target[2] not in TACTIC_PARTS:
        return None
    if ("GET",path) not in ROUTES and not target:
        return None
    requested=path
    path=ALIASES.get(path,path)
    if path=="/openapi.json":
        return 200,openapi(lab_routes)
    if path=="/health":
        return 200,{"schema":SCHEMA,"state":"ok"}
    if path=="/version":
        return 200,{"schema":SCHEMA,"developer_api":VERSION,"leo_coach":"4.8.5","edition":"woelkchen-design"}
    if path=="/modules":
        return 200,{"schema":SCHEMA,"modules":list(MODULES),"developer":["reader","coverage","tactics","lineup","roles","lab"],
                    "views":{"klubzentrale":"/club/dashboard","aufstellung":"/lineup","taktik":"/tactics","data_center":"/archive/matches","training":"/training","standards":"/standards","scouting":"/scouting","gem":"/gem/status","mystic":"/mystic/status","verlauf":"/career/snapshots","daten":"/database/status"}}
    if path=="/capabilities":
        return 200,{"schema":SCHEMA,"offline":True,"sync":"accepted_save_snapshot_only",
                    "live_process":False,"ai":False,"local_training_pilot":"explicit_loopback_only","fm_save_writes":False,
                    "scopes":["READ","LAB"] if ("POST","/lab/experiments") in lab_routes else ["READ"],
                    "lab_writes_enabled":("POST","/lab/experiments") in lab_routes}
    try:
        if path=="/roles":
            roles=catalogue()
            return 200,{"schema":SCHEMA,"role_count":len(roles),"language":"de","roles":roles}
        if path in ("/roles/coverage","/roles/evidence","/roles/conflicts","/roles/unknown"):
            ev=role_evidence()
            known={r["id"] for r in ev["rows"]}
            counts={}
            for r in ev["rows"]:
                counts.setdefault((r["phase"],r["mask"],r["role_key"]),set()).add(r["id"])
            status={"schema":SCHEMA,"build":ev["build"]}
            if path=="/roles/coverage":
                return 200,{**status,"role_count":len(catalogue()),"verified_roles":len(known),
                            "observed_combinations":len(counts)}
            if path=="/roles/evidence":
                return 200,{**status,"rows":ev["rows"]}
            if path=="/roles/unknown":
                return 200,{**status,"scope":"catalogue_only","rows":sorted(set(catalogue())-known)}
            conflicts=[{"phase":p,"mask":m,"role_key":k,"ids":sorted(c)} for (p,m,k),c in counts.items() if len(c)>1]
            return 200,{**status,"scope":"shipped_evidence","rows":conflicts}
        if path=="/tactics" or target:
            view=projection(root,"tactics")
            # This projection binds metadata, selection and tactics to a single accepted snapshot.
            tactics=[_phase(t,view["source"],view["team"]) for t in view["rows"]]
            if target:
                tactic=next((x for x in tactics if x["identity"]["stored_index"]==int(target[1])),None)
                if tactic is None:
                    return 404,{"error":"unknown_tactic_id"}
                return 200,{"schema":SCHEMA,"source":view["source"],"identity":tactic["identity"],
                            "data":_tactic_detail(tactic,target[2])}
            return 200,{"schema":SCHEMA,"state":"available","source":view["source"],"team":view["team"],"tactics":tactics,
                        "active_index":view["active_index"],"active_source":view["active_source"]}
        doc=accepted(root)
        source=_source(doc)
        team=doc.get("team")
        payload={"schema":SCHEMA,"state":"available","source":source,"team":team}
        if path=="/status":
            return 200,{**payload,"mode":"offline","developer_api":VERSION}
        if path=="/reader":
            return 200,{**payload,"source_type":"accepted_save_snapshot","live_reader":False}
        if path=="/snapshots/current":
            from manual_tactics import snapshot_id
            snapshot={**payload,"id":snapshot_id(doc),"kind":"current_accepted_snapshot"}
            return 200,snapshot if requested!="/snapshots" else {"schema":SCHEMA,"scope":"current_only","rows":[snapshot]}
        if path=="/diagnostics":
            warnings=[]
            if doc.get("standards_error"):
                warnings.append("standards_reader_unavailable")
            return 200,{**payload,"warnings":warnings,"errors":[]}
        if path=="/lineup":
            selection=doc["stored_selection"]
            key={"/lineup/starters":"starters","/lineup/substitutes":"substitutes","/lineup/bench":"substitutes"}.get(requested)
            if key:
                return 200,{**payload,"selection_kind":key,"rows":selection[key]}
            return 200,{**payload,"selection":selection,
                        "active_tactic_inferred":False}
        if path in ("/coverage","/reader/coverage"):
            rows=doc["stored_selection"]
            display_rows=[]
            for t in doc["tactics"]:
                slots=t["display"]["slots_by_mb_identity"]
                counts={}
                for ph in ("mb","ob"):
                    counts[ph]={"slots":len(slots),
                        "position_codes":sum(s[ph].get("position_mask_raw") is not None for s in slots),
                        "role_codes":sum(s[ph].get("role_raw") is not None for s in slots),
                        "individual_settings_blocks":sum(bool(s[ph].get("individual_instruction_units_raw")) for s in slots)}
                display_rows.append({"identity":t["identity"],"phases":counts})
            return 200,{**payload,"tactic_count":len(doc["tactics"]),"starters":len(rows["starters"]),
                        "substitutes":len(rows["substitutes"]),"tactics":display_rows}
    except READ_ERRORS:
        fail={"schema":SCHEMA,"state":"unavailable","error":"offline_source_unavailable"}
        if path=="/status":
            return 200,{**fail,"mode":"offline","developer_api":VERSION}
        return 503,fail

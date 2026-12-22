"""Offline tactic/selection projection with source evidence and explicit manual choice."""
from contextlib import closing
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from leo_universal_reader import db_open,status,page
from snapshot_translate import translate
from astra_tactic_candidates import team_bytes,hypotheses

from astra_roles.adapter import individual_candidates

def read_all(db,table,team):
    if not table:return []
    at=0;rows=[]
    while True:
        p=page(db,table,after=at,limit=250,uid=team,key="team_id")
        if p["state"] not in ("available","partial","empty"): return []
        rows.extend(p["records"])
        at=p["next_after"]
        if at is None:return rows

def project(db,team,manual=None):
    info=status(db)
    version=info["source"].get("build")
    sources={x["name"]:{"state":x["state"],"rows_in_catalog":x["row_count"]} for x in info["datasets"]}
    out={"schema":"leo.offline-tactics.v1","source":info["source"],"team_id":team,"datasets":sources,
         "saved_selection":{"starters":[],"substitutes":[],"relation_to_tactic":"not_evidenced"},
         "active_tactic":{"state":"unknown_from_save","index":None},"tactics":[],"standards":[]}
    starters=out["saved_selection"]["starters"]
    subs=out["saved_selection"]["substitutes"]
    for row in read_all(db,"selections",team):
        (subs if row.get("substitute") is True else starters).append(row)
    for group in (starters,subs):group.sort(key=lambda x:x["slot"])
    club_ids={x["club_uid"] for x in starters+subs if type(x.get("club_uid")) is int}
    for row in read_all(db,"tactics",team):
        try:t=translate(row,[])
        except (ValueError,TypeError,KeyError):
            out["tactics"].append({"identity":{"team_id":team,"stored_index":row.get("index"),"native_name":row.get("name")},
                 "status":"raw_only_unverified_layout","native_record":row})
            continue
        b=team_bytes(t)
        t["team_flags_raw_06_16_le_hex"]=hex(int.from_bytes(b[6:17],"little"))
        t["candidate_instructions"]=hypotheses(t,version)
        style=t["native_record"]["unknown"].get("style_code")
        t["style"]={"raw":style,"candidate":"individuell" if style==0x4E554C4C else None,"status":"unconfirmed"}
        for pair in t["display"]["slots_by_mb_identity"]:
            for ph in ("mb","ob"):
                x=pair[ph]; mask=x["position_mask_raw"]
                x["separate_column_flag_bits"]=[n for n in (20,21) if mask&(1<<n)]
                x["base_position_mask"]=mask&~((1<<20)|(1<<21))
            pair["mb"]["schematic_side_hint"]=None
            if version=="27.2.1+2536568":
                with_ball=[x["code"] for x in pair["mb"]["positions"]]
                without=[x["code"] for x in pair["ob"]["positions"]]
                if (with_ball,without) in (([5],[2]),([6],[3])):
                    pair["mb"]["schematic_side_hint"]={"side":"right" if without==[2] else "left",
                       "status":"provisional_from_linked_ob_slot","verified_mb_position":False}
        t["individual_decoder"]=individual_candidates(t,info["source"],{
            "team_id":team,
            "club_uid":next(iter(club_ids)) if len(club_ids)==1 else None
        })
        out["tactics"].append(t)
    out["standards"]=read_all(db,"set_pieces",team)
    if manual is not None:
        chosen=[t for t in out["tactics"] if t["identity"]["stored_index"]==manual]
        if len(chosen)!=1:raise ValueError("Keine eindeutige Taktik für diesen Haken.")
        out["active_tactic"]={"state":"user_marked_not_read_from_save","index":manual,
                               "name":chosen[0]["identity"]["native_name"]}
    return out

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("catalog",type=Path);p.add_argument("team",type=int)
    p.add_argument("--manual-tactic",type=int)
    args=p.parse_args()
    with closing(db_open(args.catalog)) as db:
        doc=project(db,args.team,args.manual_tactic)
    print(json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=2))

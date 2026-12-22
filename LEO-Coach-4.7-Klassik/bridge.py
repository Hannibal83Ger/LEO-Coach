"""Read the verified 3.2 SQLite snapshot for the new native UI; never writes."""
from contextlib import closing
from datetime import datetime
import json,sqlite3,sys
from pathlib import Path
src=Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(Path(__file__).resolve().parent/"Backend"/"Programm"))
import manual_tactics as mt
from source_plan341 import accepted
from wolke_store import career_key,club_profile
import tactic_save_fallback as sf
from astra_tactic_candidates import hypotheses, display_label
sys.path.append(str(Path(__file__).resolve().parent.parent/"LEO-Offline-Reader-0.4-Entwurf"))
from astra_roles.adapter import individual_candidates,position_roles
from role_synergy41 import evaluate as synergy_report, display as synergy_display
try:doc=accepted(src.parent)
except ValueError:
    if len(sys.argv)>2:raise
    print(json.dumps(dict(club="Noch kein bestätigter Taktikstand",day="–",stamp="–",build="FM27",
                          revision="no_tactics",chosen=-1,xi=[],bench=[],tactics=[]),ensure_ascii=True))
    raise SystemExit(0)
if len(sys.argv)>2:
    if len(sys.argv)!=6 or sys.argv[2]!="--mark" or sys.argv[5] not in ("0","1"):
        raise ValueError("Unzulässige Taktik-Auswahl")
    if mt.snapshot_id(doc)!=sys.argv[3]:
        raise ValueError("Der Save-Puffer hat sich geändert. Bitte neu laden.")
    index=int(sys.argv[4])
    if not 0<=index<len(doc["tactics"]):
        raise ValueError("Taktik-Auswahl außerhalb des Save-Stands")
    mt.choose(src.parent,doc,doc["tactics"][index],sys.argv[5]=="1")
picks=doc["stored_selection"]
players={q["slot"]+1:q["player_name"] for q in picks["starters"] if q.get("player_name")}
with closing(sqlite3.connect(src.as_uri()+"?mode=ro",uri=True)) as db:
    has=db.execute("select 1 from sqlite_master where name='manual_active_tactics'").fetchone()
    mark=db.execute("select tactic_id from manual_active_tactics where snapshot_id=?",(mt.snapshot_id(doc),)).fetchone() if has else None
chosen=next((i for i,t in enumerate(doc["tactics"]) if mark and mt.tactic_id(t)==mark[0]),-1)
def tactic(t):
    view=sf.tactics_rows(t)
    shapes={}
    decoded=individual_candidates(t,doc["source"],doc["team"])
    slot_options={(r["phase"],r["slot"]+1):[
        "⚑ "+name+" · "+v["art"]+": "+" / ".join(v["kandidaten"])
        for name,v in r["anweisungen_hypothese"].items()
    ] for r in decoded["slots"]}

    for phase in ("mb","ob"):
        title="Taktik: Mit Ball" if phase=="mb" else "Taktik: Ohne Ball"
        labels=position_roles(decoded,phase,mt.visible_roles(t,doc["source"]["build"],phase))
        by={a[phase+"_slot"]+1:a["mb_slot"]+1 for a in t["display"]["slots_by_mb_identity"]}
        shapes[phase]=[{"slot":q["slot"],"pos":q.get("position"),"role":labels[q["slot"]][0],
                        "x":q.get("x"),"y":q.get("y"),"starter":players.get(by[q["slot"]]),
                        "identity":by[q["slot"]],"provisional":False,"role_note":labels[q["slot"]][1],
                        "candidates":slot_options.get((phase,q["slot"]),[])}
                       for q in view[title]["slots"]]
    # Restrict the provisional display to the observed build and exact linked pairs.
    if doc["source"]["build"]=="27.2.1+2536568":
        mb={q["slot"]:q for q in shapes["mb"]}
        ob={q["slot"]:q for q in shapes["ob"]}
        for pair in t["display"]["slots_by_mb_identity"]:
            m=mb[pair["mb_slot"]+1]
            o=ob[pair["ob_slot"]+1]
            bits=(1<<20)|(1<<21)
            masks=tuple(pair[p]["position_mask_raw"] & ~bits for p in ("mb","ob"))
            if m["x"] is None and o["y"] is not None and masks in ((32,4),(64,8)):
                right=masks[0]==32
                m.update(x=.90 if right else .10,y=o["y"],provisional=True,
                         pos="Außen "+("rechts" if right else "links")+" (vorläufig)")
    return {"name":t["identity"]["native_name"],"mentality":t["display"]["mentality_de"],
            "mb":shapes["mb"],"ob":shapes["ob"],
            "synergies":synergy_display(synergy_report(t,doc["source"],doc["team"],decoded)),
            "data":[{**s,"candidate":display_label(s)} for s in hypotheses(t,doc["source"]["build"]) if s["candidates"]]}
stamp=datetime.fromisoformat(doc["source"]["captured_at"]).astimezone()
print(json.dumps({"club":next((x.get("club_name") for x in picks["starters"] if x.get("club_name")),"Aktive Karriere"),"day":doc["source"]["game_date"],"stamp":stamp.strftime("%d.%m.%Y %H:%M"),
    "build":doc["source"]["build"],"chosen":chosen,"revision":mt.snapshot_id(doc),
    "career":career_key(doc),"club_info":club_profile(src.parent,doc),
    "xi":[q["player_name"] for q in picks["starters"]],"bench":[q["player_name"] for q in picks["substitutes"]],
    "xi_uid":[q.get("player_uid") if type(q.get("player_uid")) is int and 0<q["player_uid"]<=2147483647 else 0 for q in picks["starters"]],
    "bench_uid":[q.get("player_uid") if type(q.get("player_uid")) is int and 0<q["player_uid"]<=2147483647 else 0 for q in picks["substitutes"]],
    "tactics":[tactic(t) for t in doc["tactics"]]},ensure_ascii=True))

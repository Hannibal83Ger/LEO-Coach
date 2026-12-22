"""On-demand projection from an existing, career-bound export; no game reader."""
from contextlib import closing
from pathlib import Path
import hashlib,json,os,sqlite3,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from player_dossier42 import read_index

MORALE=("","", "Äußerst schlecht","Sehr schlecht","Schlecht","Ziemlich schlecht","Recht schlecht","Leicht gedrückt","Mäßig",
 "Fast in Ordnung","In Ordnung","Recht gut","Ziemlich gut","Gut","Richtig gut","Sehr gut","Extrem gut","Ausgezeichnet","Hervorragend","Außergewöhnlich","Perfekt")
STATUS={"STAR_PLAYER":"Starspieler","IMPORTANT_PLAYER":"Wichtiger Spieler","REGULAR_STARTER":"Stammspieler",
 "SQUAD_PLAYER":"Rotationsspieler","FRINGE_PLAYER":"Ergänzungsspieler","YOUNGSTER":"Nachwuchsspieler",
 "CUP_GOALKEEPER":"Pokaltorwart","BACKUP":"Ersatzspieler","BREAKTHROUGH_PROSPECT":"Aufstrebendes Talent",
 "FUTURE_PROSPECT":"Perspektivspieler","FIRST_CHOICE_GOALKEEPER":"Torwart Nr. 1","BACKUP_GOALKEEPER":"Ersatztorwart"}

def number(v,hi,lo=0):
 return v if type(v) is int and lo<=v<=hi else None

def present(player,season,club,team):
 attrs=player.get("attributes") or {};p=player.get("personality") or {}
 con=player.get("contract") or {}
 if con.get("club_uid")!=club or con.get("team_id")!=team:con={}
 raw_status=((con.get("squad_status") or {}).get("label") or {}).get("label")
 mine=[r for r in season if r.get("player_uid")==player["uid"] and r.get("club_uid")==club and
       r.get("team_id")==team and r.get("team_slot")==0 and (r.get("kind") or {}).get("code")=="league"]
 stat=mine[0] if len(mine)==1 else {}
 m=number(player.get("raw_morale"),20,1)
 return dict(uid=player["uid"],name=player["name"],positions=" / ".join(player.get("natural_positions") or []),
             status=STATUS.get(raw_status,raw_status if raw_status not in ("UNKNOWN",None) else None),
             senior=raw_status in ("STAR_PLAYER","IMPORTANT_PLAYER","REGULAR_STARTER"),
             morale=m,morale_label=(MORALE[m] or None) if m is not None else None,
             minutes=number(stat.get("minutes"),10000),starts=number(stat.get("starts"),100),
             subs=number(stat.get("substitute_appearances"),100),leadership=number(attrs.get("leadership"),20,1),
             teamwork=number(attrs.get("teamwork"),20,1),adaptability=number(p.get("adaptability"),20,1),
             professionalism=number(p.get("professionalism"),20,1),joined=player.get("club_join_date"),
             contract_end=con.get("end"))

def report(root):
    from source_plan341 import accepted
    from datawatch49 import active
    doc=accepted(root);data=active(root,doc)
    if not data:return dict(error="Kein aktueller, exakt revisionsgebundener Kaderkatalog.",save_day=doc["source"]["game_date"])
    out=[]
    for p in data.get("dossiers",{}).values():
        st=p.get("squad_status")
        stat=next((x for x in p["season"] if x.get("kind")=="league"),{})
        m=number(p.get("morale"),20,1);a=p.get("attrs",{});per=p.get("personality",{})
        out.append(dict(uid=p["uid"],name=p["name"],positions=p["positions"],status=STATUS.get(st,st if st not in ("UNKNOWN",None) else None),
            senior=st in ("STAR_PLAYER","IMPORTANT_PLAYER","REGULAR_STARTER"),morale=m,morale_label=(MORALE[m] or None) if m is not None else None,
            minutes=number(stat.get("minutes"),10000),starts=number(stat.get("starts"),100),subs=number(stat.get("substitute_appearances"),100),
            leadership=number(a.get("leadership"),20,1),teamwork=number(a.get("teamwork"),20,1),
            adaptability=number(per.get("adaptability"),20,1),professionalism=number(per.get("professionalism"),20,1),joined=p.get("joined"),contract_end=p.get("contract_end")))
    return dict(day=data["date"],save_day=data["date"],build=data["build"],revision=data["revision"],roster_total=len(out),players=out,mentoring=False,mentoring_status="Nicht in diesem Katalog; kein Schluss aus fehlenden Daten.")

if __name__=="__main__":
 try:
  root=Path(sys.argv[1]).resolve(strict=True);sys.path.insert(0,str(root.parent/"Programm"))
  result=report(root)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):
  result=dict(error="Kaderkatalog konnte nicht gelesen werden.")
 print(json.dumps(result,ensure_ascii=False,allow_nan=False))

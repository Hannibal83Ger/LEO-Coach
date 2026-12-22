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
 from wolke_store import club_profile,career_key
 doc=accepted(root); club=club_profile(root,doc)
 src=doc["source"];team=doc["team"];cid,tid=team["club_uid"],team["team_id"]
 unavailable=dict(error="Kein verifizierter, karrieregebundener Kaderkatalog verfügbar.",save_day=src["game_date"])
 if not club or not club.get("players"):return unavailable
 watch=json.loads((root/"save-shadows"/"watch.json").read_bytes()); anchor=Path(watch["active"])
 if not anchor.is_absolute():return unavailable
 key=hashlib.sha256(os.path.normcase(str(anchor.resolve())).encode()).hexdigest()
 career=watch["careers"].get(key[:24])
 if not isinstance(career,dict) or career_key(doc)!=key:return unavailable
 hashes=set(career.get("seen_digests",[]));hashes.add(career.get("digest"))
 name="Fortuna-Save-Katalog-20261220T224816.sqlite"
 for p in (root/name,Path(__file__).resolve().parent.parent/"LEO-Coach-4.1"/"Backend"/"Daten"/name):
  if not p.is_file() or any(p.with_name(p.name+s).exists() for s in ("-wal","-shm","-journal")):continue
  with closing(sqlite3.connect(p.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
   db.execute("pragma trusted_schema=off")
   meta={k:json.loads(v) for k,v in db.execute("select key,payload from source")}
   day=meta.get("game_date","")
   if meta.get("sha256") not in hashes or meta.get("edition")!="FM27" or meta.get("build")!=src["build"] or day!=club["date"] or day>src["game_date"]:continue
   players=[]
   uids=sorted({r["uid"] for r in club["players"] if number(r.get("uid"),4294967294,1) is not None})
   for uid in uids:
    rows=read_index(db,"players",uid)
    if len(rows)!=1:continue
    a=rows[0]
    if a.get("uid")!=uid or (a.get("team_club_uid") or a.get("club_uid"))!=cid or a.get("team_id")!=tid or a.get("team_slot")!=0:continue
    if not a.get("name"):continue
    players.append(present(a,read_index(db,"player_season_stats",uid),cid,tid))
   return dict(day=day,save_day=src["game_date"],build=src["build"],roster_total=len(uids),
               players=players,mentoring=db.execute("select state from dataset where name='mentoring'").fetchone()==("ok",))
 return unavailable

if __name__=="__main__":
 try:
  root=Path(sys.argv[1]).resolve(strict=True);sys.path.insert(0,str(root.parent/"Programm"))
  result=report(root)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):
  result=dict(error="Kaderkatalog konnte nicht gelesen werden.")
 print(json.dumps(result,ensure_ascii=False,allow_nan=False))

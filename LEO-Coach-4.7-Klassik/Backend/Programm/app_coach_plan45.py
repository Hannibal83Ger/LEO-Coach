from pathlib import Path
import json
import sqlite3
import sys
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path.insert(0,str(PROJECT));sys.path.insert(0,str(PG))
from coach_planner45 import forecast,read_profile,save_profile
from manual_tactics import snapshot_id
from source_plan341 import accepted
from training44 import strict_json
from wolke_store import career_key,club_profile
PROFILE=(PG.parents[1] if (PG.parents[1]/"isolated-test.flag").is_file() else PROJECT)/"coach-profiles.sqlite3"

def run(root,req,path=PROFILE):
    if type(req) is not dict:raise ValueError()
    doc=accepted(root)
    rev=snapshot_id(doc)
    career=career_key(doc)
    if not career or req.get("revision")!=rev:raise ValueError()
    op=req.get("op")
    if op=="forecast" and set(req)=={"op","revision"}:
        data=club_profile(root,doc)
        if not data:raise ValueError()
        return {**forecast(data,doc["source"]["game_date"]),"revision":rev,"profile":read_profile(path,career)}
    if op=="profile" and set(req)=={"op","revision","scope"} and req["scope"] in ("career","global"):
        return dict(schema="leo.coach.profile.v1",revision=rev,profile=read_profile(path,career,req["scope"]))
    if op=="save" and set(req)=={"op","revision","scope","profile"}:
        save_profile(path,career,req["scope"],req["profile"])
        return dict(schema="leo.coach.profile.v1",revision=rev,profile=read_profile(path,career,req["scope"]))
    raise ValueError()

if __name__=="__main__":
    try:
        if sys.argv[2]!="plan":raise ValueError()
        req=strict_json(sys.stdin.buffer.read(8193))
        print(json.dumps(run(Path(sys.argv[1]),req),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,AttributeError,sqlite3.Error):
        print('{"error":"Keine belegte Kaderplanung für den aktiven Spielstand."}')

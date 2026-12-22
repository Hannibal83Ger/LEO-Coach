"""Main app entry to the career-bound local decision ledger."""
from pathlib import Path
import json
import sqlite3
import sys
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path.insert(0,str(PROJECT))
sys.path.insert(0,str(PG))
from decision_memory import record,record_outcome,summary
from manual_tactics import snapshot_id
from source_plan341 import accepted
from training44 import strict_json
from wolke_store import career_key

MEMORY=(PG.parents[1] if (PG.parents[1]/"isolated-test.flag").is_file() else PROJECT)/"decision-memory.sqlite3"
BASE={"op","revision"}
def execute(root,req,path=MEMORY):
    if type(req) is not dict or req.get("op") not in ("report","record","outcome"):
        raise ValueError("Unbekannter Gedächtniszugriff.")
    doc=accepted(root)
    rev=snapshot_id(doc)
    career=career_key(doc)
    if not career: raise ValueError("Keine bestätigte Karriere.")
    day=doc["source"]["game_date"]
    if rev!=req.get("revision"):
        raise ValueError("Aktiver Spielstand hat sich geändert.")
    op=req["op"]
    if op=="record" and set(req)==BASE|{"domain","subject","origin","decision"}:
        record(path,career,rev,day,req["domain"],req["subject"],req["origin"],req["decision"])
    elif op=="outcome" and set(req)==BASE|{"id","outcome","note"}:
        record_outcome(path,career,req["id"],req["outcome"],req["note"],day)
    elif op!="report" or set(req)!=BASE:
        raise ValueError("Ungültige Eingabe.")
    return {**summary(path,career),"revision":rev,"current_date":day}

if __name__=="__main__":
    try:
        if sys.argv[2]!="ledger": raise ValueError()
        req=strict_json(sys.stdin.buffer.read(8193))
        print(json.dumps(execute(Path(sys.argv[1]),req),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):
        print('{"error":"Gedächtniszugriff nicht möglich: Karriere, Datum und Eingabe prüfen."}')

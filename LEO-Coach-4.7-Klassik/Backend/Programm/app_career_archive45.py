from pathlib import Path
import json
import sqlite3
import sys
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path.insert(0,str(PROJECT));sys.path.insert(0,str(PG))
from career_archive_ki import compact
from manual_tactics import snapshot_id
from source_plan341 import accepted
from training44 import strict_json

def run(root,req):
    doc=accepted(root);rev=snapshot_id(doc)
    if req!={"revision":rev}:raise ValueError("Spielstand geändert.")
    result=compact(root,doc)
    if snapshot_id(accepted(root))!=rev:raise ValueError("Spielstand geändert.")
    return {**result,"revision":rev}

if __name__=="__main__":
    try:
        if sys.argv[2]!="history":raise ValueError()
        req=strict_json(sys.stdin.buffer.read(8193))
        print(json.dumps(run(Path(sys.argv[1]),req),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,AttributeError,sqlite3.Error):
        print('{"error":"Kein belastbarer Karriereverlauf verfügbar."}')

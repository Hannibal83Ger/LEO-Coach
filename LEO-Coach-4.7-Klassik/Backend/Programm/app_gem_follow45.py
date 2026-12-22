from collections import Counter
from contextlib import closing
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path.insert(0,str(PROJECT));sys.path.insert(0,str(PG))
import gem_follow45 as follow
from manual_tactics import snapshot_id
from module_sync import committed
from offline_data4 import connect
from source_plan341 import accepted
from training44 import strict_json
from wolke_store import career_key
WATCH=(PG.parents[1] if (PG.parents[1]/"isolated-test.flag").is_file() else PROJECT)/"gem-followup.sqlite3"

def review(root,req,path=WATCH):
    root=Path(root)
    doc=accepted(root);rev=snapshot_id(doc);career=career_key(doc)
    if not career or req.get("revision")!=rev:raise ValueError("Keine bestätigte aktuelle Karriere.")
    op=req.get("op")
    if (op in ("report","capture") and set(req)!={"op","revision"}) or (
          op=="add" and set(req)!={"op","revision","n","source_revision"}) or op not in ("report","add","capture"):
        raise ValueError()
    entries=follow.read(path,career);state=None;current={}
    try:
        if entries or op=="add":
            with closing(connect(root/"Scouting.sqlite")) as db:
                db.row_factory=sqlite3.Row
                known=committed(root,db,allow_inherited_read=True)
                if known:
                    src,_,anchor=known
                    key=hashlib.sha256(os.path.normcase(str(Path(anchor).resolve())).encode()).hexdigest()[:24]
                    if key!=career[:24]:raise ValueError()
                    with (root/"save-shadows"/"watch.json").open("rb") as f:
                        watch=strict_json(f.read(256001))
                    source=watch["careers"][key]
                    index_day=dt.date.fromisoformat(source["day"]).isoformat()
                    if source["src"]!=src or index_day>doc["source"]["game_date"]:raise ValueError()
                    state=dict(src=src,day=index_day)
                    if op=="add":
                        if type(req["n"]) is not int or req["n"]<1 or req["source_revision"]!=src:
                            raise ValueError("Scouting-Index wurde geändert.")
                        row=db.execute("select tag,name,position,age,ca,pa,value_high,club from players where src=? and n=?",
                            (src,req["n"])).fetchone()
                        if not row or snapshot_id(accepted(root))!=rev:raise ValueError()
                        follow.add(path,career,src,index_day,dict(row))
                        entries=follow.read(path,career)
                    wanted=[e["uid"] for e in entries]
                    if wanted:
                        sql="select tag,age,ca,pa,value_high,club from players where src=? and tag in ("+",".join("?" for _ in wanted)+")"
                        rows=db.execute(sql,[src,*wanted]).fetchall()
                        counts=Counter(str(row["tag"]) for row in rows)
                        current={str(row["tag"]):dict(row) for row in rows if counts[str(row["tag"])]==1}
    except (OSError,ValueError,KeyError,AttributeError,sqlite3.Error):
        if op=="add":raise
        state=None
    if op=="add" and state is None:raise ValueError("Scouting-Index unbelegt.")
    captures=0
    if op=="capture":
        if snapshot_id(accepted(root))!=rev:raise ValueError()
        captures=follow.capture(path,career,entries,state,current)
    return dict(schema="leo.gem.followup.v1",revision=rev,index_date=state["day"] if state else None,captures=captures,
                rows=follow.timeline(entries,state,current,follow.observed(path,career)))

if __name__=="__main__":
    try:
        if sys.argv[2]!="follow":raise ValueError()
        req=strict_json(sys.stdin.buffer.read(8193))
        print(json.dumps(review(Path(sys.argv[1]),req),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,AttributeError,sqlite3.Error):
        print('{"error":"Wiedervorlage nicht verfügbar. Spieler-ID, Kader und Scouting-Index prüfen."}')

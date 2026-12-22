"""Dedicated rules/model entry to keep the current review contract unchanged."""
from pathlib import Path
from contextlib import closing,ExitStack
import json
import sqlite3
import sys
import tempfile
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path[:0]=[str(PROJECT),str(PG)]
import training44
from source_plan341 import team_archive_context,accepted
from manual_tactics import snapshot_id
from coach_discussion45 import discuss,midfield
from leo_ki import ReadOnly
from local_api import API
from local_model_host import local_runtime
import post_match_archive as pm
from wolke_store import archive_revision
from review_ki import review

def central(root,doc,scope):
    rows=[];universe=0
    day=doc["source"]["game_date"];team=doc["team"]["team_id"]
    with closing(pm.open_readonly(root/"LEO-Nachspiel.sqlite")) as db:
        pointer=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
        if not pointer:return midfield([],0)
        branch=pointer[0]
        for m in pm.catalog(db,scope,branch,end=day,limit=20):
            if m["team"]!=team:continue
            universe+=1
            rev=archive_revision(pm.snapshots(db,branch,m["id"]),day)
            if rev and "teamberichte" in rev["kinds"]:
                found=db.execute("""select e.blob_id from seen e join match m on m.id=e.match_id where m.branch=? and
                     e.match_id=? and e.snapshot=? and e.kind='teamberichte'""",(branch,m["id"],rev["digest"])).fetchone()
                if found:
                    own=pm.get(db,found[0]).get("own")
                    if isinstance(own,dict):
                        rows.append(dict(source_id=f"teambericht:{m['id']}:{m['day']}",
                                 **{k:own.get(k) for k in ("possession_percent","progressive_passes","final_third_passes")}))
            if universe==5:break
    return midfield(rows,universe)

def build(root,area,ask):
    if type(ask) is not bool or area not in ("offensive","defensive","midfield"):raise ValueError()
    doc,_,scope=team_archive_context(root)
    rev=snapshot_id(doc)
    with ExitStack() as stack:
        if area=="midfield":
            base=central(root,doc,scope)
        else:
            lease=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="leo-discussion-")))/"read-only.json"
            api=API(root,port=0,discovery_file=lease,enable_lab_write=False)
            stack.callback(api.close)
            base=review(ReadOnly(lease),area)
            if base["revision"]!=rev:raise ValueError("Archivstand gewechselt.")
        model=None
        if ask and base["cards"]:
            model=stack.enter_context(local_runtime(PROJECT))
        result=discuss(area,base,model)
        if ask and model is None and base["cards"]:result["status"]="fallback"
    if snapshot_id(accepted(root))!=rev:raise ValueError("Archivstand gewechselt.")
    return dict(schema="leo.coach.discussion.v1",revision=rev,area=area,date=doc["source"]["game_date"],**result)

if __name__=="__main__":
    try:
        req=training44.strict_json(sys.stdin.buffer.read(1025))
        if set(req)!={"model"}:raise ValueError()
        print(json.dumps(build(Path(sys.argv[1]),sys.argv[2],req["model"]),ensure_ascii=True,allow_nan=False))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):
        print('{"error":"Kein belastbarer lokaler Analysebericht."}')

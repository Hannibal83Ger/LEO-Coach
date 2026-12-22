"""One accepted career, revision-aware local stores for Wölkchen Design."""
from contextlib import closing
from pathlib import Path
import hashlib,json,os,sqlite3
from source_plan341 import accepted,team_archive_context

def career_key(doc):
    from shadow_save4 import original
    path=Path(doc["source"]["file"]).resolve(strict=True)
    anchor=Path(original(path)).resolve()
    if anchor==path:
        return None
    return hashlib.sha256(os.path.normcase(str(anchor)).encode("utf-8")).hexdigest()

def active_scout(root,db):
    from module_sync import committed
    from scouting import current
    if (Path(root)/"save-shadows"/"watch.json").is_file():
        state=committed(root,db,allow_inherited_read=True)
        return state[0] if state else None
    return current(db)

def club_profile(root,doc=None):
    if doc is None:doc=accepted(root)
    file=Path(root)/"woelkchen-club.json"
    if not file.is_file() or file.stat().st_size>500_000:
        return None
    data=json.loads(file.read_bytes())
    key=career_key(doc)
    if not key or data.get("career_key")!=key or data.get("club_uid")!=doc["team"]["club_uid"] or data.get("team_id")!=doc["team"]["team_id"]:
        return None
    if not isinstance(data.get("date"),str) or data["date"]>doc["source"]["game_date"]:
        return None
    data["freshness"]="same_game_date_not_same_revision" if data["date"]==doc["source"]["game_date"] else "older_verified_catalogue"
    return data

def plan_path(root,doc=None):
    selected=accepted(root) if doc is None else doc
    key=career_key(selected)
    if key is None:
        return Path(root)/"Trainingsentwuerfe"/"ungebunden.json",False
    return Path(root)/"Trainingsentwuerfe"/(key+".json"),True

def snapshot_history(root,limit=25):
    doc,file,_=team_archive_context(root)
    from shadow_save4 import original
    anchor=os.path.normcase(str(Path(original(file)).resolve()))
    from offline_data4 import connect
    with closing(connect(Path(root)/"fm-save-snapshots.sqlite3")) as db:
        raw=db.execute("select id,captured,payload from snapshots where career=? order by id desc limit ?",(anchor,limit)).fetchall()
    rows=[]
    for i,stamp,payload in raw:
        x=json.loads(payload)
        if x.get("team",{}).get("club_uid")!=doc["team"]["club_uid"]:continue
        src=x["source"];rows.append({"id":i,"captured":stamp,"game_date":src.get("game_date"),"build":src.get("build"),
                                     "tactics":len(x.get("tactics",[])),"starters":len(x.get("stored_selection",{}).get("starters",[]))})
    return rows

def mystic_summary(root):
    import post_match_archive as pm
    from mystic_stats import reports,metrics_for_api,insights
    doc,_,scope=team_archive_context(root)
    with closing(pm.open_readonly(Path(root)/"LEO-Nachspiel.sqlite")) as db:
        cursor=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
        if not cursor:return dict(fixtures=0,rows=[],insights=[])
        games=[g for g in reports(db,cursor[0]) if g.get("date","9999")<=doc["source"]["game_date"]]
    return dict(fixtures=len(games),rows=metrics_for_api(games),insights=insights(games))


def archive_revision(revisions,accepted_day):
    from post_match_archive import CATEGORIES
    eligible=[r for r in revisions if r["save_day"]<=accepted_day and "partie" in r["kinds"]]
    return max(eligible,key=lambda x:sum(k in CATEGORIES for k in x["kinds"]),default=None)

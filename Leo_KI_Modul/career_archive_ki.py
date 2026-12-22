"""Career archive: compact opponent records and exact saved tactical versions."""
from contextlib import closing
from collections import defaultdict, Counter
import datetime as dt
import json
import os
from pathlib import Path
import sqlite3

def compact_opponents(root,doc,limit=80):
    from source_plan341 import team_archive_context
    import post_match_archive as pm
    from wolke_store import archive_revision
    from defense44 import read
    day=doc["source"]["game_date"]
    team=doc["team"]["team_id"]
    _,_,scope=team_archive_context(root)
    with closing(pm.open_readonly(root/"LEO-Nachspiel.sqlite")) as db:
        cursor=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
        if not cursor:return []
        branch=cursor[0]
        rows=pm.catalog(db,scope,branch,end=day,limit=limit)
        teams={}
        match_ids={}
        for row in rows:
            if row["team"]!=team:continue
            vid=archive_revision(pm.snapshots(db,branch,row["id"]),day)
            if not vid:continue
            found=db.execute("""select e.blob_id from seen e join match m on m.id=e.match_id
               where m.branch=? and e.match_id=? and e.snapshot=? and e.kind='partie'""",
                             (branch,row["id"],vid["digest"])).fetchone()
            if not found:continue
            summary=pm.get(db,found[0])
            name=summary.get("opponent")
            gf=summary.get("gf");ga=summary.get("ga")
            if not isinstance(name,str) or not name.strip() or type(gf) is not int or type(ga) is not int:continue
            uid=row.get("opponent")
            if type(uid) is not int or uid<1:continue
            record=teams.setdefault(uid,dict(id=uid,name=name,fixtures=[],wins=0,draws=0,losses=0,
                 goals_for=0,goals_against=0,zones=[],evidence_matches=0))
            record["fixtures"].append(dict(id=row["id"],day=row["day"],gf=gf,ga=ga,competition=str(summary.get("competition") or "")))
            record["goals_for"]+=gf;record["goals_against"]+=ga
            record["wins" if gf>ga else "losses" if ga>gf else "draws"]+=1
            match_ids[row["id"]]=uid
    try:
        recent=read(root,limit=5)
        zone_count=defaultdict(Counter)
        evidence=defaultdict(set)
        for scene in recent["scenes"]:
            mid=scene["fixture_id"]
            z=scene.get("zone")
            if mid in match_ids and z:
                uid=match_ids[mid]
                zone_count[uid][z]+=1
                evidence[uid].add(mid)
        for uid, rec in teams.items():
            rec["evidence_matches"]=len(evidence[uid])
            rec["zones"]=[dict(name=z,count=n) for z,n in zone_count[uid].most_common(3)]
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
        pass
    return list(teams.values())

def tactics(root,doc,limit=25):
    from shadow_save4 import original
    from manual_tactics import tactic_id,snapshot_id
    from offline_data4 import connect
    src=Path(doc["source"]["file"]).resolve(strict=True)
    identity=Path(original(src)).resolve()
    if src==identity:return []
    anchor=os.path.normcase(str(identity))
    now=doc["source"]["game_date"]
    current=snapshot_id(doc)
    by_id={}
    with closing(connect(root/"fm-save-snapshots.sqlite3")) as db:
        has_marker=db.execute("select 1 from sqlite_master where name='manual_active_tactics'").fetchone()
        rows=db.execute("select payload from snapshots where career=? order by id desc limit ?",(anchor,limit)).fetchall()
        for (raw,) in rows:
            snapshot=json.loads(raw)
            day=snapshot["source"]["game_date"]
            if day>now or snapshot["team"]!=doc["team"]:continue
            sid=snapshot_id(snapshot)
            marked=db.execute("select tactic_id from manual_active_tactics where snapshot_id=?",(sid,)).fetchone() if has_marker else None
            for t in snapshot["tactics"]:
                native=t["native_record"]
                tid=tactic_id(t)
                x=by_id.setdefault(tid,dict(id=tid[:12],name=native.get("name") or "Ohne Namen",
                         style=native.get("style_name") or "nicht belegt",
                         mentality=str(native.get("mentality") or "nicht belegt"),
                         first=day,last=day,days=set(),marked_days=set(),current=False))
                x["first"]=min(x["first"],day);x["last"]=max(x["last"],day)
                x["days"].add(day)
                if marked and marked[0]==tid:
                    x["marked_days"].add(day)
                    if sid==current:x["current"]=True
    out=[]
    for x in by_id.values():
        x["days"]=len(x["days"])
        x["marked_days"]=len(x["marked_days"])
        out.append(x)
    return sorted(out,key=lambda x:(x["current"],x["last"],x["days"]),reverse=True)[:75]

def compact(root,doc):
    return dict(schema="leo.history.v1",day=doc["source"]["game_date"],opponents=compact_opponents(root,doc),
          tactics=tactics(root,doc),opponent_window=80,tactic_window=25,
          limits=["Gegnerakten zeigen vorhandene Ergebnisse; fehlende Ereignisse werden nicht als null gewertet.",
                  "Gegentor-Zonen stammen nur aus dem aktuellen Fünf-Spiele-Fenster und belegen keine Schuld.",
                  "Eine gespeicherte oder manuell markierte Taktik belegt nicht, dass sie in einer Partie eingesetzt wurde."])

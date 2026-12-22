"""Versioned read-only projections for native WPF and localhost clients."""
from contextlib import closing
from pathlib import Path
import sqlite3
from source_plan341 import accepted,team_archive_context

MODULES={
 "squad":("fm-save-snapshots.sqlite3","stored_selection"),
 "tactics":("fm-save-snapshots.sqlite3","tactics"),
 "standards":("fm-save-snapshots.sqlite3","saved_tactic_standards"),
 "archive":("LEO-Nachspiel.sqlite","completed_fixtures"),
 "scouting":("Scouting.sqlite","active_source_coverage"),
 "gem":("Scouting.sqlite","active_source_coverage"),
}
def connect(path):
    db=sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=ro",uri=True,timeout=3)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db

def envelope(doc,module,rows):
    source=doc.get("source",{})
    return {"schema":"leo.offline.v1","module":module,"state":"available",
            "source":{k:source.get(k) for k in ("game_date","build","saved_at","captured_at","reader","adapter")},
            "team":doc.get("team"),"rows":rows}

def projection(root,module):
    import json
    from manual_tactics import snapshot_id,tactic_id
    if module not in MODULES:raise KeyError(module)
    path=Path(root)
    if module in {"scouting","gem"}:
        from wolke_store import active_scout
        with closing(connect(path/"Scouting.sqlite")) as db:
            active=active_scout(path,db)
            row=db.execute("select id,clock,stats from sources where id=?",(active,)).fetchone() if active else None
        if not row:return {"schema":"leo.offline.v1","module":module,"state":"unavailable","rows":[]}
        cov=json.loads(row[2])
        return envelope({"source":dict(game_date=cov.get("date"),build=cov.get("build"),captured_at=row[1])},
                        module,[{k:cov.get(k) for k in ("rows","price","pa","ca","bad_rows","known_build")}])
    doc=accepted(path)
    if module=="squad":
        # Explicit persisted selections, not tactical recommendations.
        return envelope(doc,module,dict(doc["stored_selection"]))
    if module=="tactics":
        picks=doc["tactics"]
        with closing(connect(path/"fm-save-snapshots.sqlite3")) as db:
            if db.execute("select 1 from sqlite_master where name='manual_active_tactics'").fetchone():
                mark=db.execute("select tactic_id from manual_active_tactics where snapshot_id=?",(snapshot_id(doc),)).fetchone()
            else:mark=None
        out=envelope(doc,module,picks)
        out["active_index"]=next((i for i,t in enumerate(picks) if mark and tactic_id(t)==mark[0]),None)
        out["active_source"]="manual" if out["active_index"] is not None else "unconfirmed"
        return out
    if module=="standards":
        rows=doc.get("standards")
        if not isinstance(rows,list):rows=[]
        return envelope(doc,module,rows)
    doc,_,scope=team_archive_context(path)
    with closing(connect(path/"LEO-Nachspiel.sqlite")) as db:
        rows=db.execute("""select m.id,m.day,m.own,m.opponent,m.branch,
                  exists(select 1 from evidence e where e.match_id=m.id and e.kind in ('passes','shots','crosses','actions','positionspfade'))
                  from match m join branch b on b.id=m.branch where b.scope=? and m.branch=(select branch from cursor where scope=?) and m.day<=? order by m.day desc,m.id desc limit 200""",(scope,scope,doc["source"]["game_date"])).fetchall()
    return envelope(doc,module,[dict(match_id=i,day=d,team=t,opponent=o,branch=b,has_events=bool(e)) for i,d,t,o,b,e in rows])

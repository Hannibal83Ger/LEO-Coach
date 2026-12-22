"""Voluntary scouting follow-up: stable UID, no inferred career outcome."""
from calendar import monthrange
from contextlib import closing
import datetime as dt
import sqlite3
from pathlib import Path
import re
from decision_memory import scope

SCHEMA="""CREATE TABLE IF NOT EXISTS gem_follow (
 career TEXT NOT NULL, uid TEXT NOT NULL, player TEXT NOT NULL, pos TEXT NOT NULL,
 based_on TEXT NOT NULL, index_source TEXT NOT NULL, base_age INTEGER, base_ca INTEGER,
 base_pa INTEGER, base_market INTEGER, base_club TEXT,
 PRIMARY KEY (career,uid));
CREATE INDEX IF NOT EXISTS gem_follow_career ON gem_follow(career,based_on DESC);
CREATE TABLE IF NOT EXISTS gem_observed(
 career TEXT NOT NULL, uid TEXT NOT NULL, index_source TEXT NOT NULL, day TEXT NOT NULL,
 age INTEGER, ca INTEGER, pa INTEGER, value_high INTEGER, club TEXT,
 PRIMARY KEY(career,uid,index_source));
CREATE INDEX IF NOT EXISTS gem_observed_due ON gem_observed(career,uid,day);"""

def months(day,n):
    y,m=divmod(day.year*12+day.month-1+n,12)
    return dt.date(y,m+1,min(day.day,monthrange(y,m+1)[1]))

def read(path,career):
    scope(career)
    if not Path(path).is_file():return []
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=4)) as db:
        db.row_factory=sqlite3.Row
        return [dict(r) for r in db.execute("select * from gem_follow where career=? order by based_on desc,player limit 100",(career,))]

def valid_index(src):
    return isinstance(src,str) and re.fullmatch(r"fm27:[a-f0-9]{64}",src) is not None

def add(path,career,src,date,row):
    scope(career)
    uid=str(row["tag"])
    if not valid_index(src) or not re.fullmatch(r"[1-9][0-9]{0,11}",uid) or not row["name"]:
        raise ValueError("Keine bestätigte native Spieler-ID.")
    dt.date.fromisoformat(date)
    with closing(sqlite3.connect(path,timeout=4)) as db,db:
        db.executescript(SCHEMA)
        db.execute("""insert or ignore into gem_follow(career,uid,player,pos,based_on,index_source,base_age,base_ca,base_pa,base_market,base_club)
          select ?,?,?,?,?,?,?,?,?,?,? where
             (select count(*) from gem_follow where career=?) < 100
          """,(career,uid,row["name"],row["position"],date,src,row["age"],row["ca"],row["pa"],row["value_high"],row["club"],career))
        if not db.execute("select 1 from gem_follow where career=? and uid=?",(career,uid)).fetchone():
            raise ValueError("Die Wiedervorlage ist voll.")
    return uid

def capture(path,career,entries,state,current):
    scope(career)
    if state is None or not valid_index(state["src"]):return 0
    day=dt.date.fromisoformat(state["day"])
    ready=[(e["uid"],current[e["uid"]]) for e in entries if e["uid"] in current and
           state["src"]!=e["index_source"] and day>=months(dt.date.fromisoformat(e["based_on"]),6)]
    if not ready:return 0
    with closing(sqlite3.connect(path,timeout=4)) as db,db:
        db.executescript(SCHEMA)
        effect=0
        for uid,row in ready:
            effect+=db.execute("""insert or ignore into gem_observed values(?,?,?,?,?,?,?,?,?)""",
              (career,uid,state["src"],state["day"],row["age"],row["ca"],row["pa"],row["value_high"],row["club"])).rowcount
    return effect

def observed(path,career):
    scope(career)
    if not Path(path).is_file():return {}
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=4)) as db:
        db.row_factory=sqlite3.Row
        if not db.execute("select 1 from sqlite_master where name='gem_observed'").fetchone():return {}
        by={}
        for row in db.execute("select uid,day,age,ca,pa,value_high,club from gem_observed where career=? order by day,index_source limit 5000",(career,)):
            by.setdefault(row["uid"],[]).append(dict(row))
        return by

def timeline(entries,index_state,index_rows,archive=None):
    archive=archive or {}
    results=[]
    for e in entries:
        base=dt.date.fromisoformat(e["based_on"])
        checks=[]
        row=index_rows.get(e["uid"])
        index_date=None
        if index_state is not None:
            index_date=dt.date.fromisoformat(index_state["day"])
        for n in (6,12,24):
            due=months(base,n)
            stage="not_due"
            current=None
            if index_state is None:stage="index_unknown"
            elif index_date>=due:
                if index_state["src"]==e["index_source"]:stage="new_index_missing"
                elif row is None:stage="player_unavailable"
                else:
                    stage="comparable_now"
                    current=dict(checked_at=index_state["day"],age=row["age"],ca=row["ca"],pa=row["pa"],
                           market=row["value_high"],club=row["club"],
                           ca_change=(row["ca"]-e["base_ca"] if type(row["ca"]) is int and type(e["base_ca"]) is int else None))
            past=next((x for x in archive.get(e["uid"],[]) if x["day"]>=due.isoformat()
                       and (index_date is None or x["day"]<=index_date.isoformat())),None)
            if past:
                stage="retained_observation"
                current=dict(checked_at=past["day"],age=past["age"],ca=past["ca"],pa=past["pa"],
                             market=past["value_high"],club=past["club"],
                             ca_change=(past["ca"]-e["base_ca"] if type(past["ca"]) is int and type(e["base_ca"]) is int else None))
            checks.append(dict(months=n,due=due.isoformat(),state=stage,current=current))
        results.append({**e,"checks":checks})
    return results

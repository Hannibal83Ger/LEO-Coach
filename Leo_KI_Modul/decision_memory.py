"""Career-scoped local decision ledger. Model outputs cannot call any writer."""
from contextlib import closing
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sqlite3

HEX=r"[a-f0-9]{64}"
DOMAINS={"training","analysis","scout"}
DECISIONS={"accepted","rejected","deferred"}
OUTCOMES={"improved","unchanged","worsened","not_assessable"}
ORIGINS={"evidence_rules","local_model","local_model_critic"}
SCHEMA="""
CREATE TABLE IF NOT EXISTS recommendations(
 career TEXT NOT NULL, id TEXT NOT NULL, revision TEXT NOT NULL, game_date TEXT NOT NULL,
 domain TEXT NOT NULL, subject TEXT NOT NULL, origin TEXT NOT NULL, decision TEXT NOT NULL,
 recorded_at TEXT NOT NULL, PRIMARY KEY(career,id)
);
CREATE TABLE IF NOT EXISTS outcome_events(
 career TEXT NOT NULL, id TEXT NOT NULL, seq INTEGER PRIMARY KEY,
 outcome TEXT NOT NULL, note TEXT NOT NULL, observed_date TEXT NOT NULL, recorded_at TEXT NOT NULL,
 FOREIGN KEY(career,id) REFERENCES recommendations(career,id)
);
CREATE INDEX IF NOT EXISTS outcome_scope ON outcome_events(career,id,seq DESC);
PRAGMA user_version=1;
"""

def date(value):
    return dt.date.fromisoformat(value).isoformat()

def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def scope(career):
    if not isinstance(career,str) or not re.fullmatch(HEX,career):
        raise ValueError("Keine bestätigte Karriere.")

def short(value,cap):
    if not isinstance(value,str) or not value.strip() or len(value)>cap or not all(c.isprintable() for c in value):
        raise ValueError("Ungültiger Eintrag.")
    return value.strip()

def write_db(path):
    db=sqlite3.connect(path,timeout=4)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    if db.execute("pragma user_version").fetchone()[0] not in (0,1):
        db.close()
        raise ValueError("Unbekannte Gedächtnisversion.")
    db.executescript(SCHEMA)
    return db

def record(path,career,revision,game_date,domain,subject,origin,decision):
    scope(career)
    scope(revision)
    game_date=date(game_date)
    subject=short(subject,120)
    if domain not in DOMAINS or origin not in ORIGINS or decision not in DECISIONS:
        raise ValueError("Unbekannte Entscheidung.")
    ident=hashlib.sha256(json.dumps([career,revision,domain,subject,origin],ensure_ascii=True).encode()).hexdigest()[:20]
    with closing(write_db(path)) as db,db:
        db.execute("""INSERT INTO recommendations VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(career,id) DO UPDATE SET decision=excluded.decision,recorded_at=excluded.recorded_at""",
            (career,ident,revision,game_date,domain,subject,origin,decision,stamp()))
    return ident

def record_outcome(path,career,ident,outcome,note,observed_date):
    scope(career)
    if not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{20}",ident) or outcome not in OUTCOMES or not Path(path).is_file():
        raise ValueError("Kein auswertbarer Eintrag.")
    note=short(note,300)
    observed_date=date(observed_date)
    with closing(write_db(path)) as db,db:
        row=db.execute("SELECT game_date,decision FROM recommendations WHERE career=? AND id=?",(career,ident)).fetchone()
        if not row or date(row[0])>=observed_date or row[1]!="accepted":
            raise ValueError("Nur spätere Beobachtungen zu angenommenen Entscheidungen dieser Karriere.")
        db.execute("""INSERT INTO outcome_events(career,id,outcome,note,observed_date,recorded_at)
                      VALUES(?,?,?,?,?,?)""",(career,ident,outcome,note,observed_date,stamp()))

def summary(path,career):
    scope(career)
    path=Path(path).resolve()
    out=dict(schema="leo.memory.v1",total=0,accepted=0,rejected=0,deferred=0,observations=0,
             pending=0,improved=0,unchanged=0,worsened=0,not_assessable=0,rows=[])
    if not path.is_file():return out
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=4)) as db:
        db.execute("pragma query_only=ON")
        db.execute("pragma trusted_schema=OFF")
        if db.execute("pragma user_version").fetchone()[0]!=1: raise ValueError("Unbekannte Gedächtnisversion.")
        db.row_factory=sqlite3.Row
        for decision,n in db.execute("SELECT decision,count(*) FROM recommendations WHERE career=? GROUP BY decision",(career,)):
            if decision in DECISIONS:
                out[decision]=n
                out["total"]+=n
        for outcome,n in db.execute("""SELECT o.outcome,count(*) FROM outcome_events o JOIN recommendations r
            ON r.career=o.career AND r.id=o.id
            WHERE o.career=? AND r.decision='accepted' AND o.seq=(SELECT max(t.seq) FROM outcome_events t
                  WHERE t.career=o.career AND t.id=o.id) GROUP BY o.outcome""",(career,)):
            if outcome in OUTCOMES:
                out[outcome]=n
                out["observations"]+=n
        out["pending"]=max(0,out["accepted"]-out["observations"])
        rows=db.execute("""SELECT r.id,r.game_date,r.domain,r.subject,r.origin,r.decision,o.outcome,o.note,o.observed_date
            FROM recommendations r LEFT JOIN outcome_events o ON o.career=r.career AND o.id=r.id AND
            o.seq=(SELECT max(t.seq) FROM outcome_events t WHERE t.career=r.career AND t.id=r.id)
            WHERE r.career=? ORDER BY r.recorded_at DESC,r.id LIMIT 40""",(career,))
        for row in rows:
            item=dict(row)
            if item["decision"]!="accepted":
                for k in ("outcome","note","observed_date"): item[k]=None
            out["rows"].append(item)
    return out

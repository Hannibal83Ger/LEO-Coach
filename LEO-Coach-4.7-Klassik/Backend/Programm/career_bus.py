"""One local, club-scoped journal for Studio and its Leo coach."""
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

import team_source

FIELDS=("Zeit_UTC","FM_Datum","Modul","Typ","Verein","Vereins_ID","Save_Stand","Quelle","Eintrag","Daten_JSON")
WRITE_MODULES={"Taktik","Taktik-Labor","Aufstellung","Scouting","Spielanalyse","Verlauf"}
SCHEMA="""create table if not exists career_events (
 id integer primary key autoincrement, career text not null, src text not null,
 game_day text not null, module text not null, kind text not null, entity text not null,
 source text not null, note text not null, data text not null, recorded text not null
)"""


@dataclass(frozen=True)
class Scope:
    career: str
    src: str
    club: str
    club_uid: str
    day: str
    folder: Path

    @property
    def csv(self):
        return self.folder / "Verlauf.csv"


def scope(root, src, path, club, club_uid, day):
    if not (src and isinstance(path,str) and path.strip() and club and club_uid):
        return None
    id_ = hashlib.sha256(f"{path.casefold()}\0{club_uid}".encode()).hexdigest()
    safe = "Verein-"+(re.sub(r"[^0-9A-Za-z]+", "-", str(club_uid)).strip("-")[:24] or "FM")
    base = root.parent if root.name.casefold()=="scouting" else root
    return Scope(id_,src,club,str(club_uid),day or "",base/"Karrieren"/f"{safe}-{id_[:16]}")


def from_snapshot(d, src, meta, club):
    if d.src!=src or not club or not club.get("own"):
        return None
    return scope(d.root,src,meta.get("loc"),club["club"],club.get("game_id"),meta.get("date"))


def active(d):
    if hasattr(d,"committed_src"):
        from classic_data41 import context
        ctx=context(d)
        if ctx is None or not d.committed_src or not ctx[3]:return None
        doc,_,anchor,club=ctx
        return scope(d.root,d.committed_src,str(anchor),club,doc["team"]["club_uid"],doc["source"]["game_date"])
    src=d.src
    if not src:return None
    cached=team_source.cached(d.db,src)
    own=[q for q in (cached or {}).get("teams",{}).values() if q.get("own")]
    if len(own)!=1:return None
    row=d.db.execute("select stats from sources where id=?",(src,)).fetchone()
    return from_snapshot(d,src,json.loads(row[0]) if row else {},own[0])


def _schema(db):
    db.execute(SCHEMA)
    db.execute("create table if not exists career_export_state(career text primary key, dirty int not null)")
    db.execute("create index if not exists career_entity on career_events(career,module,kind,entity,id desc)")
    db.execute("create index if not exists career_source on career_events(career,src,id desc)")


def _encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))


def append(db,current,events):
    """Update shared history once per changed entity; app DB stays authoritative."""
    if current is None:return False
    changed=False
    stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db:
        _schema(db)
        # Acquire the write transaction before comparing against existing rows.
        db.execute("update career_events set game_day=game_day where id=-1")
        for module,kind,entity,source,note,data in events:
            if module not in WRITE_MODULES or not isinstance(data,dict):
                raise ValueError("Unbekannter Verlaufseintrag.")
            encoded=_encode(data)
            # A fixed fixture is independent of later reads; contextual drafts are scoped to a save revision.
            firm=kind in {"Spielbericht","Liga-Spielerwerte"}
            query="select note,data,source,src from career_events where career=? and module=? and kind=? and entity=?"
            par=(current.career,module,kind,str(entity))
            if not firm:query+=" and src=?";par+=(current.src,)
            last=db.execute(query+" order by id desc limit 1",par).fetchone()
            if last and tuple(last[:3])==(note,encoded,source):continue
            db.execute("insert into career_events(career,src,game_day,module,kind,entity,source,note,data,recorded) values(?,?,?,?,?,?,?,?,?,?)",
                       (current.career,current.src,current.day,module,kind,str(entity),source,note,encoded,stamp))
            changed=True
        if changed:
            db.execute("insert or replace into career_export_state values (?,1)",(current.career,))
        dirty=db.execute("select dirty from career_export_state where career=?",(current.career,)).fetchone()
    if (dirty and dirty[0]) or not current.csv.exists():
        export(db,current)
    return changed


def visible(db,current,*,same_save=False,limit=250):
    if current is None:return []
    _schema(db)
    query="select * from career_events where career=?"
    par=(current.career,)
    if same_save:query+=" and src=?";par+=(current.src,)
    return list(db.execute(query+" order by id desc limit ?",par+(limit,)))


def _plain(value):
    # Keep text harmless when opened as a spreadsheet.
    value=str(value)
    return "'"+value if value.lstrip().startswith(("=","+","-","@","\t","\r")) else value


def export(db,current):
    """Publish a complete file atomically; failed exports leave the old CSV intact."""
    if current is None:return None
    _schema(db)
    current.folder.mkdir(parents=True,exist_ok=True)
    name=None
    try:
        # Keep the SQLite writer lock through replace so two Studio windows cannot publish stale exports.
        with db:
            db.execute("update career_events set game_day=game_day where id=-1")
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8-sig",newline="",dir=current.folder,
                                             delete=False,suffix=".tmp") as f:
                name=Path(f.name)
                writer=csv.writer(f,delimiter=";")
                writer.writerow(FIELDS)
                for r in db.execute("select * from career_events where career=? order by id",(current.career,)):
                    writer.writerow([_plain(x) for x in (r["recorded"],r["game_day"],r["module"],r["kind"],
                           current.club,current.club_uid,r["src"],r["source"],r["note"],r["data"])])
                f.flush();os.fsync(f.fileno())
            os.replace(name,current.csv)
            db.execute("insert or replace into career_export_state values (?,0)",(current.career,))
    finally:
        if name is not None:name.unlink(missing_ok=True)
    return current.csv


def publish(d,current,*events):
    """Keep normal module actions usable if a spreadsheet has locked the CSV."""
    if current is None:return ""
    try:
        append(d.db,current,events)
    except OSError:
        return "Verlauf gesichert. CSV konnte nicht aktualisiert werden."
    except (sqlite3.Error,ValueError):
        return "Verlauf konnte nicht aktualisiert werden."
    return ""


def log(d,module,kind,entity,source,note,data,*,expected_src=None):
    if expected_src is not None and d.src!=expected_src:return ""
    try:
        current=active(d)
    except (sqlite3.Error,ValueError):
        return "Verlauf konnte nicht aktualisiert werden."
    return publish(d,current,(module,kind,entity,source,note,data))


def archive(d,current,doc):
    if not current or not doc:return ""
    events=[]
    for game in doc.get("games",()):
        if not game.get("key"):continue
        row={k:game.get(k) for k in ("key","date","competition","opponent","gf","ga","own","other")}
        events.append(("Spielanalyse","Spielbericht",_encode(game["key"]),"Fester FM-Save",
                       f'{game["date"]} · {game["gf"]}:{game["ga"]} {game["opponent"]}',row))
    if doc.get("season"):
        events.append(("Spielanalyse","Liga-Spielerwerte",doc["date"],"Fester FM-Save",
                       f'{len(doc["season"])} Spieler mit Ligawerten',{"Jahrgangsstand":doc["date"],"Spieler":doc["season"]}))
    events.append(("Spielanalyse","Analysestand",str(doc["date"]),"Fester FM-Save",
                   f'{len(doc.get("games",()))} gespeicherte Spiele',{"Stand":doc["date"],"Build":doc["build"],
                          "Spiele":len(doc.get("games",())),"Lesbarkeit":doc.get("coverage",{})}))
    return publish(d,current,*events)


def coach_context(db,current):
    if current is None:return None
    _schema(db)
    rows=db.execute("""select * from career_events where career=? and src=?
                        and kind not in ('Spielbericht','Liga-Spielerwerte')
                        order by id desc limit 60""",(current.career,current.src))
    latest=[]
    seen=set()
    for r in rows:
        ident=(r["module"],r["kind"])
        if ident in seen:continue
        seen.add(ident)
        data=json.loads(r["data"])
        safe={k:v for k,v in data.items() if k not in {"Regeln","Entwurf","Spieler"}}
        if r["kind"]=="Labor-Entwurf" and isinstance(data.get("Entwurf"),dict):
            draft=data["Entwurf"]
            slots=draft.get("slots",[])
            safe["Formation (lokal)"]={ph:[{"Position":v.get(ph,{}).get("pos"),
                                           "Rollen-ID":v.get(ph,{}).get("role")} for v in slots]
                                        for ph in ("ip","oop")}
        latest.append({"Modul":r["module"],"Art":r["kind"],"Quelle":r["source"],
                       "FM-Datum":r["game_day"],"Eintrag":r["note"],"Daten":safe})
        if len(latest)==7:break
    for r in db.execute("""select * from career_events where career=? and src!=?
                           and kind in ('Bestätigte Erfahrung','A/B-Zuordnung')
                           and game_day!='' and game_day<=? order by id desc limit 3""",
                           (current.career,current.src,current.day)):
        latest.append({"Modul":r["module"],"Art":r["kind"],"Quelle":"Früherer FM-Stand · "+r["source"],
                       "FM-Datum":r["game_day"],"Eintrag":r["note"]})
    return {"Quelle":"Gemeinsamer lokaler Vereinsverlauf · keine Änderungen in FM",
            "Stand":current.day,"Daten":latest}

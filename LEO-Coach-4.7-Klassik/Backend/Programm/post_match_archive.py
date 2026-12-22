"""LEO Studio 3.0 - compact local post-match archive. No model or live connection."""
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import zlib

VERSION=2
SCHEMA="""
CREATE TABLE IF NOT EXISTS blob(id TEXT PRIMARY KEY, raw_bytes INTEGER NOT NULL, data BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS branch(id INTEGER PRIMARY KEY, scope TEXT NOT NULL, parent INTEGER REFERENCES branch, reason TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cursor(scope TEXT PRIMARY KEY, branch INTEGER REFERENCES branch, digest TEXT NOT NULL, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS snapshot(branch INTEGER REFERENCES branch, digest TEXT, day TEXT NOT NULL, build TEXT NOT NULL, source TEXT NOT NULL, session TEXT NOT NULL, captured TEXT NOT NULL,
 PRIMARY KEY(branch,digest)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS match(id INTEGER PRIMARY KEY, branch INTEGER REFERENCES branch, fixture TEXT NOT NULL, day TEXT NOT NULL, own INTEGER NOT NULL, opponent INTEGER NOT NULL,
 UNIQUE(branch,fixture));
CREATE INDEX IF NOT EXISTS match_day ON match(branch,day DESC);
CREATE TABLE IF NOT EXISTS evidence(match_id INTEGER REFERENCES match, kind TEXT, blob_id TEXT REFERENCES blob, snapshot TEXT, recorded TEXT NOT NULL,
 PRIMARY KEY(match_id,kind,blob_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS seen(match_id INTEGER, kind TEXT, blob_id TEXT, snapshot TEXT,
 FOREIGN KEY(match_id,kind,blob_id) REFERENCES evidence(match_id,kind,blob_id), PRIMARY KEY(match_id,kind,blob_id,snapshot)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS evidence_kind ON evidence(kind,match_id);
"""
REVISION_SCHEMA="""
CREATE TABLE IF NOT EXISTS revision(
 branch INTEGER NOT NULL, digest TEXT NOT NULL, save_digest TEXT NOT NULL,
 reader_version TEXT NOT NULL, schema_version TEXT NOT NULL, payload_digest TEXT NOT NULL,
 PRIMARY KEY(branch,digest),
 FOREIGN KEY(branch,digest) REFERENCES snapshot(branch,digest)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS revision_save ON revision(save_digest,branch);
"""
MAX_PAYLOAD=24*1024*1024
DIGEST=re.compile(r"[0-9a-f]{64}")
SUMMARY=("key","date","competition","season","round","matchday","league","tier","own_side","neutral","gf","ga","half_time","team_id","opponent_id","opponent","stadium","manager","table_before","table_after","team_slot","club_unique_id","inexact_time")
CATEGORIES=("passes","crosses","shots","actions")
def utc():return datetime.now(timezone.utc).isoformat(timespec="microseconds")
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
def iso(x):
    if not isinstance(x,str) or date.fromisoformat(x).isoformat()!=x:raise ValueError("Ungültiges In-Game-Datum")
    return x
def con(path):
    db=sqlite3.connect(path,timeout=12)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    rev=db.execute("PRAGMA user_version").fetchone()[0]
    if rev not in (0,1,VERSION):db.close();raise ValueError("Unbekannte Archivversion")
    if rev==0:
        if db.execute("select 1 from sqlite_master where type='table' limit 1").fetchone():
            db.close();raise ValueError("Keine LEO-3.0-Archivdatei")
    if rev in (0,1):
        try:
            db.executescript("BEGIN IMMEDIATE;\n"+SCHEMA+REVISION_SCHEMA+f"\nPRAGMA user_version={VERSION};\nCOMMIT;")
        except BaseException:
            db.close()
            raise
    return db
def put(db,obj):
    data=canonical(obj)
    if len(data)>MAX_PAYLOAD:raise ValueError("Archivkomponente zu groß")
    h=hashlib.sha256(data).hexdigest()
    db.execute("insert or ignore into blob values (?,?,?)",(h,len(data),zlib.compress(data,6)))
    return h
def get(db,digest):
    row=db.execute("select data,raw_bytes from blob where id=?",(digest,)).fetchone()
    if not row:raise ValueError("Archivkomponente fehlt")
    blob,n=row
    if not 0<=n<=MAX_PAYLOAD:raise ValueError("Archivgröße ungültig")
    reader=zlib.decompressobj()
    raw=reader.decompress(blob,n+1)
    if len(raw)!=n or not reader.eof or reader.unused_data or reader.unconsumed_tail or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Archiv-Prüfsumme oder Länge fehlerhaft")
    return json.loads(raw)
def score(g):return (g["gf"],g["ga"])
def valid(g,day,team):
    key=g.get("key")
    if not isinstance(key,(list,tuple)) or len(key)!=5 or g.get("team_id")!=team or g.get("own_side") not in ("home","away"):return False
    if not all(type(k) is int and k>0 for k in key[1:3]) or key[1]==key[2] or team not in key[1:3]:return False
    if key[1 if g["own_side"]=="home" else 2]!=team or g.get("opponent_id")!=key[2 if g["own_side"]=="home" else 1]:return False
    if not isinstance(g.get("date"),str) or key[3]!=g["date"] or iso(g["date"])>day:return False
    return all(type(n) is int and 0<=n<=250 for n in score(g))
def sections(g,allow_uncertain=False):
    yield "partie",{k:g[k] for k in SUMMARY if k in g}
    if any(isinstance(g.get(k),dict) and g[k] for k in ("own","other")):
        yield "teamberichte",{k:g[k] for k in ("own","other") if isinstance(g.get(k),dict) and g[k]}
    if g.get("players"):
        yield "spielerberichte",g["players"]
    # Only native, fixture-validated retained save records. A nearest-date guess or capture never becomes primary evidence.
    if not g.get("inexact_time") and not g.get("scene_source"):
        r=g.get("retained_events") or {}
        for k in CATEGORIES:
            src=g.get("retained_crosses") if k=="crosses" else r.get(k)
            if isinstance(src,dict):
                data={s:src[s] for s in ("own","other") if isinstance(src.get(s),list)}
                if data:yield k,data
        for kind,name in (("spielerzuordnung","event_players"),("positionspfade","event_paths"),("feldgeometrie","half_pitch")):
            if g.get(name):yield kind,g[name]
def _revision_label(value):
    if type(value) is int and value>0:
        value=str(value)
    if not isinstance(value,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._+:-]{0,127}",value):
        raise ValueError("Invalid archive reader/schema revision")
    return value

def bulk(db,doc,*,scope,digest,team,session,source="fm_save",explicit_branch=None,
         reader_version=None,schema_version=None):
    if source!="fm_save":raise ValueError("Dieses Archiv akzeptiert nur abgeschlossene Partien aus dem FM-Spielstand")
    if not all(isinstance(s,str) and DIGEST.fullmatch(s) for s in (scope,digest)):raise ValueError("Ungültige Quellidentität")
    if type(team) is not int or team<=0 or not isinstance(session,str) or not 1<=len(session)<=100:raise ValueError("Ungültiger Team- oder Sitzungsbezug")
    versioned=reader_version is not None or schema_version is not None
    if versioned:
        reader_version=_revision_label(reader_version)
        schema_version=_revision_label(schema_version)
        revision=hashlib.sha256(canonical(["leo-archive-revision-v2",digest,reader_version,schema_version])).hexdigest()
    else:
        revision=digest
    day=iso(doc["date"]);build=str(doc["build"])
    if not build.startswith("27."):raise ValueError("Nur bestätigter FM27-Quellweg")
    matches={}
    for g in doc["games"]:
        if not valid(g,day,team):continue
        k=canonical(g["key"]).decode()
        if k in matches and canonical(matches[k])!=canonical(g):raise ValueError("Mehrdeutige Partie im Import")
        matches[k]=g
    payload_digest=None
    if versioned:
        payload=hashlib.sha256(canonical([day,build])+b"\n")
        for k in sorted(matches):
            payload.update(canonical([k,list(sections(matches[k]))])+b"\n")
        payload_digest=payload.hexdigest()
    stamp=utc();db.execute("BEGIN IMMEDIATE")
    try:
        active=db.execute("select branch,digest,day from cursor where scope=?",(scope,)).fetchone()
        historical=False
        known={i for i, in db.execute("""select distinct s.branch from snapshot s
            join branch b on b.id=s.branch left join revision r on r.branch=s.branch and r.digest=s.digest
            where b.scope=? and (s.digest=? or r.save_digest=?)""",(scope,digest,digest))}
        reason=None
        if explicit_branch is not None:
            v=db.execute("select scope from branch where id=?",(explicit_branch,)).fetchone()
            if v!=(scope,):raise ValueError("Zweig gehört nicht zu diesem Verein / Speicherpfad")
            branch=explicit_branch
        elif not active:reason="Erster Import"
        elif digest==active[1]:branch=active[0]
        elif versioned and known:
            if active[0] in known:branch=active[0]
            elif len(known)==1:branch=next(iter(known))
            else:raise ValueError("Save belongs to multiple archive branches; select one")
            historical=True
        elif day<active[2]:reason="Älterer Spielstand erneut geladen"
        else:
            old={}
            for k,h in db.execute("""select m.fixture,e.blob_id from match m join evidence e on e.match_id=m.id
                                      where m.branch=? and e.kind='partie'""",(active[0],)):
                if k in matches:old.setdefault(k,set()).add(score(get(db,h)))
            if not old:reason="Kein sicherer Partienüberlapp"
            elif any(scores!={score(matches[k])} for k,scores in old.items()):reason="Abweichende Ergebnisse im Überlapp"
            else:branch=active[0]
        if reason:
            branch=db.execute("insert into branch(scope,parent,reason,created) values (?,?,?,?)",(scope,active[0] if active else None,reason,stamp)).lastrowid
        historical=historical or bool(versioned and active and digest!=active[1] and branch in known)
        if db.execute("select 1 from snapshot where branch=? and digest=?",(branch,revision)).fetchone():
            if versioned and db.execute("select payload_digest from revision where branch=? and digest=?",
                                        (branch,revision)).fetchone()!=(payload_digest,):
                raise ValueError("Conflicting data for the same save/reader/schema revision")
            if not historical:
                db.execute("insert or replace into cursor values (?,?,?,?)",(scope,branch,digest,day))
            db.commit()
            return dict(branch=branch,new_matches=0,new_versions=0,repeat=True,available=len(matches),fork=reason)
        db.execute("insert into snapshot values (?,?,?,?,?,?,?)",(branch,revision,day,build,source,session,stamp))
        if versioned:
            db.execute("insert into revision values (?,?,?,?,?,?)",
                       (branch,revision,digest,reader_version,schema_version,payload_digest))
        fresh=versions=0
        for k,g in matches.items():
            fresh+=db.execute("insert or ignore into match(branch,fixture,day,own,opponent) values (?,?,?,?,?)",
                              (branch,k,g["date"],team,g["opponent_id"])).rowcount
            mid=db.execute("select id from match where branch=? and fixture=?",(branch,k)).fetchone()[0]
            for kind,obj in sections(g):
                blob=put(db,obj)
                versions+=db.execute("insert or ignore into evidence values (?,?,?,?,?)",(mid,kind,blob,revision,stamp)).rowcount
                db.execute("insert or ignore into seen values (?,?,?,?)",(mid,kind,blob,revision))
        if not historical:
            db.execute("insert or replace into cursor values (?,?,?,?)",(scope,branch,digest,day))
        db.commit()
        return dict(branch=branch,new_matches=fresh,new_versions=versions,repeat=False,available=len(matches),fork=reason)
    except BaseException:db.rollback();raise
def catalog(db,scope,branch,*,start="0001-01-01",end="9999-12-31",limit=100,offset=0):
    iso(start);iso(end)
    if not 1<=limit<=500 or offset<0:raise ValueError("Ungültige Seitengröße")
    return [dict(id=i,day=d,fixture=json.loads(k),team=t,opponent=o,kinds=(c or "").split(","))
            for i,d,k,t,o,c in db.execute("""select m.id,m.day,m.fixture,m.own,m.opponent,group_concat(distinct e.kind)
             from match m join branch b on m.branch=b.id left join evidence e on e.match_id=m.id
             where b.scope=? and m.branch=? and m.day between ? and ?
             group by m.id order by m.day desc,m.id desc limit ? offset ?""",(scope,branch,start,end,limit,offset))]
def match_versions(db,scope,branch,identity):
    columns,join=_revision_query(db)
    rows=db.execute(f"""select e.kind,e.blob_id,e.snapshot,s.day,s.build,s.captured,{columns}
        from evidence e join match m on m.id=e.match_id join branch b on b.id=m.branch
        join snapshot s on s.branch=m.branch and s.digest=e.snapshot
        {join}
        where b.scope=? and m.branch=? and m.id=? order by e.kind,s.day desc,s.captured desc""",(scope,branch,identity))
    return [dict(kind=k,digest=h,revision=src,source_save=save,reader_version=reader,
                 schema_version=schema,save_day=day,build=b,captured=at,value=get(db,h))
            for k,h,src,day,b,at,save,reader,schema in rows]
def file_id(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def import_after_save(root,doc,path,team,session,*,expected_sig=None,reader_version=None,schema_version=None):
    path=Path(path).resolve(strict=True)
    import save_source as src
    if expected_sig is None or src.sig(path)!=expected_sig:raise ValueError("Save ist nicht mehr identisch mit der gelesenen Revision.")
    digest=file_id(path)
    if src.sig(path)!=expected_sig:raise ValueError("Save hat sich während der Prüfung geändert.")
    clubs={g.get("club_unique_id") for g in doc["games"] if g.get("team_id")==team and g.get("club_unique_id")}
    if len(clubs)!=1:raise ValueError("Verein nicht eindeutig")
    key=hashlib.sha256(canonical([src.info_key(root,path),team,next(iter(clubs))])).hexdigest()
    dbpath=Path(root)/"LEO-Nachspiel.sqlite"
    with closing(con(dbpath)) as db:
        # Use the same JSON key representation for fresh payloads and SQLite-cached payloads.
        canonical_doc=json.loads(json.dumps(doc,ensure_ascii=False,allow_nan=False))
        return bulk(db,canonical_doc,scope=key,digest=digest,team=team,session=session,
                    reader_version=reader_version,schema_version=schema_version)


def open_readonly(path):
    path=Path(path).resolve(strict=True)
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=4)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    if db.execute("PRAGMA user_version").fetchone()[0] not in (1,VERSION):
        db.close();raise ValueError("Keine lesbare LEO-3.0-Archivdatei")
    return db
def _revision_query(db):
    if db.execute("PRAGMA user_version").fetchone()[0]==1:
        return "s.digest,NULL,NULL", ""
    return ("coalesce(r.save_digest,s.digest),r.reader_version,r.schema_version",
            "left join revision r on r.branch=s.branch and r.digest=s.digest")

def snapshots(db,branch,mid):
    columns,join=_revision_query(db)
    return [dict(digest=src,save_digest=save,reader_version=reader,schema_version=schema,
                 save_day=day,captured=at,build=b,kinds=tuple(k.split(",")))
            for src,day,at,b,k,save,reader,schema in db.execute(f"""select s.digest,s.day,s.captured,s.build,
                        group_concat(distinct e.kind),{columns}
                from seen e join match m on e.match_id=m.id
                join snapshot s on s.branch=m.branch and s.digest=e.snapshot
                {join}
                where m.branch=? and m.id=? group by s.digest order by s.day desc,s.captured desc""",(branch,mid))]
def view_match(db,branch,mid,digest):
    data={kind:get(db,blob) for kind,blob in db.execute("""select e.kind,e.blob_id from seen e join match m on e.match_id=m.id
               where m.branch=? and m.id=? and e.snapshot=?""",(branch,mid,digest))}
    if "partie" not in data:raise ValueError("Beobachtung nicht in diesem Zweig")
    out=dict(data["partie"])
    out.update(own=(data.get("teamberichte") or {}).get("own"),other=(data.get("teamberichte") or {}).get("other"),
               players=data.get("spielerberichte",[]),event_paths=data.get("positionspfade",{}),
               event_players=data.get("spielerzuordnung",{}),half_pitch=data.get("feldgeometrie"),scene_source="leo3_archive")
    out["retained_events"]={k:data[k] for k in ("passes","shots","actions") if k in data}
    out["retained_crosses"]=data.get("crosses")
    return out


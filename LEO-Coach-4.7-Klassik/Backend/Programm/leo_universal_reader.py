"""LEO Universal FM Reader: isolated, offline, read-only adapters."""
from __future__ import annotations
import argparse, csv, hashlib, importlib, json, os, sqlite3, sys, tempfile, time, warnings, zipfile, zlib
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import date, datetime, time as time_of_day
from enum import Enum
from pathlib import Path

TABLES = (
    "players", "contracts", "transfer_offers", "loan_offers", "transfer_windows",
    "clubs", "managed_clubs", "squad_planner", "tactics", "selections", "set_pieces",
    "player_season_stats", "player_season_history", "fixtures", "team_match_stats",
    "player_match_stats", "league_tables", "competitions", "finances",
    "match_events", "movement_paths", "training", "mentoring", "sponsorships", "facilities",
)
# (default selector, {selector: exact payload field}). Numeric equality is not cross-domain equality.
# A default identifies the record's subject, not a row ID or proof of uniqueness.
IDENTITIES = {
    "players": ("player_uid", {"player_uid":"uid","person_unique_id":"unique_id","club_uid":"club_uid","team_id":"team_id"}),
    "contracts": ("player_uid", {"player_uid":"player_uid","club_uid":"club_uid","team_id":"team_id"}),
    "transfer_offers": ("player_uid", {"player_uid":"player_uid","offer_id":"id","buyer_team_id":"buyer_team_id","seller_team_id":"seller_team_id","buyer_club_uid":"buyer_club_uid","seller_club_uid":"seller_club_uid"}),
    "loan_offers": ("player_uid", {"player_uid":"player_uid","offer_id":"id","borrower_team_id":"borrower_team_id","lender_team_id":"lender_team_id","borrower_club_uid":"borrower_club_uid","lender_club_uid":"lender_club_uid"}),
    "transfer_windows": (None, {}),
    "clubs": ("club_uid", {"club_uid":"uid","club_unique_id":"unique_id","parent_club_uid":"parent_club_uid"}),
    "managed_clubs": ("club_uid", {"club_uid":"club_uid","manager_staff_uid":"manager_staff_uid"}),
    "squad_planner": (None, {}),
    "tactics": ("team_id", {"team_id":"team_id","club_uid":"club_uid"}),
    "selections": ("player_uid", {"player_uid":"player_uid","team_id":"team_id","club_uid":"club_uid"}),
    "set_pieces": ("team_id", {"team_id":"team_id","club_uid":"club_uid"}),
    "player_season_stats": ("player_uid", {"player_uid":"player_uid","team_id":"team_id","club_uid":"club_uid"}),
    "player_season_history": ("player_uid", {"player_uid":"player_uid","team_id":"team_id","club_uid":"club_uid"}),
    "fixtures": (None, {"home_team_id":"home_team_id","away_team_id":"away_team_id","home_club_uid":"home_club_uid","away_club_uid":"away_club_uid","competition_id":"competition_id"}),
    "team_match_stats": ("team_id", {"team_id":"team_id","home_team_id":"home_team_id","away_team_id":"away_team_id","competition_id":"competition_id"}),
    "player_match_stats": ("player_uid", {"player_uid":"player_uid","opponent_team_id":"opponent_team_id","opponent_club_uid":"opponent_club_uid","competition_id":"competition_id"}),
    "league_tables": ("competition_id", {"competition_id":"competition_id"}),
    "competitions": ("competition_id", {"competition_id":"id","competition_database_id":"database_id"}),
    "finances": ("club_uid", {"club_uid":"club_uid"}),
    "match_events": (None, {}),
    "movement_paths": (None, {}),
    "training": ("team_id", {"team_id":"team_id", "club_uid":"club_uid"}),
    "mentoring": ("team_id", {"team_id":"team_id", "club_uid":"club_uid"}),
    "sponsorships": ("club_uid", {"club_uid":"club_uid"}),
    "facilities": ("club_uid", {"club_uid":"club_uid"}),
}
assert set(IDENTITIES)==set(TABLES)

def id_value(value, key):
    low=0 if (key.endswith('club_uid') or key=='competition_id') else 1
    if type(value) is int and low<=value<10**19: return str(value)
    if type(value) is str and 0<len(value)<=19 and value.isascii() and value.isdigit() and int(value)>=low:
        return str(int(value))
    return None


def team_reports(row):
    """Report-subject membership, not simply participation in a fixture."""
    home=id_value(row.get("home_team_id"),"team_id")
    away=id_value(row.get("away_team_id"),"team_id")
    if row.get("report_rows") is not None:
        packs=row["report_rows"]
        if not isinstance(packs,list) or not home or not away or home==away:
            return []
    else:
        packs=[row]
    result=[]
    for part in packs:
        if not isinstance(part,dict): continue
        member=id_value(part.get("team_id"),"team_id")
        if not member or (home and away and member not in (home,away)): continue
        is_home=part.get("is_home")
        if type(is_home) is bool and home and away and is_home!=(member==home): continue
        if part is not row and any(part.get(k) is not None and row.get(k) is not None and str(part[k])!=str(row[k])
                                   for k in ("home_team_id","away_team_id","competition_id","date","kick_off_time")):
            continue
        fixture=tuple(row.get(k) for k in ("competition_id","home_team_id","away_team_id","date","kick_off_time"))
        canonical=json.dumps(part,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))
        digest=hashlib.sha256(canonical.encode()).digest()
        key=(member,tuple(str(v) for v in fixture)) if all(v is not None and v!="" for v in fixture) else (member,digest)
        result.append((member,key,digest))
    return result

def diagnostic(exc, table, backend, build, step):
    """Allowlist known public format-check phrases; avoid disclosing save metadata or paths."""
    kind=type(exc).__name__
    if isinstance(exc,json.JSONDecodeError):
        message=f"Invalid JSON at line {exc.lineno}, column {exc.colno}."
    elif isinstance(exc,UnicodeError):
        message="Entry is not valid UTF-8."
    elif isinstance(exc,(zipfile.BadZipFile,zlib.error,EOFError)):
        message="ZIP entry integrity check failed."
    elif isinstance(exc,KeyError):
        message="Expected field is missing."
    elif kind=="ReaderCheckError":
        raw=str(exc).casefold()
        for terms, description in (
            (("set-piece",),"Native set-piece boundary or marker did not validate."),
            (("set piece",),"Native set-piece boundary or marker did not validate."),
            (("tactic",),"Native tactic structure did not validate."),
            (("fixture",),"Native fixture structure did not validate."),
            (("layout",),"Native layout did not validate."),
        ):
            if all(t in raw for t in terms):
                message=description
                break
        else: message="The native reader rejected this section; no privacy-safe specific detail matched."
    elif isinstance(exc,TypeError):
        message="Unexpected record or field type."
    elif isinstance(exc,ValueError):
        message="Invalid value or record shape."
    elif isinstance(exc,OSError):
        message="IO error while reading this section."
    else:
        message="Unexpected error; unrecognized details omitted."
    build=build if isinstance(build,str) and __import__("re").fullmatch(r"[0-9.+-]{1,40}",build) else None
    result={"kind":kind,"message":message,"table":table,"reader_version":backend,"build":build,"step":step}
    if kind=="ReaderCheckError" and "tactics_man" in str(exc).casefold() and table in {"tactics","selections","set_pieces"}:
        result["section"]="tactics_man"
    return result


def require_version(db):
    info=db.execute("SELECT payload FROM source WHERE key='schema'").fetchone()
    if not info or json.loads(info[0])!=3: raise ValueError("Rebuild catalogue with Reader 0.2.1; older indexes are not compatible")

SCHEMA = """
CREATE TABLE source(key TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE dataset(name TEXT PRIMARY KEY, state TEXT NOT NULL, row_count INTEGER NOT NULL,
                     backend TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE record(dataset TEXT NOT NULL REFERENCES dataset(name), ordinal INTEGER NOT NULL,
                    uid TEXT, name TEXT, payload TEXT NOT NULL,
                    PRIMARY KEY(dataset,ordinal)) WITHOUT ROWID;
CREATE INDEX record_uid ON record(dataset,uid);
CREATE TABLE identity(dataset TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, ordinal INTEGER NOT NULL,
                      PRIMARY KEY(dataset,key,value,ordinal),
                      FOREIGN KEY (dataset,ordinal) REFERENCES record(dataset,ordinal) ON DELETE CASCADE
                     ) WITHOUT ROWID;
"""
MAX_EXPORT_BYTES = 64 * 1024 * 1024
STATUSES = ("available", "partial", "empty", "error", "unsupported")
FORTUNA_MAP = {
    "kader.json": {"players": None},
    "taktik.json": {"tactics": "tactics", "selections": "stored_selection", "set_pieces": "stored_set_piece_slots"},
    "saison.json": {"player_season_stats": "player_season_native", "league_tables": "league_tables"},
    "spielplan.json": {"fixtures": None},
    "native-spielberichte.json": {"team_match_stats": None},
    "native-spielerhistorie.json": {"player_match_stats": None},
}

def serial(v):
    if isinstance(v, Enum): return {"code": v.value, "label": v.name}
    if is_dataclass(v) and not isinstance(v, type):
        return {f.name: serial(getattr(v, f.name)) for f in fields(v)}
    if isinstance(v, Mapping): return {str(k): serial(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [serial(x) for x in v]
    if isinstance(v, (date, datetime, time_of_day)): return v.isoformat()
    if isinstance(v, bytes): return {"raw_hex": v.hex()}
    if v is None or isinstance(v, (str, bool, int, float)): return v
    raise TypeError("Unsupported reader value: " + type(v).__name__)

def tojson(v):
    return json.dumps(serial(v), ensure_ascii=False, allow_nan=False, separators=(",",":"))

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()

def db_open(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)

def write_dataset(db, table, backend, rows=(), state=None, details=None):
    if state is not None and state not in STATUSES: raise ValueError(state)
    facts = dict(details or {})
    db.execute("SAVEPOINT section")
    try:
        db.execute("INSERT INTO dataset VALUES (?,?,?,?,?)",(table,"empty",0,backend,"{}"))
        count=0
        covered = {}
        default_key, id_fields = IDENTITIES[table]
        indexed = {}
        team_links = {}
        team_conflicts=set()
        duplicate_links=0
        for count, item in enumerate(rows,1):
            row=serial(item)
            if not isinstance(row, dict): raise TypeError("Expected object record")
            identifiers={k:v for k,f in id_fields.items() if (v:=id_value(row.get(f),k)) is not None}
            uid=identifiers.get(default_key)
            for k in identifiers:
                if table!="team_match_stats" or k!="team_id": indexed[k]=indexed.get(k,0)+1
            name=row.get("name")
            for key, value in row.items():
                if value is not None: covered[key]=covered.get(key,0)+1
            db.execute("INSERT INTO record VALUES (?,?,?,?,?)",(table,count,str(uid) if uid is not None else None,
                       name if isinstance(name,str) else None,tojson(row)))
            db.executemany("INSERT INTO identity VALUES (?,?,?,?)",((table,k,v,count) for k,v in identifiers.items() if k!=default_key))
            if table=="team_match_stats":
                for member,natural,signature in team_reports(row):
                    if natural in team_links:
                        if team_links[natural][1]==signature: duplicate_links+=1
                        else: team_conflicts.add(natural)
                    else: team_links[natural]=(count,signature)
        if table=="team_match_stats":
            links={(table,"team_id",natural[0],value[0]) for natural,value in team_links.items() if natural not in team_conflicts}
            db.executemany("INSERT INTO identity VALUES (?,?,?,?)",sorted(links))
            indexed["team_id"]=len(links)
            facts["team_subjects"]={"indexed":len(links),"consolidated_duplicate_links":duplicate_links,"withheld_conflicts":len(team_conflicts)}
        if covered: facts["non_null_fields"] = dict(sorted(covered.items()))
        facts["identity"]={"default":default_key,"selectors":dict(id_fields),"indexed_rows":indexed}
        chosen = state or ("available" if count else "empty")
        db.execute("UPDATE dataset SET state=?,row_count=?,detail=? WHERE name=?",
                   (chosen,count,tojson(facts),table))
        db.execute("RELEASE section")
        db.commit()
    except Exception:
        db.execute("ROLLBACK TO section")
        db.execute("RELEASE section")
        raise

def manifest(db, facts):
    db.executemany("INSERT INTO source VALUES (?,?)", ((k,tojson(v)) for k,v in facts.items()))
    db.commit()

def public_status(package, record, level=0):
    if level>3 or not is_dataclass(record): return {}
    ans = {}
    for f in fields(record):
        try:
            mark=package.field_status(type(record),f.name)
        except KeyError:
            mark=None
        if mark is not None: ans[f.name]=str(getattr(mark,"value",mark))
        v=getattr(record,f.name)
        if is_dataclass(v):
            child = public_status(package,v,level+1)
            ans.update({f.name+"."+k:x for k,x in child.items()})
    return ans

def native(db, path, selected, vendor=None):
    if vendor is None:
        preferred=Path(__file__).resolve().parent/'vendor-0.20.0'
        if preferred.is_dir(): vendor=preferred
    if vendor is not None: sys.path.insert(0,str(vendor.resolve()))
    cached=sys.modules.get('fmsave')
    if cached is not None and vendor is not None:
        if not Path(cached.__file__).resolve().is_relative_to(vendor.resolve()):
            raise RuntimeError('Reader version switch requires a new process')
    api=importlib.import_module("fmsave")
    backend=f"fmsave {api.__version__}"
    from tactics_compat_03 import install as tactic_layout, phase_checks
    with tactic_layout(api) as layout_state, api.open(path) as game:
        info=game.info
        manifest(db,{"format":".fm","source_scope":"entire save (unless indicated by dataset)",
                     "edition":info.game,"build":info.build,"build_known_by_reader":info.known_build,
                     "game_date":info.game_date,"reader":backend})
        for name in selected:
            method=getattr(game,name,None)
            if not callable(method):
                write_dataset(db,name,backend,state="unsupported",details={"reason":"public_method_not_available"})
                print(name,"unsupported",flush=True); continue
            start=time.monotonic()
            step="read_native_section"
            try:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    rows=method()
                step="normalize_and_index"
                detail={"warnings": sorted({x.category.__name__ for x in caught}),"reader_seconds":round(time.monotonic()-start,3)}
                if rows and hasattr(api,"field_status"):
                    try: detail["upstream_field_status"]=public_status(api,rows[0])
                    except (TypeError,KeyError,ValueError,AttributeError): detail["field_status_unavailable"]=True
                field_notes = detail.get("upstream_field_status", {})
                state = "partial" if caught or not info.known_build or "unconfirmed" in field_notes.values() else None
                if name in {"tactics","squad_planner","selections","set_pieces","managed_clubs"}:
                    detail["qualification"]="Only stored rows exposed by the reader; not proof of the active lineup or schedule."
                if name=="tactics":
                    detail["qualification"]="Raw instructions and unknown role codes stay raw. Stored tactic does not prove active tactic."
                if name in {"tactics","selections","set_pieces"}:
                    detail["tactics_layout_variant"]="four_taker_markers_checked" if layout_state["applied"] else "upstream"
                    if layout_state["applied"] and rows: state="partial"
                if name=="tactics":
                    projected=[]
                    for record in rows:
                        obj=serial(record)
                        obj["leo_phase_coverage"]=phase_checks(record.slots)
                        projected.append(obj)
                    rows=projected
                write_dataset(db,name,backend,rows,state,detail)
                print(name,len(rows),state or ("available" if rows else "empty"),flush=True)
                del rows
            except Exception as exc:
                write_dataset(db,name,backend,state="error",details=diagnostic(exc,name,backend,info.build,step))
                print(name,type(exc).__name__,flush=True)

def ziprows(obj):
    if isinstance(obj,list): return obj
    if isinstance(obj,dict):
        for k in ("records","rows","players","tactics","lineup","matches","stats"):
            if isinstance(obj.get(k),list): return obj[k]
    raise ValueError("No compatible row list")

def exports(db, path, table=None):
    ext=path.suffix.lower()
    if ext==".zip":
        backend="LEO Fortuna analysis export"
        with zipfile.ZipFile(path) as z:
            seen={}
            for n in z.infolist():
                if n.filename in seen: raise ValueError("Duplicate archive entry")
                seen[n.filename]=n
            keys=sorted(set(seen)&FORTUNA_MAP.keys())
            if not keys: raise ValueError("Unrecognized export, no matching entry")
            remaining=MAX_EXPORT_BYTES
            meta={}
            if "manifest.json" in seen and seen["manifest.json"].file_size < 262144:
                try:
                    candidate=json.loads(z.read(seen["manifest.json"]))
                    if not isinstance(candidate,dict): raise ValueError("Expected object")
                    meta={k:candidate[k] for k in ("game","build","game_date","scope","source_sha256") if isinstance(candidate.get(k),str)}
                    if isinstance(candidate.get("reader"),str): meta["source_reader"]=candidate["reader"]
                except (ValueError,TypeError,UnicodeError,zipfile.BadZipFile,zlib.error,EOFError,RecursionError,OSError,RuntimeError,NotImplementedError) as exc:
                    meta["manifest_error"]=diagnostic(exc,"manifest",backend,None,"read_export_json")
            manifest(db,{"format":".zip","reader":backend,"source_scope":"selected Fortuna export",**meta})
            for k in sorted(keys,key=lambda name:(name=="taktik.json",name)):
                try:
                    size=seen[k].file_size
                    if size>remaining: raise ValueError("Export entry exceeds remaining size budget")
                    remaining-=size
                    doc=json.loads(z.read(seen[k]))
                except (ValueError,TypeError,UnicodeError,zipfile.BadZipFile,zlib.error,EOFError,RecursionError,OSError,RuntimeError,NotImplementedError) as exc:
                    for name in FORTUNA_MAP[k]:
                        write_dataset(db,name,backend,state="error",details={**diagnostic(exc,name,backend,meta.get("build"),"read_export_json"),"entry":k})
                    continue
                for name, field in FORTUNA_MAP[k].items():
                    try:
                        val = doc[field] if field else doc
                        rows = ziprows(val) if val is not None else []
                        write_dataset(db,name,backend,rows,"partial" if rows else "unsupported",
                                      {"entry":k,"basis":"scoped historical export; absent or empty means no usable rows from this export", 
                                       "grouping":"one export record per paired match" if name=="team_match_stats" else None})
                    except (ValueError,TypeError,KeyError,zipfile.BadZipFile) as exc:
                        write_dataset(db,name,backend,state="error",details={**diagnostic(exc,name,backend,meta.get("build"),"normalize_export_dataset"),"entry":k})
            for name in set(TABLES)-{n for k in keys for n in FORTUNA_MAP[k]}:
                write_dataset(db,name,backend,state="unsupported",details={"reason":"not_in_export"})
    else:
        if table not in TABLES: raise ValueError("Specify a known dataset for CSV or JSON")
        if path.stat().st_size>MAX_EXPORT_BYTES: raise ValueError("Export too big")
        backend="user-provided tabular export"
        manifest(db,{"format":ext,"reader":backend,"source_scope":"provided export only"})
        if ext==".csv":
            with path.open(encoding="utf-8-sig",newline="") as f:
                head=f.read(4096); f.seek(0)
                try: dia=csv.Sniffer().sniff(head,delimiters=",;\t")
                except csv.Error: dia="excel"
                rows=csv.DictReader(f,dialect=dia)
                if not rows.fieldnames or len(set(rows.fieldnames))!=len(rows.fieldnames):
                    raise ValueError("Invalid/duplicate CSV headers")
                write_dataset(db,table,backend,rows,"partial",{"types":"CSV strings, no inferred values"})
        else:
            rows=ziprows(json.loads(path.read_text(encoding="utf-8-sig")))
            write_dataset(db,table,backend,rows,"partial" if rows else "empty")
        for name in set(TABLES)-{table}: write_dataset(db,name,backend,state="unsupported")

def compile_catalog(path, dest, selected=TABLES, vendor=None, table=None, *, source_signature=None):
    path,dest=path.resolve(strict=True),dest.resolve()
    if dest.exists() or dest.suffix.lower()!=".sqlite": raise ValueError("Destination must be a new .sqlite file")
    ext=path.suffix.lower()
    if ext not in (".fm",".zip",".json",".csv"): raise ValueError("Unsupported format; no claim about contained data")
    def check_signature():
        if source_signature is None: return
        st=path.stat()
        if (st.st_size,st.st_mtime_ns)!=tuple(source_signature):
            raise ValueError("Die bestätigte Save-Version ist nicht mehr auf der Platte.")
    check_signature()
    before=sha(path)
    fd,tmp=tempfile.mkstemp(prefix=".leo-reader-",suffix=".sqlite",dir=dest.parent)
    os.close(fd)
    try:
        with __import__('contextlib').closing(sqlite3.connect(tmp)) as db:
            db.executescript(SCHEMA)
            db.execute("PRAGMA foreign_keys=ON")
            manifest(db,{"schema":3,"sha256":before,"file_bytes":path.stat().st_size})
            if ext==".fm": native(db,path,selected,vendor)
            else: exports(db,path,table)
            if sha(path)!=before: raise RuntimeError("Source changed during read; catalogue not published")
            if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise RuntimeError("DB integrity check failed")
        check_signature()
        if dest.exists(): raise ValueError("Destination appeared during import")
        os.rename(tmp,dest)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def status(db):
    return {"source":{k:json.loads(v) for k,v in db.execute("SELECT key,payload FROM source")},
            "datasets":[{"name":r[0],"state":r[1],"row_count":r[2],"backend":r[3],"detail":json.loads(r[4])}
                        for r in db.execute("SELECT * FROM dataset ORDER BY name")]}

def page(db,name,after=0,limit=100,uid=None,key=None):
    require_version(db)
    if not 1<=limit<=500 or after<0: raise ValueError("Invalid page")
    info=db.execute("SELECT state,row_count FROM dataset WHERE name=?",(name,)).fetchone()
    if info is None: return {"dataset":name,"state":"not_tested","row_count":None,"records":[],"next_after":None}
    default, fields = IDENTITIES[name]
    if key is not None and uid is None: raise ValueError("A selector needs an ID")
    selected=key if key is not None else default
    query="SELECT ordinal,payload FROM record WHERE dataset=? AND ordinal>?"
    args=[name,after]
    use_link=False
    if uid is not None:
        value=id_value(uid,selected) if selected else None
        if selected not in fields or value is None: raise ValueError("No matching ID selector for this dataset")
        use_link=selected!=default or (name=="team_match_stats" and selected=="team_id")
        if not use_link:
            query=query.replace("FROM record WHERE", "FROM record INDEXED BY record_uid WHERE",1)+" AND uid=?"
            args.append(value)
        else:
            query=("SELECT i.ordinal,r.payload FROM identity i JOIN record r ON i.dataset=r.dataset AND i.ordinal=r.ordinal "
                   "WHERE i.dataset=? AND i.ordinal>? AND i.key=? AND i.value=?")
            args.extend((selected,value))
    order="i.ordinal" if use_link else "ordinal"
    vals=db.execute(query+" ORDER BY "+order+" LIMIT ?",(*args,limit+1)).fetchall()
    match_count=None
    if name=="team_match_stats" and uid is not None:
        match_count=db.execute("SELECT COUNT(*) FROM identity WHERE dataset=? AND key=? AND value=?", (name,selected,value)).fetchone()[0]
    return {"matching_rows":match_count,"dataset":name,"state":info[0],"row_count":info[1],"identity_key":selected if uid is not None else None,
            "records":[json.loads(v) for _,v in vals[:limit]],"next_after":vals[limit-1][0] if len(vals)>limit else None}

def main(argv=None):
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("build")
    b.add_argument("input",type=Path); b.add_argument("catalog",type=Path)
    b.add_argument("--vendor",type=Path); b.add_argument("--only",nargs="+",choices=TABLES); b.add_argument("--table",choices=TABLES)
    s=sub.add_parser("status"); s.add_argument("catalog",type=Path)
    d=sub.add_parser("query"); d.add_argument("catalog",type=Path);d.add_argument("dataset",choices=TABLES)
    d.add_argument("--after",type=int,default=0); d.add_argument("--limit",type=int,default=100);d.add_argument("--uid");d.add_argument("--key")
    ns=p.parse_args(argv)
    if ns.action=="build":
        compile_catalog(ns.input,ns.catalog,ns.only or TABLES,ns.vendor,ns.table)
    else:
        with db_open(ns.catalog) as db:
            result=status(db) if ns.action=="status" else page(db,ns.dataset,ns.after,ns.limit,ns.uid,ns.key)
            print(tojson(result))

if __name__=="__main__":
    main()

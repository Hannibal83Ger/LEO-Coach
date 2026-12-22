"""Inventory local FM files without opening protected containers or modifying sources."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import json, os, sqlite3
from save_source import documents

TEMPLATE = {".fmf", ".tac"}
KINDS = {".fm":"Spielstand", ".fmf":"Vorlage", ".tac":"Vorlage", ".pkm":"Spielarchiv",
         ".lnc":"Datenbank-Namen", ".edt":"Datenbank-Regeln", ".dbc":"Datenbank-Paket"}
DB_PACKAGES = {"2700_fm"}
USER_DIRS = {"games","tactics","schedules","set pieces","editor data","matches","Gamepass","Game Pass","Xbox"}

def roots():
    user=[p / "Sports Interactive" / "Football Manager 27" for p in documents()]
    if os.environ.get("LOCALAPPDATA"):
        user.append(Path(os.environ["LOCALAPPDATA"]) / "Sports Interactive" / "Football Manager 27")
    installs=[]
    if os.name=="nt":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            for folder in ("GamePass","XboxGames"):
                candidate=Path(f"{letter}:/{folder}/Football Manager 27/Content")
                if candidate.is_dir():installs.append(candidate)
    return list(dict.fromkeys(user+installs))

def entries(roots):
    from football_archives import inspect_archive
    seen=set()
    for root in roots:
        root=Path(root)
        if not root.is_dir():continue
        parent=root.resolve()
        root_children=[root/x for x in USER_DIRS|{"shared","database","data","Content"} if (root/x).is_dir()]
        for current,dirs,files in os.walk(root,followlinks=False):
            here=Path(current)
            keep=[]
            for item in dirs:
                q=here/item
                if here==root and q not in root_children:continue
                try:
                    stat=q.stat(follow_symlinks=False)
                    if q.is_symlink() or getattr(stat,"st_file_attributes",0)&0x400 or not q.resolve().is_relative_to(parent):continue
                except OSError:continue
                if item.casefold() in DB_PACKAGES:
                    ident=os.path.normcase(str(q.resolve()))
                    if ident not in seen:
                        seen.add(ident)
                        yield ident,"Native FM27-Datenbank","nur inventarisiert",0,stat.st_mtime_ns,"{}"
                keep.append(item)
            dirs[:]=keep
            for name in files:
                p=here/name
                kind=KINDS.get(p.suffix.casefold())
                if name.casefold() in DB_PACKAGES:kind="Native FM27-Datenbank"
                if not kind:continue
                try:
                    st=p.stat(follow_symlinks=False)
                    if p.is_symlink() or getattr(st,"st_file_attributes",0)&0x1400:continue
                    ident=os.path.normcase(str(p.resolve()))
                except OSError:continue
                if ident in seen:continue
                seen.add(ident)
                state="bei Bedarf lesen" if p.suffix.casefold()==".fm" else "nur inventarisiert"
                meta={}
                if p.suffix.casefold() in TEMPLATE and st.st_size<=64*1024*1024:
                    try:
                        meta=inspect_archive(p)
                        state=str(meta.get("status") or meta.get("state") or meta.get("access") or "geprüft")
                    except (OSError,ValueError,TypeError) as e:
                        state=f"nicht lesbar: {type(e).__name__}"
                yield ident,kind,state,st.st_size,st.st_mtime_ns,json.dumps(meta,ensure_ascii=False,default=str)

def save(root, extra=()):
    found=roots()+[Path(x) for x in extra]
    with closing(sqlite3.connect(Path(root)/"fm-save-snapshots.sqlite3")) as db,db:
        db.execute("""CREATE TABLE IF NOT EXISTS local_fm_files(path TEXT PRIMARY KEY, kind TEXT, status TEXT,
                      size INTEGER, mtime_ns INTEGER, metadata TEXT, indexed_at TEXT)""")
        stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows=[(*x,stamp) for x in entries(found)]
        db.executemany("INSERT OR REPLACE INTO local_fm_files VALUES(?,?,?,?,?,?,?)",rows)
    return rows

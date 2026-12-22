"""Offline-only dispatch. Individual pages keep their existing local projections."""
import time
from source_plan341 import PLAN

from pathlib import Path
import hashlib,json,os,re,sqlite3
from contextlib import closing

REVISION=re.compile(r"fm27:[a-f0-9]{64}")
WORKING=re.compile(r"[a-f0-9]{24}-[0-9]+\.fm")


def committed(root,db=None,*,allow_inherited_read=False):
    """Return one finalized (scouting revision, working copy, career anchor)."""
    try:
        root=Path(root)
        base=(root/"save-shadows").resolve(strict=True)
        with (base/"watch.json").open("rb") as f:
            raw=f.read(256001)
        if len(raw)>256000:return None
        state=json.loads(raw)
        anchor=state["active"]
        if not Path(anchor).is_absolute():return None
        key=hashlib.sha256(os.path.normcase(str(Path(anchor).resolve())).encode()).hexdigest()[:24]
        entry=state["careers"][key]
        src=entry["src"]
        path=Path(entry["working"]).resolve(strict=True)
        allowed={base/key}
        if allow_inherited_read and db is not None:
            # Same explicitly trusted legacy shadow root as shadow_save4.original.
            legacy=Path(__file__).resolve().parents[3]/"LEO-Coach-4.2-Woelkchen-Design"/"Backend"/"Daten"/"save-shadows"
            allowed.add(legacy.resolve()/key)
        if (not REVISION.fullmatch(src) or path.parent not in allowed
            or not WORKING.fullmatch(path.name) or not path.is_file()
            or not _anchor(path,anchor)):return None
        if db is not None:
            present=db.execute("select 1 from sources where id=?",(src,)).fetchone()
        else:
            present=_indexed(root/"Scouting.sqlite",src)
        if not present:return None
        return src,str(path),anchor
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error,RecursionError):
        return None


def _indexed(path,src):
    from offline_data4 import connect
    sql="select 1 from sources where id=?"
    try:
        with closing(connect(path)) as read:
            return read.execute(sql,(src,)).fetchone()
    except sqlite3.OperationalError as exc:
        # A non-writable probe cannot open an idle WAL database that has no
        # sidecars. Do not ignore a WAL when any sidecar or concurrent change
        # could hide a newer transaction.
        if getattr(exc,"sqlite_errorcode",None)!=sqlite3.SQLITE_CANTOPEN:raise
        path=path.resolve(strict=True)
        sidecars=tuple(path.with_name(path.name+suffix) for suffix in ("-wal","-shm"))
        if any(f.exists() for f in sidecars):raise
        before=path.stat()
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as read:
            read.execute("PRAGMA trusted_schema=OFF")
            row=read.execute(sql,(src,)).fetchone()
        if path.stat()!=before or any(f.exists() for f in sidecars):return None
        return row


def _anchor(path,anchor):
    from shadow_save4 import read_json
    try:return read_json(Path(path).with_suffix(".origin.json"),{}).get("anchor")==anchor
    except (OSError,ValueError,TypeError,AttributeError):return False


def request(d,scope,poll=False):
    if scope=="*":scope=getattr(d,"pname","")
    if scope not in PLAN:return ""
    label,detail=PLAN[scope]
    if poll:d.poll_save()
    if not getattr(d,"track",None):
        return f"{label}: kein bestätigter Spielstand ausgewählt."
    return f"{label}: {detail}."


def resync(d):
    from tkinter import messagebox
    if messagebox.askokcancel("Lokalen Save übernehmen",
            "Speichere zuerst in FM. LEO übernimmt nur die gespeicherte Datei und ändert nichts am Spiel.",
            parent=d.r):
        d.refresh()

def click(d):
    now=time.monotonic()
    if now-getattr(d,"last_sync_clicked",0)<1:return
    d.last_sync_clicked=now
    page=getattr(d,"pname","")
    result=request(d,page,poll=True)
    if page=="Training" and getattr(d,"training_panel",None):d.training_panel.refresh()
    if page=="Scouting":d.scan_fees()
    if result:d.status.set(result)

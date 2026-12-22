"""One low-priority collector process preserves finalized MatchLens archives; local only."""
from pathlib import Path
import threading,subprocess,sys,json,os,time
PROJECT=Path(__file__).resolve().parents[3]
COLLECTOR=Path(os.environ.get('LEO_READER_ROOT',str(PROJECT/'FM27-Reader'))).expanduser()/'matcharchive.py'
STORE=Path(os.environ.get('LEO_MATCH_ARCHIVE',str(PROJECT/'Daten'/'MatchLens-Archiv'))).expanduser()

def run(mode):
    source=os.environ.get('LEO_MATCH_SOURCE')
    if not COLLECTOR.is_file():return None
    if source and Path(source).expanduser().is_dir(): STORE.mkdir(parents=True,exist_ok=True)
    if not STORE.is_dir() or (mode=='--fast-known' and not source):return None
    args=[sys.executable,'-B','-u',str(COLLECTOR),'--store',str(STORE),mode]
    if source:args.extend(['--source',str(Path(source).expanduser())])
    opts=dict(capture_output=True,timeout=120,check=False)
    if os.name=='nt':opts['creationflags']=0x08000000|0x00004000
    try:
        p=subprocess.run(args,**opts)
        if p.returncode!=0:return None
        if mode in ('--summary','--report'):return json.loads(p.stdout)
        return True
    except (OSError,ValueError,subprocess.TimeoutExpired):return None

def summary():
    import sqlite3,contextlib
    path=STORE/'matcharchive.sqlite'
    if not path.is_file():return {"state":"NOT_INITIALIZED","integrity_checked":False,"archives":0}
    try:
        with contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as c:
            items=c.execute("SELECT status,count(*),coalesce(sum(bytes),0),coalesce(sum(frames),0) FROM archives GROUP BY status").fetchall()
            return {"state":"READY","archives":sum(x[1] for x in items),"bytes":sum(x[2] for x in items),"semantic_frames":sum(x[3] for x in items),"counts":{x[0]:x[1] for x in items},"failed_sources":c.execute("SELECT count(*) FROM failed").fetchone()[0],"origins":c.execute("SELECT count(*) FROM origins").fetchone()[0],"last_import_utc":c.execute("SELECT max(imported_utc) FROM archives").fetchone()[0],"integrity_checked":False}
    except (OSError,sqlite3.Error):return None

def start():
    stop=threading.Event()
    def work():
        last_report=0
        while not stop.is_set():
            if time.monotonic()-last_report>3600 or not last_report:
                run('--report');last_report=time.monotonic()
            run('--fast-known')
            if stop.wait(45):break
    threading.Thread(target=work,daemon=True,name='LEO lossless archive watch').start()
    return stop


"""Discover local FM27 saves and import a scouting snapshot without modifying FM."""
import os, re, ctypes, time, sys, json, sqlite3, hashlib, warnings
from datetime import datetime
from pathlib import Path
from collections.abc import Mapping
from dataclasses import fields,is_dataclass
from enum import Enum
from contextlib import closing
import scouting as s

def documents():
    home=Path.home()
    out=[home/"Documents",home/"OneDrive"/"Documents"]
    if sys.platform=="win32":
        try:
            from ctypes import wintypes
            b=ctypes.create_unicode_buffer(260)
            f=ctypes.windll.shell32.SHGetFolderPathW
            f.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR]
            f.restype=ctypes.c_long
            if f(None,5,None,0,b)==0 and b.value:out.insert(0,Path(b.value))
        except (AttributeError,OSError):pass
    for k in ("OneDrive","OneDriveConsumer","OneDriveCommercial"):
        if os.environ.get(k):out.append(Path(os.environ[k])/"Documents")
    return out

def default_dirs():
    locations=[p/"Sports Interactive"/"Football Manager 27" for p in documents()]
    if os.environ.get("LOCALAPPDATA"):
        locations.append(Path(os.environ["LOCALAPPDATA"])/"Sports Interactive"/"Football Manager 27")
    return [p/v/"games" for p in locations for v in ("","Gamepass","Game Pass","Xbox")]

def discover(folders=None):
    seen=set();found=[]
    for parent in default_dirs() if folders is None else folders:
        try:
            for p in Path(parent).iterdir():
                if p.suffix.casefold()!=".fm" or p.is_symlink():continue
                try:
                    stat=p.stat()
                    # Empty/online-only placeholders are not valid saves.
                    if stat.st_size<1024 or getattr(stat,"st_file_attributes",0)&0x1000 or not p.is_file():continue
                    p=p.resolve()
                    if p in seen:continue
                    seen.add(p);found.append((stat.st_mtime_ns,p))
                except OSError:continue
        except OSError:continue
    return [p for _,p in sorted(found,key=lambda r:(-r[0],str(r[1]).casefold()))]

def info_key(root,path):
    # Stable in-place reloads; no implicit cross-career merge.
    from shadow_save4 import original
    return hashlib.sha256(os.path.normcase(str(original(path))).encode("utf-8")).hexdigest()

def sig(path):
    q=Path(path).stat()
    return q.st_size,q.st_mtime_ns

def num(x,lo,hi):
    return x if isinstance(x,int) and not isinstance(x,bool) and lo<=x<=hi else None

def plain(x):
    if is_dataclass(x):return {f.name:plain(getattr(x,f.name)) for f in fields(x)}
    if isinstance(x,Enum):return plain(x.value)
    if isinstance(x,Mapping):return {str(plain(k)):plain(v) for k,v in x.items()}
    if isinstance(x,(tuple,list,set,frozenset)):return [plain(q) for q in x]
    if x is None or isinstance(x,(str,int,bool,float)):return x
    return str(x)

def cells(x):
    bundle=[("Spieler-ID",x.uid)]
    for k in ("nationalities","preferred_foot","height_cm","birth_date","left_foot","right_foot","personality","attributes","contract"):
        if hasattr(x,k) and getattr(x,k) is not None:
            v=plain(getattr(x,k))
            if isinstance(v,dict):
                for a,b in v.items():
                    if b is not None and not isinstance(b,(list,dict)):
                        name=a.replace("_"," ").capitalize()
                        bundle.append((("Vertrag · " if k=="contract" else "")+name,b))
            elif isinstance(v,list):bundle.append((k.replace("_"," ").title(),", ".join(str(a) for a in v)))
            else:bundle.append((k.replace("_"," ").title(),v))
    if hasattr(x,"traits"):
        known=[name for item in (x.traits or ()) if (name:=getattr(getattr(item,"label",None),"name",None))
               and name!="UNKNOWN"]
        bundle.append(("Belegte Spielermerkmale",", ".join(sorted(set(known)))))
        unknown=sum(getattr(getattr(item,"label",None),"name","UNKNOWN")=="UNKNOWN" for item in (x.traits or ()))
        if unknown:bundle.append(("Nicht benannte Spielermerkmale",unknown))
    if hasattr(x,"positions") and x.positions:
        for code,value in plain(x.positions).items():
            if isinstance(value,int) and 1<=value<=20:bundle.append(("Positionswert "+code,value))
    return bundle

def setting(db,name):
    x=db.execute("select value from settings where key=?",(name,)).fetchone()
    return x[0] if x else None

def import_save(root,path,progress=lambda _:None,*,on_rows=None):
    path=Path(path).resolve(strict=True)
    if path.suffix.casefold()!=".fm" or not path.is_file():raise ValueError("Keine lokal zugängliche FM27-.fm-Datei.")
    before=sig(path)
    if before[0]<1024:raise ValueError("Spielstand ist zu klein oder noch nicht fertig geschrieben.")
    loc=info_key(root,path)
    token=hashlib.sha256((loc+str(before)).encode()).hexdigest()
    sid="fm27:"+token
    with closing(s.open_db(root)) as db:
        with db:
            if db.execute("select 1 from sources where id=?",(sid,)).fetchone():
                db.executemany("insert or replace into settings values (?,?)",[("active",sid),("fm_path",str(path))])
                return sid
        if str(Path(__file__).with_name("vendor")) not in sys.path:sys.path.insert(0,str(Path(__file__).with_name("vendor")))
        import fmsave
        progress("Schritt 1 von 4: Spielstand öffnen")
        with warnings.catch_warnings(record=True) as notes:
            warnings.simplefilter("always")
            with fmsave.open(path) as fm:
                build=str(fm.info.build)
                if not build.startswith("27."):raise ValueError("Dieser Modultest erwartet einen FM27-PC-Spielstand, keinen älteren Save.")
                progress("Schritt 2 von 4: Spieler, Attribute und Vertragswerte lesen")
                players=fm.players()
                c={ "kind":"fm27","loc":loc,"build":build,"date":str(fm.info.game_date or ""),
                    "known_build":bool(fm.info.known_build),"rows":0,"price":0,"pa":0,"ca":0,"bad_rows":0}
                try:
                    m=[x.club_name for x in fm.managed_clubs() if x.club_name]
                    if len(set(m))==1:c["club"]=m[0]
                except (ValueError,RuntimeError,AttributeError,KeyError,NotImplementedError):pass
                if not players:raise ValueError("Der Leser hat in diesem Build keine Spieler gefunden.")
                progress("Schritt 3 von 4: Scouting-Katalog aktualisieren")
                total=len(players)
                previous=setting(db,"source:"+loc)
                with db:
                    batch=[]
                    for n,x in enumerate(players,1):
                        if on_rows and n%1000==0:on_rows(n-1,total)
                        name=x.name
                        if not name:c["bad_rows"]+=1;continue
                        pos=" / ".join(str(plain(v)) for v in (x.natural_positions or ()))
                        club=x.club_name or "";age=num(x.age,12,100)
                        ca=num(getattr(x.ability,"current",None),1,200);pa=num(getattr(x.ability,"potential",None),1,200)
                        value=num(getattr(x,"transfer_value",None),0,10_000_000_000)
                        c["rows"]+=1;c["price"]+=value is not None;c["ca"]+=ca is not None;c["pa"]+=pa is not None
                        batch.append((sid,n,name,club,pos,age,ca,pa,value,value,str(x.uid or ""),s.fold(" ".join((name,club,pos))),json.dumps(cells(x),ensure_ascii=False)))
                        if len(batch)>=500:
                            db.executemany("insert into players values (?,?,?,?,?,?,?,?,?,?,?,?,?)",batch);batch=[]
                    if batch:db.executemany("insert into players values (?,?,?,?,?,?,?,?,?,?,?,?,?)",batch)
                    if on_rows:on_rows(total,total)
                    progress("Schritt 4 von 4: Datenbank sichern")
                    if c["rows"]==0:raise ValueError("Im Spielstand konnten keine Spielernamen gelesen werden.")
                    if before!=sig(path):raise ValueError("FM hat den Spielstand beim Lesen geändert. Bitte nach dem Speichern neu laden.")
                    c["warning_count"]=len(notes)
                    clock=datetime.now().isoformat(timespec="seconds")
                    if previous:
                        # Transfer notes only within later revisions of the same file and exact UID + name,
                        # and only if a UID resolves uniquely.
                        db.execute("""insert or ignore into watch
                          select ?,n.n,w.note,w.clock from watch w join players p on p.src=w.src and p.n=w.n
                          join players n on n.src=? and n.tag=p.tag and n.name=p.name
                          where w.src=? and p.tag<>'' and
                          (select count(*) from players u where u.src=n.src and u.tag=n.tag)=1""",(sid,sid,previous))
                    db.execute("insert into sources values (?,?,?,?,?)",(sid,path.name,path.stem,clock,json.dumps(c,ensure_ascii=False)))
                    db.executemany("insert or replace into settings values (?,?)",[("active",sid),("fm_path",str(path)),("source:"+loc,sid)])
                    # Keep last three automatic snapshots per physical save; imported CSVs and other careers unaffected.
                    revs=db.execute("select id from sources where json_extract(stats,'$.loc')=? order by rowid desc",(loc,)).fetchall()
                    old=[x[0] for x in revs[3:] if not db.execute("select 1 from watch where src=? limit 1",(x[0],)).fetchone()]
                    for k in old:
                        db.execute("delete from players where src=?",(k,))
                        db.execute("delete from team_snapshots where src=?",(k,))
                        db.execute("delete from advice_snapshots where src=?",(k,))
                        db.execute("delete from sources where id=?",(k,))
    return sid

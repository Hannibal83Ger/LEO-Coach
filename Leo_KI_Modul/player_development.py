"""Local and career-separated observations for the native LEO player dossier."""
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import re
import sqlite3

def key(ver):
    return type(ver) is str and re.fullmatch(r"[a-f0-9]{64}",ver) is not None

def identity(career,club,uid):
    if not key(career) or type(club) is not int or type(uid) is not int or not (0<uid<4294967295 and 0<club<4294967295):
        raise ValueError("Keine eindeutige Spieler- und Karriere-ID.")
    return career,club,uid

def day(val):
    if type(val) is not str or date.fromisoformat(val).isoformat()!=val:raise ValueError("Ungueltiges Beobachtungsdatum.")
    return val

def specimen(packet):
    src,build,when=packet["source_digest"],packet["build"],day(packet["day"])
    if not key(src) or type(build) is not str or not re.fullmatch(r"[A-Za-z0-9.+_-]{1,60}",build):
        raise ValueError("Datierter Katalog nicht eindeutig.")
    a=packet["attrs"]
    if not isinstance(a,dict) or not 1<=len(a)<=100 or any(type(v) is not int or not 1<=v<=20 or
           not re.fullmatch(r"[a-z0-9_]{1,60}",k) for k,v in a.items()):
        raise ValueError("Keine gueltigen 1-20 Attribute.")
    return dict(day=when,build=build,source=src,attrs=a)

SCHEMA="""create table if not exists observation(
career text not null, club integer not null, uid integer not null, day text not null, build text not null,
digest text not null, attrs text not null, primary key(career,club,uid,digest))"""
def save(path,career,club,uid,item,now):
    career,club,uid=identity(career,club,uid)
    item=specimen(dict(item,source_digest=item["source"]))
    if item["day"]>day(now):raise ValueError("Beobachtung liegt in der Zukunft.")
    data=json.dumps(item["attrs"],sort_keys=True,separators=(",",":"))
    with closing(sqlite3.connect(path,timeout=3)) as db,db:
        db.execute(SCHEMA)
        db.execute("begin immediate")
        previous=db.execute("select day,build,attrs from observation where career=? and club=? and uid=? and digest=?",
                            (career,club,uid,item["source"])).fetchone()
        if previous:
            if previous!=(item["day"],item["build"],data):raise ValueError("Widerspruch zum selben Katalogfingerabdruck.")
            return False
        db.execute("insert into observation values(?,?,?,?,?,?,?)",(career,club,uid,item["day"],item["build"],item["source"],data))
        return True

def read(path,career,club,uid,now):
    career,club,uid=identity(career,club,uid);now=day(now)
    p=Path(path)
    if not p.is_file():return []
    with closing(sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as db:
        db.execute("pragma query_only=ON")
        db.execute("pragma trusted_schema=OFF")
        rows=db.execute("""select day,build,digest,attrs from observation
                          where career=? and club=? and uid=? and day<=?
                          order by day desc,digest limit 401""",(career,club,uid,now)).fetchall()
    if len(rows)>400:raise ValueError("Zu viele Beobachtungen zum Vergleichen.")
    return [specimen(dict(day=t,build=b,source_digest=s,attrs=json.loads(a))) for t,b,s,a in rows]

def change(items):
    by={}
    for row in items:
        by.setdefault(row["build"],{}).setdefault(row["day"],[]).append(row["attrs"])
    good=[];conflicts=set();possible=[]
    for build, observed in by.items():
        days=[]
        for d, group in observed.items():
            first=group[0]
            if any(a!=first for a in group[1:]):
                conflicts.add((d,build));continue
            days.append((d,first))
            good.append((d,build))
        days.sort()
        if len(days)>=2:
            start,end=days[0],days[-1]
            possible.append((end[0],start[0],build,start[1],end[1],len(days)))
    if not possible:
        return dict(state="insufficient_days",compared=0,proven_days=len(good),conflicting_days=len(conflicts),changes=[])
    last,first,b,old,new,n=max(possible,key=lambda x:(x[0],x[1],x[2]))
    overlap=old.keys()&new.keys()
    return dict(state="comparable" if overlap else "no_common_attributes",
                first=first,last=last,build=b,compared=len(overlap),proven_days=len(good),sample_days=n,
                conflicting_days=len(conflicts),changes=sorted(
                    (dict(key=k,before=old[k],after=new[k],delta=new[k]-old[k]) for k in overlap if new[k]!=old[k]),
                    key=lambda r:(-abs(r["delta"]),r["key"])))

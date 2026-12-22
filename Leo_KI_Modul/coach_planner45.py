"""Documented contract horizon and explicit coach preferences, no AI predictions."""
from contextlib import closing
import datetime as dt
import sqlite3
from pathlib import Path
import re
from decision_memory import scope

POS=("GK","DL","DC","DR","WBL","WBR","DM","ML","MC","MR","AML","AMC","AMR","STC")
FIELDS=("style","risk","transfer","youth","profiles","aging","wage")
LABELS={"GK":"Torwart","DL":"Linksverteidigung","DC":"Innenverteidigung","DR":"Rechtsverteidigung","WBL":"Schiene links",
        "WBR":"Schiene rechts","DM":"Defensives Mittelfeld","ML":"Mittelfeld links","MC":"Zentrales Mittelfeld",
        "MR":"Mittelfeld rechts","AML":"Linker Flügel","AMC":"Offensives Mittelfeld","AMR":"Rechter Flügel","STC":"Sturm"}
SQL="""CREATE TABLE IF NOT EXISTS profiles (
 seq INTEGER PRIMARY KEY, scope TEXT NOT NULL, recorded_at TEXT NOT NULL,
 style TEXT NOT NULL,risk TEXT NOT NULL,transfer TEXT NOT NULL,youth TEXT NOT NULL,
 profiles TEXT NOT NULL,aging TEXT NOT NULL,wage TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS profiles_scope ON profiles(scope,seq DESC);"""

def blank(scope_name="none"):
    return {"scope":scope_name,**{k:"" for k in FIELDS}}

def read_profile(db,career,requested="auto"):
    scope(career)
    choice={"auto":(career,"global"),"career":(career,),"global":("global",)}[requested]
    db=Path(db).resolve()
    if not db.is_file():return blank()
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=4)) as conn:
        conn.row_factory=sqlite3.Row
        for key in choice:
            row=conn.execute("select "+",".join(FIELDS)+" from profiles where scope=? order by seq desc limit 1",(key,)).fetchone()
            if row:
                return {"scope":"global" if key=="global" else "career",**dict(row)}
    return blank()

def save_profile(db,career,requested,fields):
    scope(career)
    if requested not in ("career","global") or type(fields) is not dict or set(fields)!=set(FIELDS):
        raise ValueError("Trainerprofil unvollständig.")
    for v in fields.values():
        if not isinstance(v,str) or len(v)>240 or any(not c.isprintable() for c in v):
            raise ValueError("Trainerprofil enthält einen ungültigen Text.")
    key=career if requested=="career" else "global"
    with closing(sqlite3.connect(db,timeout=4)) as conn,conn:
        conn.executescript(SQL)
        conn.execute("insert into profiles(scope,recorded_at,"+",".join(FIELDS)+") values(?,?,?,?,?,?,?,?,?)",
                    [key,dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),*[fields[k].strip() for k in FIELDS]])

def iso(value):
    try:return dt.date.fromisoformat(value)
    except (ValueError,TypeError):return None

def on_year(day,n):
    try:return day.replace(year=day.year+n)
    except ValueError:return day.replace(year=day.year+n,day=28)

def amount(v):
    return v if type(v) is int and v>=0 else None

def forecast(club,save_day):
    day=iso(save_day)
    catalog=iso(club.get("date"))
    if day is None or catalog is None or catalog>day: raise ValueError("Kein datierbarer Kaderstand.")
    players=[]
    for p in club.get("players",[]):
        if type(p.get("uid")) is not int or not isinstance(p.get("name"),str):continue
        pos=tuple(x.strip() for x in (p.get("positions") or "").split(",") if x.strip() in POS)
        players.append(dict(uid=p["uid"],name=p["name"],positions=pos,age=amount(p.get("age")),
                            end=iso(p.get("end")),wage=amount(p.get("wage")),minutes=amount(p.get("minutes"))))
    players={p["uid"]:p for p in players}.values()
    if not players:raise ValueError("Kein belegter Kader.")
    result=[]
    prev=day
    for years in (1,2,3):
        until=on_year(day,years)
        concerns=[]
        for pos in POS:
            all_pos=[p for p in players if pos in p["positions"]]
            if not all_pos:continue
            due=[p for p in all_pos if p["end"] is not None and prev<p["end"]<=until]
            after=[p for p in all_pos if p["end"] is not None and p["end"]>until]
            uncertain=[p for p in all_pos if p["end"] is None]
            if not due:continue
            pack=lambda p:dict(name=p["name"],age=p["age"],minutes=p["minutes"],contract_end=p["end"].isoformat() if p["end"] else None)
            concerns.append(dict(position=pos,label=LABELS[pos],expires=[pack(p) for p in sorted(due,key=lambda p:p["end"])],
               retained=len(after),unknown=len(uncertain),younger_options=[pack(p) for p in after if p["age"] is not None and p["age"]<=21],
               confirmed_gap=not after and not uncertain))
        wages=[p["wage"] for p in players if p["end"] is not None and p["end"]>until and p["wage"] is not None]
        result.append(dict(until=until.isoformat(),years=years,positions=concerns,
                           confirmed_contract_weekly_wages=sum(wages) if wages else None,
                           wage_players=len(wages)))
        prev=until
    stats=dict(total=len(players),age_30_plus=sum(p["age"] is not None and p["age"]>=30 for p in players),
               missing_age=sum(p["age"] is None for p in players),
               missing_contract=sum(p["end"] is None for p in players),
               missing_wage=sum(p["wage"] is None for p in players))
    return dict(schema="leo.squad.horizon.v1",day=save_day,catalogue_date=club["date"],horizons=result,coverage=stats,
                limits=["Die Vorschau verlängert oder verkauft niemanden und schätzt keinen Leistungsabfall.",
                        "Kandidaten unter 22 stammen aus dem vorhandenen Kader; keine belegte Jugend-Einsatzreife.",
                        "Positionen und Spieler können sich überschneiden. Das ist keine gleichzeitige Aufstellung.",
                        "Gehaltswerte sind belegte derzeitige Bezüge mit laufendem Vertrag, keine Hochrechnung."])

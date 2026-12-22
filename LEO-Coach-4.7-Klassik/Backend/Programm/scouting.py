"""Local FM CSV catalog. Export values are evidence, not estimates."""
import csv, hashlib, io, json, re, sqlite3, unicodedata
from datetime import datetime
from pathlib import Path

VERSION = "0.6.8"
def fold(s):
    return "".join(x for x in unicodedata.normalize("NFKD", str(s or "").casefold()) if not unicodedata.combining(x))
def key(s): return re.sub(r"[^a-z0-9]","",fold(s))
ALIASES={k:{key(x) for x in vals.split("|")} for k,vals in {
 "name":"Name|Player|Player Name|Full Name|Spieler|Spielername|Vollständiger Name|Name des Spielers|Common Name",
 "club":"Club|Club Name|Team|Verein|Mannschaft|Current Club|Aktueller Verein",
 "position":"Position|Positions|Position(s)|Pos|Best Position|Beste Position|Natural Position|Natürliche Position|Primary position|Primäre Position|Hauptposition",
 "age":"Age|Alter",
 "ca":"CA|Current Ability|Current Ability (CA)|Aktuelle Fähigkeit|Aktuelle Fähigkeit (CA)|Aktuelle Stärke",
 "pa":"PA|Potential Ability|Potential Ability (PA)|Potential|Potenzial|Potenzielle Fähigkeit|Potenzielle Fähigkeit (PA)",
 "value":"Transfer Value|Transferwert|Market Value|Marktwert|Estimated Value|Value|Estimated Transfer Value|Geschätzter Transferwert|Transfer Value (€)|Marktwert (€)|Wert",
 "wage":"Wage|Salary|Gehalt|Wochengehalt|Wages|Weekly Wage",
 "uid":"UID|ID|Unique ID|Player ID|Person ID|Spieler-ID|Eindeutige ID",
}.items()}
def amount(s):
    s=fold(s).strip()
    if not s or re.search(r"[£$¥₽]",s) or re.search(r"\b(gbp|usd|chf|jpy|cad|aud|pln|rub)\b",s):return None
    s=re.sub(r"(eur|€)","",s).strip().replace("\u202f","").replace("\xa0","").replace(" ","")
    m=re.fullmatch(r"([0-9]+(?:[.,'][0-9]+)*)(k|mio\.?|millionen|million|m|bn|b|mrd\.?|tsd\.?)?",s)
    if not m:return None
    x,suffix=m.groups();x=x.replace("'","")
    f=1
    if suffix:f=1000 if suffix.startswith(("k","tsd")) else 1_000_000_000 if suffix.startswith(("b","mrd")) else 1_000_000
    if "." in x and "," in x:
        dec=max(x.rfind("."),x.rfind(",")); x=re.sub("[.,]","",x[:dec])+"."+x[dec+1:]
    elif "." in x or "," in x:
        sep="." if "." in x else ","
        a=x.split(sep)
        if len(a)>2 and any(len(y)!=3 for y in a[1:]):return None
        x="".join(a) if len(a)>2 or (len(a[-1])==3 and f==1) else ".".join(a)
    try:v=round(float(x)*f)
    except (ValueError,OverflowError):return None
    return v if 0<=v<=10_000_000_000 else None
def span(s):
    parts=re.split(r"\s*(?:[-–—]|\bto\b|\bbis\b)\s*",s.strip(),flags=re.I)
    if len(parts) not in (1,2):return None,None
    vals=[amount(v) for v in parts]
    if any(v is None for v in vals):return None,None
    # A shorthand without unit before a suffixed endpoint is ambiguous.
    if len(parts)==2 and re.fullmatch(r"\s*[\d.,]+\s*",parts[0]) and re.search(r"[km]|mio",parts[1],re.I):
        return None,None
    return (min(vals),max(vals))
def num(s,lo,hi):
    s=s.strip()
    if not re.fullmatch(r"[0-9]{1,3}",s):return None
    n=int(s)
    return n if lo<=n<=hi else None
def matching(h,f):
    if f in ("value","wage"):
        h=re.sub(r"\s*[\[(](?:[A-Z]{3}|[^a-zA-Z0-9]+)[\])]\s*$","",h,flags=re.I)
    return key(h) in ALIASES[f]
def decode(raw):
    for e in (["utf-16"] if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else ["utf-8-sig","cp1252"]):
        try:return raw.decode(e)
        except UnicodeError:pass
    raise ValueError("Textkodierung nicht lesbar. Bitte als UTF-8-CSV exportieren.")
def inspect(path):
    if path.stat().st_size>100_000_000:raise ValueError("CSV ist größer als 100 MB. Bitte in kleinere Exporte aufteilen.")
    raw=path.read_bytes()
    text=decode(raw)
    if not text.strip() or "\0" in text:raise ValueError("Die Datei ist leer oder keine lesbare CSV-Datei.")
    best=None
    for delim in (";",",","\t","|"):
        r=csv.reader(io.StringIO(text,newline=""),delimiter=delim,strict=True)
        try:
            for n,row in enumerate(r):
                if n>=8:break
                if len(row)<2 or len(row)>250:continue
                match={f:next((i for i,h in enumerate(row) if matching(h,f)),None) for f,aliases in ALIASES.items()}
                score=5*(match["name"] is not None)+sum(i is not None for i in match.values())
                if (best is None or score>best[0]) and score>=2:best=(score,delim,n,row,match)
        except csv.Error:continue
    return raw,text,best
SCHEMA="""
create table if not exists sources (id text primary key, name text, label text, clock text, stats text);
create table if not exists players (src text,n integer,name text,club text,position text,age integer,ca integer,pa integer,value_low integer,value_high integer,tag text,normalized text,raw text,primary key(src,n));
create index if not exists search_player on players(src,value_high,n);
create table if not exists watch (src text,n integer,note text,clock text,primary key(src,n));
create table if not exists settings (key text primary key,value text);
create table if not exists advice_snapshots (src text,team text,rev int,data text not null,primary key(src,team));
create table if not exists team_snapshots (src text primary key,data text not null);
"""
def open_db(root):
    root.mkdir(exist_ok=True,parents=True)
    s=sqlite3.connect(root/"Scouting.sqlite",timeout=12);s.row_factory=sqlite3.Row
    s.execute("PRAGMA journal_mode=WAL")
    s.executescript(SCHEMA)
    return s
def import_csv(root,path,label):
    raw,text,best=inspect(path)
    if not best or best[4]["name"] is None:
        raise ValueError("Keine Namensspalte erkannt. Die Ansicht braucht z. B. „Name“, „Player“ oder „Spielername“.")
    _,delim,skip,headers,mapping=best
    sha=hashlib.sha256(raw).hexdigest()+":"+hashlib.sha256(label.encode()).hexdigest()[:12]
    db=open_db(root)
    try:
        if db.execute("select 1 from sources where id=?",(sha,)).fetchone():
            with db:db.execute("insert or replace into settings values('active',?)",(sha,))
            return sha
        counts={"rows":0,"bad_rows":0,"price":0,"ca":0,"pa":0,"headers":headers,"fields":{k:headers[i] for k,i in mapping.items() if i is not None}}
        # Never overwrite duplicate column labels: retain their original ordering.
        r=csv.reader(io.StringIO(text,newline=""),delimiter=delim,strict=True)
        for _ in range(skip+1):next(r)
        with db:
            batch=[]
            for n,row in enumerate(r,1):
                if n>300_000:raise ValueError("Dieser Export enthält mehr als 300.000 Zeilen.")
                if not any(row):continue
                if len(row)!=len(headers):
                    counts["bad_rows"]+=1;continue
                def g(f):
                    i=mapping[f]
                    return row[i].strip() if i is not None else ""
                name,club,pos=g("name"),g("club"),g("position")
                if not name or len(name)>240:counts["bad_rows"]+=1;continue
                age,ca,pa=num(g("age"),12,100),num(g("ca"),1,200),num(g("pa"),1,200)
                # A non-euro header must not make bare numbers look like euro.
                vh=counts["fields"].get("value","")
                currency=re.search(r"[\[(]([A-Za-z]{3})[\])]",vh)
                foreign=bool((currency and currency[1].casefold()!="eur") or re.search(r"[£$¥₽]|\b(?:USD|GBP|CHF|NOK|SEK|DKK|PLN)\b",vh,re.I))
                lo,hi=(None,None) if foreign else span(g("value"))
                counts["rows"]+=1
                counts["price"]+=hi is not None;counts["pa"]+=pa is not None;counts["ca"]+=ca is not None
                rawcols=[[h,v[:4096]] for h,v in zip(headers,row) if v.strip()]
                batch.append((sha,n,name,club[:240],pos[:240],age,ca,pa,lo,hi,g("uid")[:120],fold(" ".join((name,club,pos))),json.dumps(rawcols,ensure_ascii=False)))
                if len(batch)>=500:
                    db.executemany("insert into players values (?,?,?,?,?,?,?,?,?,?,?,?,?)",batch);batch=[]
            if batch:db.executemany("insert into players values (?,?,?,?,?,?,?,?,?,?,?,?,?)",batch)
            if not counts["rows"]:raise ValueError("Keine Spielerzeile gelesen. Bitte die CSV-Datei mit sichtbaren Spielern neu exportieren.")
            db.execute("insert into sources values (?,?,?,?,?)",(sha,path.name,label,datetime.now().isoformat(timespec="seconds"),json.dumps(counts,ensure_ascii=False)))
            db.execute("insert or replace into settings values ('active',?)",(sha,))
        return sha
    except csv.Error as e:raise ValueError(f"CSV beschädigt oder ungültig (Zeile {getattr(r,'line_num','?')}).") from e
    finally:db.close()
def sources(db):
    return list(db.execute("select * from sources order by clock desc"))
def current(db):
    row=db.execute("select value from settings where key='active'").fetchone()
    return row[0] if row else None
def search(db,src,q="",pos="",low=None,high=None,maxage=None,sort="pa",watch=False,page=0,require_pa=False,role_filter=("", "", ""),descending=None,root=None):
    cond=["p.src=?"];p=[src]
    if root is not None:
        from gem_age475 import scope,gender_ok
        gender=scope(root,db,src)
        if gender:
            db.create_function("leo_same_gender475",1,lambda uid:int(gender_ok(gender,uid)),deterministic=True)
            cond.append("leo_same_gender475(p.tag)=1")
    for needle in fold(q).split():
        cond.append("instr(p.normalized,?)>0");p.append(needle)
    if pos.strip():cond.append("instr(lower(p.position),?)>0");p.append(fold(pos.strip()))
    if low is not None:cond.append("p.value_low >= ?");p.append(low)
    if high is not None:cond.append("p.value_high <= ?");p.append(high)
    if maxage is not None:cond.append("p.age <= ?");p.append(maxage)
    if require_pa:cond.append("p.pa is not null")
    if watch:cond.append("w.n is not null")
    x=" from players p left join watch w on p.src=w.src and p.n=w.n where "+" and ".join(cond)
    field={"pa":"p.pa","ca":"p.ca","age":"p.age","price":"p.value_high","name":"p.name","club":"p.club","pos":"p.position"}.get(sort,"p.pa")
    desc=(sort in ("pa","ca","fit")) if descending is None else bool(descending)
    direction="desc" if desc else "asc"
    order=f"nullif({field},'') is null, {field}"+(" collate nocase" if sort in ("name","club","pos") else "")+" "+direction
    pick=tuple(role_filter)
    if any(pick):
        import role_panel as roles
        db.create_function("leo_role_score",5,roles.score,deterministic=True)
        allowed=("p.n,p.name,p.club,p.position,p.age,p.ca,p.pa,p.value_low,p.value_high,w.n is not null as starred")
        prefix="with scored as materialized (select "+allowed+",leo_role_score(p.raw,p.position,?,?,?) as rolefit"+x+") "
        order_in=order.replace("p.","")
        ranked=f"rolefit {direction}," if sort=="fit" and any(pick[1:]) else ""
        rows=list(db.execute(prefix+"select *,count(*) over () as full_count from scored where rolefit is not null order by "+ranked+order_in+",n limit 100 offset ?",[*pick,*p,100*page]))
        return (rows[0]["full_count"] if rows else 0),rows
    total=db.execute("select count(*)"+x,p).fetchone()[0]
    return total,list(db.execute("select p.n,p.name,p.club,p.position,p.age,p.ca,p.pa,p.value_low,p.value_high,w.n is not null as starred"+x+f" order by {order},p.n limit 100 offset ?",[*p,100*page]))
def player(db,src,n):
    return db.execute("select p.*,w.note from players p left join watch w on p.src=w.src and p.n=w.n where p.src=? and p.n=?",(src,n)).fetchone()
def remember(db,src,n,text):
    with db:
        db.execute("insert or replace into watch values (?,?,?,?)",(src,n,text[:12000],datetime.now().isoformat(timespec="seconds")))
def forget(db,src,n):
    with db:db.execute("delete from watch where src=? and n=?",(src,n))

def gem_candidates(db,src,q,lo,hi,age,watch,roles_chosen,lens,include_conversion=False,options=None,*,cancel=None,progress=None,play_filter=None,ability_filter=(),critical_level="2. Liga / Championship",root=None,readonly=False):
    from gem_practice473 import FINISH,LINK,YOUTH
    from gem_age475 import scope as age_scope,build as age_build,lookup as age_lookup,attach as age_attach,gender_ok
    gender=age_scope(root,db,src)
    youth=bool(options and options.focus==YOUTH and lens!="press")
    age_cache=age_build(root,db,src,gender,readonly,cancel) if youth or (age is not None and age<=20) else None
    if options is not None and lens!="press":
        if options.focus==FINISH:lens="goal"
        elif options.focus==LINK:lens="assist"
    import gem_model as model
    import gem_stats
    import gem_intelligence as brain
    import transfer_fees as fees
    if not readonly:db.executescript(gem_stats.SCHEMA+fees.SCHEMA)
    state=db.execute("select info from gem_stat_state where src=?",(src,)).fetchone()
    coverage=json.loads(state[0]) if state else {}
    expanded=options is not None and lens!="press"
    measured=(lens in ("goal","assist") and coverage.get("rows",0)>0) or (lens=="press" and coverage.get("press",0)>0)
    filt=["p.src=?"];args=[src]
    from gem_nations474 import load as nation_load,matches as nation_matches,label as nation_label,REGIONS
    nations=None
    if options:
        if options.region not in REGIONS or options.dual not in ("Ja","Nein"):raise ValueError("Ungültiger Länderfilter")
        for field,v in (("p.ca",options.min_ca),("p.pa",options.min_pa)):
            if v is not None:
                if type(v)!=int or not 1<=v<=200:raise ValueError("CA/PA muss zwischen 1 und 200 liegen")
                filt.append(field+">=?");args.append(v)
        if options.region!="Alle":nations=nation_load(root,db,src,cancel,progress,readonly)
    if hi is not None and (not expanded or options.price=="Marktwert"):
        filt.extend(("p.value_high>=0","p.value_high<=?"));args.append(hi)
    source=db.execute("select stats from sources where id=?",(src,)).fetchone()
    today=json.loads(source[0]).get("date") if source else None
    own=brain.own_context(db,src,lens) if expanded else []
    target=None
    from gem_practice473 import FOCUSES as practice_focus, DUO, context as practice_context, evaluate as practice_evaluate
    practice=expanded and options.focus in practice_focus
    ctx=practice_context(db,src,root,critical_level,cancel) if practice else None
    own_club=None
    if practice and root is not None:
        from source_plan341 import accepted
        try:own_club=accepted(root)["team"]["club_uid"]
        except (OSError,ValueError,TypeError,KeyError):pass
    partner=None
    if practice and options.focus in DUO and options.target is not None:
        partner_row=player(db,src,options.target)
        if partner_row and "stc" in brain.roles.natural(partner_row["position"]):
            partner={"uid":str(partner_row["tag"]),"name":partner_row["name"],"attrs":brain.adjusted_attributes(partner_row["raw"])}
    if expanded and options.target is not None and lens=="assist" and options.focus not in DUO:
        target_row=player(db,src,options.target)
        if target_row:target=brain.adjusted_attributes(target_row["raw"])
    for needle in fold(q).split():
        filt.append("instr(p.normalized,?)>0");args.append(needle)
    if lo is not None:filt.append("p.value_low>=?");args.append(lo)
    if age is not None:filt.append("p.age<=?");args.append(age)
    if watch:filt.append("w.n is not null")
    if practice and options.focus in DUO:
        filt.append("p.position like ?");args.append("%STC%")
    if play_filter:
        import gem_play42 as play
        selected,side,zone=play_filter
        from scout_performance46 import pool
        profile_evidence,cohorts=pool(db,src,cancel)
    candidates=db.execute("""select p.*, w.n is not null as starred, sd.doc as season, fs.doc as fee_rows
        from players p left join watch w on p.src=w.src and p.n=w.n
        left join gem_season sd on sd.src=p.src and sd.uid=p.tag
        left join fee_signals fs on fs.src=p.src and fs.uid=p.tag where """+" and ".join(filt),args)
    result=[]
    import zlib
    from ability_compass46 import match
    for i,p in enumerate(candidates,1):
        if i%128==1 and cancel is not None and cancel.is_set():return []
        if progress and i%2000==0:progress(i)
        if not gender_ok(gender,p["tag"]):continue
        nationality=nations.get(str(p["tag"])) if nations is not None else None
        if nations is not None and not nation_matches(nationality,options.region,options.dual=="Ja"):continue
        if practice and own_club is not None:
            if nationality and nationality["club_uid"]==own_club:continue
            if str(dict(json.loads(p["raw"])).get("Vertrag · Club uid"))==str(own_club):continue
        evidence=json.loads(p["season"]) if p["season"] else None
        performance=play.evaluate(p["position"],profile_evidence.get(p["tag"]),selected,side,zone,cohorts) if play_filter else None
        if play_filter and performance is None:continue
        matched=match(p['raw'],p['position'],ability_filter,critical_level) if ability_filter else {}
        if matched is None:continue
        if expanded:
            a=brain.score(p,roles_chosen,hi,lens,evidence,include_conversion,options,
                          json.loads(p["fee_rows"]) if p["fee_rows"] else (),today,target,own)
        else:
            a=model.score_player(p,roles_chosen,hi,lens,evidence,include_conversion)
        if a and practice:
            a=practice_evaluate(p,a,options,evidence,ctx,brain.adjusted_attributes(p["raw"]),partner,critical_level)
        if a and (expanded or not measured or a["conversion"] or (a["signal"] and a["signal"][1]>0)):
            r={k:p[k] for k in ("n","name","club","position","age","ca","pa","value_low","value_high","starred")}
            r.update(a);r["rolefit"]=a["quality"];r["uid"]=str(p["tag"]);r["src"]=src
            if nationality:
                r["nationality474"]={**nationality,"label":nation_label(nationality)}
                if "advanced" in r:r["advanced"]["nationality474"]=r["nationality474"]
            if performance is not None:
                from scout_critical471 import apply
                r["performance42"],r["critical471"]=apply(p["raw"],roles_chosen,play_filter[0],performance,critical_level)
                if practice:
                    from gem_practice473 import enrich_selected
                    enrich_selected(r,r["performance42"])
            elif any(roles_chosen[1:]):
                from scout_critical471 import assess
                gate=assess(p["raw"],roles_chosen,(),critical_level)
                if gate["status"]!="ok":continue
                r["critical471"]=gate
            if type(p["age"])==int and p["age"]<=20 and (youth or age_cache):
                age_attach(r,age_lookup(age_cache,gender,p["tag"],a.get("pos")),youth)
            if matched:r["ability46"]=matched;r["ability_rank"]=min(v["value"] for v in matched.values())
            if cancel is not None and "advanced" in r:
                r["detail_z"]=zlib.compress(json.dumps(r.pop("advanced"),ensure_ascii=False,separators=(",",":")).encode(),level=1)
            result.append(r)
    return result

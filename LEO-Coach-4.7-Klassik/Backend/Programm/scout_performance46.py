"""Normal transfer search with the same evidence profiles as GEM, no budget requirement."""
import json
import role_panel as roles
import gem_play42 as play
from scouting import fold

def pool(db,src,cancel=None):
    rows={}
    for uid,doc in db.execute("select uid,doc from gem_season where src=?",(src,)):
        rows[uid]=json.loads(doc)
    positions={}
    for n,(tag,pos) in enumerate(db.execute("select tag,position from players where src=?",(src,))):
        if n%128==0 and cancel and cancel.is_set():return {},{}
        if tag in rows:
            positions[tag]=pos if tag not in positions else None
    unique={uid:doc for uid,doc in rows.items() if positions.get(uid)}
    bins=play.bench((roles.natural(positions[uid]),doc) for uid,doc in unique.items())
    return unique,bins

def candidates(db,src,q,lo,hi,age,watch,pick,filter_,cancel=None,ability_filter=(),critical_level="2. Liga / Championship",options=None,root=None):
    import gem_stats
    from gem_age475 import scope as age_scope,build as age_build,lookup as age_lookup,gender_ok
    from gem_practice473 import YOUTH
    gender=age_scope(root,db,src)
    age_cache=age_build(root,db,src,gender,False,cancel) if (age is not None and age<=20) or (options and options.focus==YOUTH) else None
    db.executescript(gem_stats.SCHEMA)
    from ability_compass46 import match
    evidence,bins=pool(db,src,cancel) if filter_ else ({},{})
    if cancel and cancel.is_set():return []
    cond=["p.src=?"];arg=[src]
    from gem_nations474 import load as nation_load,matches as nation_matches,label as nation_label
    nations=None
    if options:
        for field,v in (("p.ca",options.min_ca),("p.pa",options.min_pa)):
            if v is not None:
                if type(v)!=int or not 1<=v<=200:raise ValueError("CA/PA muss zwischen 1 und 200 liegen")
                cond.append(field+">=?");arg.append(v)
        if options.region!="Alle":nations=nation_load(root,db,src,cancel)
    for needle in fold(q).split():cond.append("instr(p.normalized,?)>0");arg.append(needle)
    for field,value,op in (("p.value_low",lo,">="),("p.value_high",hi,"<="),("p.age",age,"<=")):
        if value is not None:cond.append(f"{field}{op}?");arg.append(value)
    if watch:cond.append("w.n is not null")
    raw=(",p.raw" if any(pick[1:]) or ability_filter or filter_ else "")
    sql="select p.n,p.name,p.club,p.position,p.age,p.ca,p.pa,p.value_low,p.value_high,p.tag,w.n is not null as starred"+raw+" from players p left join watch w on p.src=w.src and p.n=w.n where "+" and ".join(cond)
    out=[]
    for i,row in enumerate(db.execute(sql,arg)):
        if i%128==0 and cancel and cancel.is_set():return []
        if not gender_ok(gender,row["tag"]):continue
        nationality=nations.get(str(row["tag"])) if nations is not None else None
        if nations is not None and not nation_matches(nationality,options.region,options.dual=="Ja"):continue
        if pick[0] and pick[0] not in roles.natural(row["position"]):continue
        fit=roles.score(row["raw"],row["position"],*pick) if any(pick[1:]) else None
        if any(pick[1:]) and fit is None and (not filter_ or not all(roles.eligible(roles.natural(row["position"]),ph,k,pick[0]) for ph,k in zip(("ip","oop"),pick[1:]) if k)):continue
        perf=play.evaluate(row["position"],evidence.get(row["tag"]),*filter_,bins) if filter_ else None
        if filter_ and perf is None:continue
        matched=match(row["raw"],row["position"],ability_filter,critical_level) if ability_filter else {}
        if matched is None:continue
        r={k:row[k] for k in ("n","name","club","position","age","ca","pa","value_low","value_high","starred")}
        r["rolefit"]=fit
        if type(row["age"])==int and row["age"]<=20 and age_cache:r["age475"]=age_lookup(age_cache,gender,row["tag"],pick[0] or None)
        if nationality:r["nationality474"]={**nationality,"label":nation_label(nationality)}
        if perf is not None:
            from scout_critical471 import apply
            r["performance42"],r["critical471"]=apply(row["raw"],pick,filter_[0],perf,critical_level)
        elif any(pick[1:]):
            from scout_critical471 import assess
            gate=assess(row["raw"],pick,(),critical_level)
            if gate["status"]!="ok":continue
            r["critical471"]=gate
        if matched:
            r["ability46"]=matched;r["ability_rank"]=min(v["value"] for v in matched.values())
        out.append(r)
    return out

"""Deterministic, missing-aware scouting. No model calls, no writes to the save."""
from dataclasses import dataclass
from datetime import date
import math
import gem_profiles as conf
import role_panel as roles
from profil_de import GROUPS as LABELS

DE={roles.key(k):name for entries in LABELS.values() for k,name in entries}
DE["weakerfoot"]="Schwächerer Fuß"
DEF={"dc","dm","sw"}
WIDE={"dl","dr","wbl","wbr"}
LEFT={"dl","wbl","ml","aml"}
RIGHT={"dr","wbr","mr","amr"}
MODELS={"assist":conf.ASSIST,"goal":conf.GOAL,"iv":conf.IV,"av":conf.AV}
SYSTEMS=tuple(conf.SYSTEMS)
PRICE_MODES=("Marktwert","Ablöse im Budget","Belegter Preis im Budget")
from gem_practice473 import FOCUSES as PRACTICE_FOCUSES, PRACTICE
FOCUSES=(*PRACTICE_FOCUSES,"Ausgewogen","Soforthilfe","Umschulung","Preis-Leistung","Project 100",
         "Hohe Linie","IV / DM","Inverser AV","Breite AV","Kadermehrwert","Auslaufende Verträge",
         "Tiefenläufer","Eiskalter Vollstrecker","Physischer Mittelstürmer","Strafraumkiller",
         "Versteckter Torjäger","IV-Partner","Linksfuß im Aufbau","Restverteidigung","ZM als AV")
QUICK={
 "goal":{"Tiefenläufer":("Tiefenläufer","Konterstürmer"),"Eiskalter Vollstrecker":("Eiskalter Vollstrecker",),
         "Physischer Mittelstürmer":("Physischer Mittelstürmer","Kopfballmonster"),
         "Strafraumkiller":("Strafraumkiller","Abstauber"),
         "Versteckter Torjäger":("Versteckter Torjäger","Nachstoßender offensiver Mittelfeldspieler")},
 "iv":{"Hohe Linie":("IV für hohe Defensivlinie",),"IV / DM":("Hybrid IV / DM","Hybrid DM / IV"),
       "Linksfuß im Aufbau":("Linksfüßiger Innenverteidiger","Spielaufbauender Innenverteidiger"),
       "Restverteidigung":("Restverteidigungsspezialist","Schneller Absicherer")},
 "av":{"Hohe Linie":("Kontersicherung","Pressingspezialist"),"Inverser AV":("Inverser Außenverteidiger","Inverser Flügelverteidiger"),
       "Breite AV":("Offensiver Außenverteidiger","Flügelverteidiger"),"ZM als AV":("Hybrid AV / ZM","Inverser Außenverteidiger")},
}
TRAIT_LABELS={"TRIES_KILLER_BALLS_OFTEN":"Versucht häufig tödliche Pässe","SHOOTS_FROM_DISTANCE":"Schießt aus der Distanz",
 "LIKES_TO_TRY_TO_BEAT_OFFSIDE_TRAP":"Versucht die Abseitsfalle zu überwinden","COMES_DEEP_TO_GET_BALL":"Lässt sich tief fallen",
 "DICTATES_TEMPO":"Bestimmt das Spieltempo","AVOIDS_USING_WEAKER_FOOT":"Vermeidet den schwächeren Fuß",
 "TRIES_LONG_RANGE_PASSES":"Versucht lange Pässe","CROSSES_EARLY":"Schlägt frühe Flanken",
 "GETS_FORWARD_WHENEVER_POSSIBLE":"Rückt wann immer möglich auf","MOVES_INTO_CHANNELS":"Weicht in Kanäle aus",
 "DIVES_INTO_TACKLES":"Geht hart in Tacklings","RUNS_WITH_BALL_DOWN_LEFT":"Dribbelt über links",
 "RUNS_WITH_BALL_DOWN_RIGHT":"Dribbelt über rechts","RUNS_WITH_BALL_THROUGH_CENTRE":"Dribbelt durch die Mitte",
 "RUNS_WITH_BALL_OFTEN":"Dribbelt häufig","KNOCKS_BALL_PAST_OPPONENT":"Legt sich den Ball am Gegner vorbei"}
TRAIT_FIT={
 "assist":{"TRIES_KILLER_BALLS_OFTEN":.4,"DICTATES_TEMPO":.25,"SHOOTS_FROM_DISTANCE":-.3,"CROSSES_EARLY":.1},
 "goal":{"LIKES_TO_TRY_TO_BEAT_OFFSIDE_TRAP":.4,"MOVES_INTO_CHANNELS":.2,"COMES_DEEP_TO_GET_BALL":-.18},
 "iv":{"TRIES_LONG_RANGE_PASSES":.15,"DIVES_INTO_TACKLES":-.22},
 "av":{"CROSSES_EARLY":.24,"GETS_FORWARD_WHENEVER_POSSIBLE":.18,"AVOIDS_USING_WEAKER_FOOT":-.15},
}

@dataclass(frozen=True)
class Options:
    system: str="Neutral"
    focus: str=PRACTICE
    price: str="Marktwert"
    fee: int|None=None
    wage: int|None=None
    total: int|None=None
    months: int|None=None
    side: str=""
    target: int|None=None
    level: int=0
    min_ca: int|None=None
    min_pa: int|None=None
    region: str="Alle"
    dual: str="Ja"

def val(fields,weights,coverage=.64,geo=.18):
    known=[(fields[k],w) for k,w in weights.items() if fields.get(k) is not None]
    used=sum(w for _,w in known)
    if not used or used < sum(weights.values())*coverage:return None
    average=sum(x*w for x,w in known)/used
    if not geo:return average
    robust=math.exp(sum(w*math.log(max(.1,x)) for x,w in known)/used)
    return (1-geo)*average+geo*robust

def missing_mix(values,weights,coverage=.0):
    return val(values,weights,coverage,geo=0)

def adjusted_attributes(raw):
    a=roles.attributes(raw)
    for k,n in DE.items():
        alias=roles.key(n)
        if k not in a and alias in a:a[k]=a[alias]
    if "injuryproneness" in a:a["healthy"]=21-a["injuryproneness"]
    if "rightfoot" in a and "leftfoot" in a:a["weakerfoot"]=min(a["rightfoot"],a["leftfoot"])
    return a

def dimensions(a):
    flexible={"Verwertung","Eigene Chancenerzeugung","Chancenerschließung","Zuverlässigkeit","Entwicklung","Belastbarkeit"}
    return {k:x for k,w in conf.GROUPS.items()
            if (x:=val(a,w,.56 if k in flexible else .64)) is not None}

def weak(a,core,level):
    return sum(max(0,t+level-a[k])**1.18*.20 for k,t in core.items() if k in a)

from functools import lru_cache

@lru_cache(maxsize=100)
def archetype_core(lens,name):
    """Core attributes of automatic GEM archetypes, not a match-engine formula."""
    definition=MODELS[lens][name]
    merged={}
    if lens=="assist":
        merged.update(definition)
    else:
        for group,weight in definition.items():
            direct=conf.GROUPS[group]
            total=sum(direct.values())
            for key,amount in direct.items():merged[key]=merged.get(key,0)+weight*amount/total
    # Keep direct task attributes dominant; broad lifestyle/hidden data cannot
    # form the footballing core of a named role.
    ignore={"consistency","importantmatches","professionalism","ambition","temperament","injuryproneness","healthy","adaptability","versatility","sportmanship","sportsmanship","dirtiness","loyalty"}
    merged={k:v for k,v in merged.items() if k not in ignore and v>0}
    explicit=({"goal":conf.GOAL_CORE,"assist":conf.ASSIST_CORE}.get(lens,{}) or {}).get(name,{})
    prioritized=sorted(merged,key=lambda k:(k in explicit,merged[k]),reverse=True)
    core=dict.fromkeys([*explicit,*prioritized[:5]])
    maximum=max((merged.get(k,0) for k in core),default=1) or 1
    return {k:max(3 if k in explicit else 1,min(5,5*merged.get(k,0)/maximum)) for k in core}

def profiles(lens,a,d,p,familiar,perf,level):
    table=MODELS.get(lens,{})
    critical={"goal":conf.GOAL_CORE,"assist":conf.ASSIST_CORE}.get(lens,{})
    found={}
    for name,w in table.items():
        if lens=="goal":
            if name=="Nachstoßender offensiver Mittelfeldspieler" and p!="amc":continue
            if name=="Inverser Flügeltorjäger" and p not in LEFT|RIGHT:continue
            if name=="Versteckter Torjäger" and p=="stc" and (familiar or 0)>=16:continue
        score=val(a if lens=="assist" else d,w,.62)
        if score is None:continue
        c=critical.get(name,{})
        if len(c)==1 and next(iter(c)) not in a:continue
        score-=weak(a,c,level)
        if lens=="assist":
            if name=="Kreativer Vorlagengeber" and "Kreative Lösungen" in d:
                score=.89*score+.11*d["Kreative Lösungen"]
            if name not in ("Flankenspezialist","Vorbereitender Stürmer") and p=="stc":score-=.45
            if name.startswith("Vorbereitender"):
                if p in {"stc","amc"}:
                    overlap=val(a,{"teamwork":3,"offtheball":2,"firsttouch":2,"finishing":1},.70)
                    if overlap is not None:score=.82*score+.18*overlap+.25
                else:score-=.8
            if name.startswith("Tiefer"):
                if p in {"dc","dm","mc"}:score+=.25
                elif p in {"stc","aml","amr"}:score-=.95
            if name.startswith("Flanken") and p not in LEFT|RIGHT:score-=.65
        if lens=="goal":
            if name=="Physischer Mittelstürmer" and (strength:=a.get("strength")) is not None:score=.83*score+.17*strength
            if name=="Technischer Stürmer" and p!="stc":name="Technischer Sekundärtorjäger"
            if name=="Tiefenläufer" and p=="amc":score+=.25
        if lens in {"assist","av","goal"} and p in LEFT|RIGHT:
            near="leftfoot" if p in LEFT else "rightfoot"
            inverse=name.startswith(("Invers","Halbraum"))
            foot=("rightfoot" if near=="leftfoot" else "leftfoot") if inverse else near
            if name.startswith(("Invers","Flanken","Offensiver Außen","Hinterlaufender")) and foot in a:
                score=.91*score+.09*a[foot]
        if lens=="av" and (familiar or 0)>=16 and name=="Versteckter Außenverteidiger":continue
        if lens=="iv" and name.endswith(("IV / DM","DM / IV")) and p=="dm":score+=.25
        original_name="Technischer Stürmer" if name=="Technischer Sekundärtorjäger" else name
        core=archetype_core(lens,original_name)
        primary=val(a,core,1.0,geo=.18)
        if primary is None:continue
        # 65% direct core, 35% adjusted broader role context.
        score=.65*primary+.35*score
        found[name]=max(.1,min(20,score))
    if lens=="assist":
        families=[("Klassischer Spielmacher","Tiefer Spielgestalter"),
                  ("Flankenspezialist","Inverser Vorlagengeber"),
                  ("Zentraler Chancenproduzent","Kreativer Vorlagengeber","Halbraumspielmacher"),
                  ("Vorbereitender Stürmer","Umschaltspielmacher")]
        multiple=sorted((max((found.get(x,0) for x in group),default=0) for group in families),reverse=True)[:3]
        if multiple[-1]>=11.5+level and d.get("Physis",0)>=10+level and d.get("Kreative Lösungen",0)>=11+level:
            found["Universeller Vorlagengeber"]=sum(multiple)/3-.35
        if perf and perf.get("minutes",0)>=750 and perf.get("expected_assists") is not None:
            e=match_metrics(perf,lens)
            if (x:=e.get("xA pro 90")) is not None and x>=.17:
                found["Statistisch nachgewiesener Chancenproduzent"]=min(20,10+15*x)*.77+3
    return sorted(found.items(),key=lambda x:(-x[1],x[0]))

METRICS={
 "assist":(("expected_assists","xA"),("assists","Vorlagen"),("key_passes","Schlüsselpässe"),
           ("open_play_key_passes","Schlüsselpässe aus dem Spiel"),("clear_cut_chances_created","Großchancen kreiert"),
           ("progressive_passes","Progressive Pässe"),("open_play_crosses_completed","Angekommene Flanken aus dem Spiel"),
           ("crosses_completed","Angekommene Flanken"),("possession_lost","Ballverluste")),
 "goal":(("non_penalty_expected_goals","xG ohne Elfmeter"),("shots","Schüsse"),
         ("shots_on_target","Schüsse aufs Tor"),("goals_outside_box","Tore außerhalb des Strafraums"),("offsides","Abseits")),
 "iv":(("interceptions","Abgefangene Bälle"),("tackles_completed","Gewonnene Tacklings"),
       ("headers_won","Gewonnene Kopfbälle"),("clearances","Klärungen"),("mistakes_leading_to_goal","Fehler mit Gegentor")),
 "av":(("interceptions","Abgefangene Bälle"),("possession_won","Ballgewinne"),("tackles_completed","Gewonnene Tacklings"),
       ("progressive_passes","Progressive Pässe"),("crosses_completed","Angekommene Flanken")),
}

def match_metrics(perf,lens):
    if not perf or not perf.get("minutes"):return {}
    m=perf["minutes"]
    out={label+" pro 90":round(perf[key]*90/m,3) for key,label in METRICS.get(lens,()) if perf.get(key) is not None}
    if lens=="goal":
        g,p=perf.get("goals"),perf.get("penalties")
        if g is not None and p is not None and p<=g:
            out["Tore ohne Elfmeter pro 90"]=round(90*(g-p)/m,3)
            if (x:=perf.get("non_penalty_expected_goals")) is not None:
                out["Tore minus xG (ohne Elfmeter)"]=round(g-p-x,2)
    if lens=="assist" and perf.get("expected_assists") is not None and perf.get("assists") is not None:
        out["Vorlagen minus xA"]=round(perf["assists"]-perf["expected_assists"],2)
    return out

def performance(e,perf,lens):
    m=(perf or {}).get("minutes",0)
    if m<450:return None
    damp=max(0,min(1,m/(m+900)))
    if lens=="assist":
        parts=(("xA pro 90",25,.62),("Schlüsselpässe pro 90",3,.23),("Vorlagen pro 90",15,.15))
    elif lens=="goal":
        parts=(("Tore ohne Elfmeter pro 90",13,.38),("xG ohne Elfmeter pro 90",16,.55),("Schüsse aufs Tor pro 90",1.9,.07))
    else:return None  # Defensive event counts are style-sensitive, not direct quality evidence.
    score=0;weight=0
    for key,scale,w in parts:
        if key in e:
            score+=min(20,max(1,8+e[key]*scale))*w;weight+=w
    return 12+(score/weight-12)*damp if weight else None

def financial(row,evidence,today,budget,opt,raw):
    import transfer_fees as fees
    best=fees.best(evidence)
    proven=best["amount"] if best else None
    est=fees.estimate(row,today,raw_cells=raw) if today else None
    estimate=bool(est)
    low,high=([est["low"],est["high"]] if est else [None,None])
    cap=opt.fee if opt.fee is not None else budget
    if cap is None:
        if opt.price!="Marktwert" or opt.focus=="Preis-Leistung":return None
        status="Kein Budgetlimit – Preis ohne Einfluss auf GEM"
    elif proven is not None and proven<=cap:
        status="Belegter Preis im Budget"
    elif best and best["kind"]=="negotiating":
        status="Gebot oberhalb des Budgets"
    elif estimate and high<=cap:
        status="Schätzung innerhalb"
    elif estimate and low<=cap:
        status="Schätzung überlappt Budget"
    elif estimate:
        status="Schätzung oberhalb"
    else:
        status="Preis unbekannt" if not best else "Klausel oberhalb · Verhandlung offen"
    if opt.price=="Belegter Preis im Budget" and not (proven is not None and proven<=cap):return None
    if opt.price=="Ablöse im Budget" and status not in {"Belegter Preis im Budget","Schätzung innerhalb","Schätzung überlappt Budget"}:return None
    if opt.fee is not None and opt.price=="Marktwert" and status not in {"Belegter Preis im Budget","Schätzung innerhalb","Schätzung überlappt Budget"}:return None
    money=fees.money
    wage=money(raw.get("vertragwage",raw.get("wochengehalt",raw.get("weeklywage"))))
    if opt.wage is not None and (wage is None or wage>opt.wage):return None
    months=None
    if today and isinstance(end:=raw.get("vertragend"),str):
        try:months=max(0,(date.fromisoformat(end)-date.fromisoformat(today)).days)/30.4375
        except ValueError:pass
    if opt.months is not None and (months is None or months>opt.months):return None
    # Compare one common horizon, not the seller's old contract duration. No invented wages/bonuses.
    price=proven if proven is not None and (cap is None or proven<=cap or not estimate or best["kind"]=="negotiating") else high
    total=(price+52*wage) if price is not None and wage is not None else None
    if opt.total is not None and (total is None or total>opt.total):return None
    proxy=price if price is not None else row["value_high"]
    price_score=None if proxy is None or cap is None else 20*max(0,1-math.sqrt(proxy/max(1,cap))*.73)
    return {"status":status,"type":best["label"] if best else None,"known":proven,
            "estimate":[low,high] if estimate else None,"market":row["value_high"],"wage":wage,
            "cost_12m":total,"months":round(months,1) if months is not None else None,
            "price_score":price_score,"proxy":"Preis" if price is not None else "Marktwert-Proxy",
            "conditional":[a["label"] for a in evidence if a["kind"]=="conditional"][:3]}

def compatibility(d,a):
    target=dimensions(a)
    out={}
    for name,delivery,need in (
       ("Steckpässe","Spielintelligenz","Chancenerschließung"),
       ("Hohe Flanken","Flanken","Kopfballgefahr"),
       ("Flache Rücklagen","Flanken","Verwertung"),
       ("Kurze Kombinationen","Kombinationsspiel","Pressingresistenz")):
        if delivery in d and need in target:
            out[name]=math.sqrt(d[delivery]*target[need])
    return sorted(out.items(),key=lambda x:-x[1])

def pairs(d,context,lens):
    if not context or lens not in {"iv","av"}:return []
    defs=("Absicherung","Mobilität","Lufthoheit","Aufbau") if lens=="iv" else ("Absicherung","Breite","Aufbau")
    # Explicit complementary profile hypothesis, not a measured on-pitch partnership.
    answer=[]
    for name,other in context:
        if len(common:=[k for k in defs if k in d and k in other])<2:continue
        total=sum(.65*max(d[k],other[k])+.35*min(d[k],other[k]) for k in common)/len(common)
        strengths=sorted(common,key=lambda k:other[k]-d[k],reverse=True)[:1]
        answer.append((name,round(total*5,1),strengths[0]))
    return sorted(answer,key=lambda x:-x[1])[:2]

def as100(v):
    return round(max(0,min(100,v*5)),1) if v is not None else None

def scouting_positions(have,choice,lens,allow,side):
    explicit,ip,oop=choice
    options={
        "goal":{"stc","aml","amr","amc","ml","mr"},
        "assist":set(roles.POSITIONS)-{"gk","sw"},
        "iv":{"dc","dm"},"av":set(WIDE),"role":set(roles.POSITIONS)
    }[lens]
    if explicit:options &= {explicit}
    if side and lens=="av":options &= LEFT if side=="links" else RIGHT
    for phase,k in (("ip",ip),("oop",oop)):
        if k:options.intersection_update(roles.catalog().get((phase,k),{}).get("positions",[]))
    natural=have & options
    if not allow:return sorted(natural),[]
    if have=={"gk"}:return sorted(natural),[]
    if lens=="role" and not any(choice):return sorted(natural),[]
    if lens=="assist" and not explicit and not (ip or oop):
        options &= {"dc","dm","mc","amc","aml","amr","stc"}
    if lens=="goal" and not explicit and "stc" in natural:return sorted(natural),[]
    return sorted(natural),sorted(options-have-{"gk","sw"})

def role_choices(a,p,choice,system,d):
    from gem_model import standard,weighted
    selections=[]
    for phase,k in zip(("ip","oop"),choice[1:]):
        rows=((k,roles.catalog().get((phase,k))),) if k else standard(p,phase)
        ranked=sorted(((fit,roles.label(r)) for key,r in rows if r and p in r["positions"]
                       and (fit:=weighted(a,phase,key))),reverse=True)[:3]
        selections.append([(phase,name,fit) for fit,name in ranked] or [None])
    result=[]
    for i in selections[0]:
        for o in selections[1]:
            if (choice[1] and i is None) or (choice[2] and o is None) or (i is None and o is None):continue
            if i and o:
                x,y=i[2][0],o[2][0]
                # Balance across phases and emphasize the weaker one; high-press systems
                # spend more of the fitness margin on the without-ball task.
                ip_weight=.43 if system=="Hohe Linie / Gegenpressing" else .55
                score=.83*x**ip_weight*y**(1-ip_weight)+.17*min(x,y)
                if d.get("Belastbarkeit") is not None and abs(x-y)>2:
                    score-=max(0,12-d["Belastbarkeit"])*.08
            else:
                score=(i or o)[2][0]
            result.append((score,[x for x in (i,o) if x]))
    return sorted(result,key=lambda x:-x[0])[:3]

def _fit_at(a,d,p,choice,lens,options,fam,converted,perf):
    combos=role_choices(a,p,choice,options.system,d)
    if not combos:return None
    role,chosen=combos[0]
    found=profiles(lens,a,d,p,fam or (16 if not converted else 0),perf if not converted else None,options.level)
    if lens in MODELS and not found:return None
    # Core athletic floors are system- and task-specific. Lower-level squads
    # can knowingly accept a limited athlete and still see the exact warning.
    floors=dict(conf.LIMITS.get(lens,{}))
    if lens=="role" and p in DEF:floors.update({"positioning":11,"anticipation":11})
    if lens=="assist" and found:
        if found[0][0].startswith(("Flanken","Standards")):floors={"crossing":11,"technique":10,"decisions":10}
        if found[0][0]=="Tiefer Spielgestalter":
            floors.update({"pace":8,"stamina":9,"acceleration":8})
    if options.system=="Hohe Linie / Gegenpressing":
        floors.update({"acceleration":12,"stamina":11})
        if p in DEF:floors["pace"]=12
    risk_pen=weak(a,floors,options.level)
    warnings=[(DE.get(k,k),a[k],v+options.level) for k,v in floors.items()
              if k in a and a[k]<v+options.level]
    if converted and (fam is None or fam<12):
        warnings.append(("Positionsvertrautheit",fam,12))
    syst=val(d,conf.SYSTEMS.get(options.system,{}) or {"absent":1},.68)
    best=found[0][1] if found else role
    if options.focus=="Project 100" and lens=="goal":
        special=dict(found).get("Project 100")
        if special is None:return None
        best=.35*best+.65*special
    if preferred:=QUICK.get(lens,{}).get(options.focus):
        if (x:=max((x for n,x in found if n in preferred),default=None)) is not None:best=.20*best+.80*x
        else:return None
    quality=(.76*best+.24*role) if found else role
    if lens=="goal" and "Verwertung" in d:
        quality=.69*quality+.31*d["Verwertung"]
        quality-=.24*max(0,12.5+options.level-d["Verwertung"])
    if lens=="assist":
        combine=max((d[k] for k in ("Kombinationsspiel","Technische Umsetzung","Flanken") if k in d),default=None)
        quality=missing_mix({"Profil":quality,"Kombination":combine,"Physis":d.get("Physis"),"Zuverlässigkeit":d.get("Zuverlässigkeit")},
                            {"Profil":70,"Kombination":15,"Physis":8,"Zuverlässigkeit":7})
    quality=max(0,quality-.30*risk_pen)
    foot=None
    if p in LEFT|RIGHT:
        wing="leftfoot" if p in LEFT else "rightfoot"
        inverse=bool(found and found[0][0].startswith("Invers"))
        foot=a.get(("rightfoot" if wing=="leftfoot" else "leftfoot") if inverse else wing)
    elif p not in {"gk"}:foot=a.get("weakerfoot")
    tactical=missing_mix({"Rolle":role,"Aufgabe":best,"System":syst,"Vertrautheit":fam,"Fuß":foot},
                         {"Rolle":35,"Aufgabe":20,"System":20,"Vertrautheit":15,"Fuß":10})
    return {"quality":quality,"tactical":tactical,"preferred":found[:3],"roles":combos,
            "warnings":warnings,"penalty":risk_pen,"system":syst}

def score(row,choice,budget,lens,perf,allow,options,fee_rows=(),today=None,target=None,squad=()):
    import json
    from leo_roles import position_ratings,NEAR
    from gem_model import stat_signal
    have=roles.natural(row["position"])
    if not have:return None
    if options.focus=="ZM als AV" and lens=="av" and not have & {"mc","dm"}:return None
    if options.focus=="Versteckter Torjäger" and lens=="goal" and have=={"stc"}:return None
    raw_text=row["raw"]
    a=adjusted_attributes(raw_text)
    natural,extra=scouting_positions(have,choice,lens,allow,options.side)
    if not natural and not extra:return None
    # Fast reject obvious non-candidates before calculating dozens of role combinations.
    if not natural and lens in MODELS:
        quick={"assist":{"passing","vision","crossing"},"goal":{"finishing","offtheball","anticipation"},
               "iv":{"tackling","positioning","anticipation"},"av":{"positioning","acceleration","stamina"}}[lens]
        if sum(a.get(k,0)>=9+options.level for k in quick)<2:return None
    d=dimensions(a)
    if lens=="iv" and not {"Defensive Intelligenz","Zweikampf"}.issubset(d):return None
    if lens=="av" and not {"Absicherung","Mobilität"}.issubset(d):return None
    if lens=="goal" and not {"Chancenerschließung","Verwertung"}.issubset(d):return None
    if lens=="assist" and not ("Technische Umsetzung" in d or "Flanken" in d):return None

    raw={roles.key(k):v for k,v in json.loads(raw_text)}
    ff=financial(row,fee_rows,today,budget,options,raw)
    if ff is None:return None
    if options.focus=="Auslaufende Verträge" and (ff["months"] is None or ff["months"]>12):return None
    ratings=position_ratings(raw_text)
    target_choice=[]
    # Only for unfiltered scouting. Manual role/position choices are never silently broadened.
    if not any(choice):
        if lens=="iv":target_choice=["dc"]
        if lens=="av":target_choice=["dl","dr"] if not options.side else ["dl" if options.side=="links" else "dr"]
        if lens=="goal":target_choice=["stc"]
        if lens=="assist":target_choice=["amc","dm"] if d.get("Technische Umsetzung",0)>=13 else []
    near={t for p in have for t in NEAR.get(p,())}
    def raw_fit(p,converted):
        fam=ratings.get(p)
        f=_fit_at(a,d,p,choice,lens,options,fam,converted,perf)
        if f is None:return None
        penalty=(.55 if p in near else .95)+max(0,16-(fam or 7))*.064 if converted else 0
        if converted and fam is not None and fam>=17:penalty*=.48
        rank=.57*f["quality"]+.43*f["tactical"]-penalty
        return rank,p,f,fam,penalty,converted

    direct=[v for p in natural if (v:=raw_fit(p,False))]
    if options.focus=="Umschulung":direct=[]
    if options.focus=="Soforthilfe":extra=[]
    if lens=="assist" and natural and not any(choice):
        extra=[p for p in extra if p in target_choice or p in near and ratings.get(p,0)>=12]
    if direct and not any(choice):
        extra=[p for p in extra if p in target_choice or ratings.get(p,0)>=13 or options.focus=="Umschulung"]
    conversions=[v for p in extra if (v:=raw_fit(p,True))]
    best=max(direct + conversions,key=lambda f:f[0],default=None)
    if not best:return None
    if options.focus=="Linksfuß im Aufbau" and lens=="iv" and a.get("leftfoot",0)<13:return None
    rank,pos,fit,fam,cost,changed=best
    natural_best=max(direct,key=lambda f:f[0],default=None)
    old=natural_best[1] if natural_best else min(have,key=lambda p:(-ratings.get(p,0),p))
    change={"from":old,"to":pos,"delta":fit["quality"]-(natural_best[2]["quality"] if natural_best else rank),
            "familiarity":fam,"risk":cost,"side":False} if changed else None
    e=match_metrics(perf,lens)
    observed=performance(e,perf,lens) if not changed else None
    output=stat_signal(perf,lens,pos)[0] if not changed else None
    q=fit["quality"]
    role_strength=fit["roles"][0][0]
    core=conf.LIMITS.get(lens,{})
    baseline=7+(row["ca"] or 0)*.05 if row["ca"] else None
    specialization=10+2*(role_strength-baseline) if baseline is not None else None
    if lens in MODELS and fit["preferred"]:
        specialization=max(specialization or 0,fit["preferred"][0][1]+.5)
    tactical=fit["tactical"]
    raw_traits=raw.get("belegtespielermerkmale")
    traits_missing=raw_traits is None
    traits=[v for v in (raw_traits or "").split(", ") if v in TRAIT_LABELS]
    tactical+=sum(TRAIT_FIT.get(lens,{}).get(v,0) for v in traits)
    if options.system=="Hohe Linie / Gegenpressing" and lens=="iv" and "DIVES_INTO_TACKLES" in traits:tactical-=.18
    if options.system=="Konter" and "LIKES_TO_TRY_TO_BEAT_OFFSIDE_TRAP" in traits and lens=="goal":tactical+=.23
    reliability=d.get("Zuverlässigkeit")
    growth=d.get("Entwicklung")
    if row["age"] is not None:
        gap=(row["pa"]-row["ca"]) if row["pa"] and row["ca"] else None
        if gap is not None and growth is not None:
            growth=.60*growth+.40*min(20,max(3,10+gap*.14-(max(0,row["age"]-24))*.66))
    risk=min(20,fit["penalty"]+cost*3+(.18*max(0,a["injuryproneness"]-9) if "injuryproneness" in a else 0))
    price=ff["price_score"]
    value=None if price is None else math.sqrt(max(.1,q)*max(.1,price))
    if value is not None:
        value*=min(1,max(.55,(q-5)/7))  # Cheap cannot rescue a low football-quality score.
    own=[]
    for name,p,other,base in squad:
        if p==pos and name!=row["name"] and base is not None:own.append((name,base))
    best_own=max(own,key=lambda x:x[1],default=None)
    upgrade=10+(role_strength-best_own[1])*2.2 if best_own is not None else None
    pair=pairs(d,[(name,other) for name,p,other,_ in squad if name!=row["name"] and
                 ((lens=="iv" and p=="dc") or (lens=="av" and p in WIDE and ((p in LEFT)!=(pos in LEFT))))],lens)
    synergy=compatibility(d,target) if lens=="assist" and target else []
    if observed is not None:
        q=.83*q+.17*observed
    components={"Qualität":q,"Taktik":tactical,"Preis-Leistung":value,"Spezialisierung":specialization,
                "Entwicklung":growth,"Zuverlässigkeit":reliability,"Kadermehrwert":upgrade,
                "Zielstürmer":synergy[0][1] if synergy else None,"Paarfit":pair[0][1]/5 if pair else None}
    weights={
      "assist":{"Qualität":35,"Taktik":25,"Preis-Leistung":20,"Spezialisierung":10,"Entwicklung":10,"Zielstürmer":20},
      "goal":{"Qualität":46,"Taktik":19,"Preis-Leistung":19,"Spezialisierung":8,"Entwicklung":8},
      "iv":{"Qualität":35,"Taktik":21,"Preis-Leistung":25,"Spezialisierung":12,"Zuverlässigkeit":7},
      "av":{"Qualität":35,"Taktik":21,"Preis-Leistung":25,"Spezialisierung":12,"Zuverlässigkeit":7},
      "role":{"Qualität":35,"Taktik":20,"Preis-Leistung":26,"Spezialisierung":9,"Zuverlässigkeit":6,"Entwicklung":4}
    }[lens].copy()
    if budget is None and options.fee is None:weights.pop("Preis-Leistung",None)
    if options.focus=="Preis-Leistung":weights["Preis-Leistung"]+=20
    if options.focus=="Kadermehrwert":
        if upgrade is None:return None
        weights["Kadermehrwert"]=33
    if options.focus=="IV-Partner" and lens=="iv":
        if not pair:return None
        weights["Paarfit"]=31
    if options.focus=="Project 100" and lens=="goal":weights["Entwicklung"]+=10
    score=missing_mix(components,weights)-cost-.22*risk
    if lens=="role":score+=.035*min(5,max(0,role_strength-12))
    cover=sum(known/total for _,_,(_,known,total) in fit["roles"][0][1])/2
    physical_keys=tuple(conf.GROUPS["Physis"])+("leftfoot","rightfoot","consistency","pressure","professionalism","injuryproneness")
    attr_cov=sum(k in a for k in physical_keys)/len(physical_keys)
    confidence=.60*cover+.18*attr_cov+.10*(observed is not None)+.08*(ff["known"] is not None)+.04*(not changed or fam is not None)
    if lens in {"iv","av","role"} and perf and perf.get("minutes",0)>=750:confidence+=.05
    return {"gemfit":round(score,3),"quality":q,"picks":fit["roles"][0][1],"pos":pos,"conversion":change,
            "bargain":0,"output":0,"signal":output,"perf":perf,"lens":lens,"estimated_pressure":False,
            "advanced":{"profile":fit["preferred"],"phases":[[(p,n,as100(v)) for p,n,(v,_,_) in combo]
                                                       for _,combo in fit["roles"]],
                        "ratings":{**{k:as100(v) for k,v in components.items()},
                                   "Rollenqualität":as100(role_strength),"Risiko":as100(risk),
                                   "Vertrauen":round(100*min(1,confidence)),"GEM":as100(score)},
                        "parts":{k:as100(v) for k,v in d.items()},"warnings":fit["warnings"],
                        "financial":ff,"stats":e,"minutes":(perf or {}).get("minutes"),
                        "statement":"Attributprognose" if observed is None else "Mit Liga-Saisonwerten",
                        "familiarity":fam if pos in ratings else None,
                        "availability":"Umschulung prüfen" if changed else "Vertraute Position",
                        "system":options.system,"current":(best_own[0],as100(best_own[1])) if best_own else None,
                        "pairs":pair,"target":[(k,as100(v)) for k,v in synergy],
                        "traits_missing":traits_missing,"traits":[TRAIT_LABELS[v] for v in traits],
                        "unknown_trait_count":raw.get("nichtbenanntespielermerkmale"),"alternatives":[
                            (p,as100(f["quality"]),r) for _,p,f,r,_,_ in
                            sorted(direct+conversions,key=lambda f:-f[0]) if p!=pos][:3]}}

def own_context(db,src,lens):
    from team_source import cached
    data=cached(db,src)
    if not data:return []
    values=(data.get("teams") or {}).values()
    owned=[t for t in values if t.get("own")]
    if len(owned)!=1:return []
    squad=[]
    for p in owned[0].get("players",[])[:45]:
        n=p if type(p)==int else p.get("n")
        if type(n)!=int:continue
        row=db.execute("select name,position,raw from players where src=? and n=?",(src,n)).fetchone()
        if row is None:continue
        a=adjusted_attributes(row["raw"])
        d=dimensions(a)
        for pos in sorted(roles.natural(row["position"])):
            opts=role_choices(a,pos,("","",""),"Neutral",d)
            squad.append((row["name"],pos,d,opts[0][0] if opts else None))
    return squad

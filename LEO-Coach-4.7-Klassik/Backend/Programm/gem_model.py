"""Explainable recruitment. Contributions from price, attributes and games are separable."""
from functools import lru_cache
import math
import role_panel as roles

LENSES={"Rolle & Preis":"role","Torjäger":"goal","Vorlagengeber":"assist","Pressing-Profil":"press","Innenverteidiger":"iv","Außenverteidiger":"av"}
MEASURE={"goal":"Tore ohne Elfmeter","assist":"Vorlagen","press":"Druckaktionen"}
ATTACK={"stc","aml","amr","amc","ml","mr"}
SPECIAL={
 "goal":{"finishing":3,"offtheball":2,"composure":2,"anticipation":1,"firsttouch":1},
 "assist":{"passing":3,"vision":3,"technique":1,"decisions":1,"firsttouch":1},
 "press":{"workrate":3,"stamina":2,"anticipation":2,"acceleration":1,"teamwork":1},
}
def weighted(attrs,phase,k):
    keys,w=roles.weights(phase,k)
    known=[attrs[x] for x in keys if x in attrs]
    if not keys or len(known)!=len(keys):return None
    vals=[(attrs[x],q) for x,q in w.items() if x in attrs]
    base=sum(v*q for v,q in vals)/sum(q for _,q in vals)
    # A couple of weak core skills are more costly than extra decorative attributes help.
    floor=sorted(known)[:max(1,math.ceil(len(known)*.25))]
    score=.76*base+.24*(sum(floor)/len(floor))
    return score,len(known),len(keys)
@lru_cache(maxsize=32)
def standard(p,phase):
    return tuple((k,r) for (ph,k),r in roles.catalog().items() if ph==phase and p in r["positions"])
def fit_player(attrs,position,choice):
    pos,ip,oop=choice
    have=roles.natural(position)
    if pos not in have and pos:return None
    options=(pos,) if pos else sorted(have)
    best=None
    for p in options:
        picks=[]
        for phase,k in (("ip",ip),("oop",oop)):
            if (ip or oop) and not k:continue
            entries=[(k,roles.catalog().get((phase,k)))] if k else standard(p,phase)
            perf=[(fit,key,r) for key,r in entries if r and p in r["positions"] and (fit:=weighted(attrs,phase,key))]
            if not perf:break
            score,k,r=max(perf,key=lambda x:(x[0][0],x[0][1]/x[0][2],x[1]))
            picks.append((phase,roles.label(r),score))
        else:
            ss=[x[2][0] for x in picks]
            if not ss:continue
            q=.72*sum(ss)/len(ss)+.28*min(ss)
            e=(q,p,picks)
            if best is None or q>best[0]:best=e
    return best
def stat_signal(perf,lens,role):
    if not perf or perf.get("minutes",0)<450:return None,0
    m=perf["minutes"]
    # Shrink early samples; known counts are still displayed as observed rates.
    if lens=="role":
        if role=="stc":lens="goal"
        elif role in ATTACK:lens="assist"
        else:return None,0
    if lens=="goal":
        g=perf.get("goals");pen=perf.get("penalties")
        if g is None or pen is None or pen>g:return None,0
        total=g-pen; scale=2.1
    elif lens=="assist":
        total=perf.get("assists");scale=2.8
    elif lens=="press":
        total=perf.get("pressures");scale=.12
    else:return None,0
    if total is None:return None,0
    rate=90*total/m
    # Context is first-team league only; never claim cross-league rankings from these rates.
    bonus=min(1.7,scale*(90*total/(m+600)))
    return (MEASURE[lens],total,rate,m,perf.get("club","")),bonus
def conversion(raw,attrs,positions,choice):
    """Probe a requested role even when its position is not natural."""
    from leo_roles import NEAR,position_ratings
    base=roles.natural(positions)
    if not base or base=={"gk"} or not any(choice):return None
    own=fit_player(attrs,positions,("","",""))
    if not own:return None
    goal,ip,oop=choice
    options={goal} if goal else set(roles.POSITIONS)
    options -= base|{"gk","sw"}
    for phase,k in (("ip",ip),("oop",oop)):
        if k:
            r=roles.catalog().get((phase,k))
            if not r:return None
            options.intersection_update(r["positions"])
    rated=position_ratings(raw)
    near={t for p in base for t in NEAR.get(p,())}
    mirror={"dl":"dr","dr":"dl","wbl":"wbr","wbr":"wbl","ml":"mr","mr":"ml","aml":"amr","amr":"aml"}
    flipped={mirror[p] for p in base if p in mirror}
    match=[]
    for p in sorted(options):
        x=fit_player(attrs,p,(p,ip,oop))
        if not x or any(q[2][1]/q[2][2]<.80 for q in x[2]):continue
        diff=x[0]-own[0]
        known=rated.get(p)
        equal_side=p in flipped and abs(diff)<=.25
        early=(p in near and known is not None and known>=12 and diff>=-.15)
        if diff < (.55 if p in near else .90) and not (equal_side or early):continue
        risk=1.05 if known is None else .35 if known>=15 else .75 if known>=10 else 1.2
        if p not in near:risk+=.4
        match.append((x,{"from":own[1],"to":p,"delta":diff,"familiarity":known,"risk":risk,"side":equal_side}))
    return max(match,key=lambda a:a[0][0]-a[1]["risk"],default=None)

def score_player(row,choice,ceiling,lens,perf=None,allow_conversion=False):
    if ceiling is not None and (not ceiling or not isinstance(row["value_high"],int) or not 0<=row["value_high"]<=ceiling):return None
    attrs=roles.attributes(row["raw"])
    rr=fit_player(attrs,row["position"],choice)
    change=None
    if not rr and allow_conversion:
        t=conversion(row["raw"],attrs,row["position"],choice)
        if t:rr,change=t
    if not rr:return None
    q,pos,picks=rr
    special=SPECIAL.get(lens)
    if special:
        if pos=="gk":return None
        found={k:w for k,w in special.items() if k in attrs}
        if len(found)<len(special)-1:return None
        skill=sum(attrs[k]*w for k,w in found.items())/sum(found.values())
        q=.7*q+.3*skill
    # Maximum 1.65 points on a 20-point attribute scale: cheap alone is not good.
    bargain=1.65*(1-math.sqrt(row["value_high"]/ceiling)) if ceiling is not None else 0
    signal,output=stat_signal(perf,lens,pos) if not change else (None,0)
    risk=change["risk"] if change else 0
    return {"gemfit":round(q+bargain+output-risk,3),"quality":q,"picks":picks,"pos":pos,"conversion":change,
            "bargain":bargain,"output":output,"signal":signal,"perf":perf,
            "lens":lens,"estimated_pressure":lens=="press" and signal is None}


# Research evidence is contextual, not a new unvalidated scoring weight.
def fit_player_with_research(attrs,position,choice,attributes=()):
    from research_classic_bridge46 import recruitment_context
    return {"classic_fit":fit_player(attrs,position,choice),"research":recruitment_context(attributes),"ranking_changed":False}


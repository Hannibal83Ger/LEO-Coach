"""LEO coaching test floors, not SI thresholds or probabilities.
Exact numbers are transparent starting hypotheses on the FM 1-20 scale.
Source background: Sports Interactive FM27 tactical tweaks and FM27 tactical
effectiveness, FMDelicious 1.9M match attribute experiments. No causal claim.
"""
from gem_play42 import P
from ability_compass46 import LABEL
from gem_intelligence import adjusted_attributes
import role_panel as roles

SOURCES=("https://www.footballmanager.com/fm27/features/fm27-tactical-tweaks-and-match-engine-upgrades",
"https://www.footballmanager.com/de/the-dugout/taktische-effektivitaet-wie-funktioniert-das-neue-schluesselfeature-von-fm27",
"https://www.fmdelicious.com/forum/topic/11945/fm27-player-attributes-tested-1-9-million-matches/1")
# Community reference: squirrel_plays FM27 medians via FMPortugal, 16 Nov 2026.
# Actual target league membership is absent in the current save export; no fake local median.
LEVELS={
 "Elite / Titel":(3,(15,15,15,14,13,15,14)),
 "1. Liga / Premier League":(2,(14,14,14,13,12,14,13)),
 "2. Liga / Championship":(0,(12,13,13,11,11,12,12)),
 "3. Liga / League One":(-1,(12,12,12,10,10,11,10)),
 "4. Liga / League Two":(-2,(11,11,11,9,10,10,10)),
 "5. Liga / National League":(-3,(11,11,10,9,10,9,9)),
 "Amateur / unter 5. Liga":(-4,(9,10,9,8,8,8,8))}
DEFAULT_LEVEL="2. Liga / Championship"
MEASURED=("acceleration","pace","stamina","strength","jumpingreach","anticipation","concentration")
LEVEL_SOURCE="https://fmportugal.net/en/atributos-mais-importantes-fm27/"
def scaled(rule,level):
 offset,median=LEVELS[level["fallback"] if isinstance(level,dict) else level]
 ref=LEVELS[DEFAULT_LEVEL][1]
 delta={a:v-b for a,v,b in zip(MEASURED,median,ref)}
 fallback={a:max(4,min(19,f+delta.get(a,offset))) for a,f in rule.items()}
 if not isinstance(level,dict):return fallback
 for a,f in rule.items():
  stat=level["stats"].get(a)
  if stat:
   # Core attributes require the median, supporting skills the lower quartile;
   # the weakest acceptable support threshold may sit one point under Q1.
   import math
   floor=math.ceil(stat["median"]) if f>=12 else int(stat["p25"])-(1 if f<=10 else 0)
   fallback[a]=max(1,min(19,floor))
 return fallback

RULES={}
def add(keys,rule):
    for k in keys.split():
        assert k not in RULES
        RULES[k]=dict((a,int(v)) for a,v in (part.split(":") for part in rule.split()))
add("dair mair","jumpingreach:12 heading:11 anticipation:10")
add("dfeet mfeet","tackling:11 anticipation:11 positioning:10")
add("dboth mboth","jumpingreach:12 heading:11 tackling:11 anticipation:11")
add("dall mall","tackling:10 passing:11 decisions:11 teamwork:10")
add("pass","passing:12 firsttouch:11 decisions:11")
add("build dhalfbuild","passing:12 technique:11 vision:11 decisions:11")
add("dconnect","passing:11 firsttouch:11 positioning:11 decisions:11")
add("box","positioning:12 marking:11 jumpingreach:12 concentration:11")
add("depth","acceleration:12 pace:12 agility:11 balance:10 anticipation:12 positioning:12 decisions:11 concentration:11")
add("stop","tackling:11 positioning:11 acceleration:11 pace:11")
add("keeper","reflexes:12 agility:12 handling:11 oneonones:11 positioning:11")
add("area","commandofarea:12 aerialreach:12 communication:11 anticipation:11")
add("starter","passing:11 kicking:11 decisions:11 composure:11")
add("dhalf","positioning:12 anticipation:11 tackling:11 decisions:11")
add("anchor","positioning:12 anticipation:11 tackling:11 decisions:11 teamwork:10")
add("dm_wunder","jumpingreach:12 heading:12 tackling:12 passing:12 vision:12 concentration:12 strength:12 anticipation:12")
add("tempo","passing:12 decisions:12 vision:11 firsttouch:11")
add("creator mhalfcreator wingcreator achances ahalfassist","passing:12 vision:12 technique:11 decisions:11")
add("widewin","tackling:11 workrate:12 stamina:11 acceleration:11")
add("cross wing","crossing:12 acceleration:11 dribbling:11 stamina:11")
add("invert","firsttouch:11 passing:12 technique:11 decisions:11")
add("inside cut","dribbling:12 agility:11 offtheball:11 technique:11")
add("widehybrid ahybrid","crossing:11 dribbling:11 decisions:11 acceleration:11")
add("press apress","workrate:12 stamina:12 teamwork:11 acceleration:11")
add("resist","firsttouch:12 composure:12 decisions:11 technique:11")
add("carry","dribbling:12 acceleration:11 balance:11 firsttouch:11")
add("b2b","stamina:12 workrate:12 teamwork:11 passing:11")
add("mhalf","offtheball:11 firsttouch:11 decisions:11 anticipation:11")
add("mhalfrun runner","offtheball:12 acceleration:12 pace:12 anticipation:11")
add("finisher footfin","finishing:12 composure:11 offtheball:11")
add("target","jumpingreach:12 strength:12 heading:11 balance:11")
add("connect dropst","firsttouch:12 passing:11 teamwork:11 decisions:11")
add("headfin","jumpingreach:13 heading:12 anticipation:11")
add("mixfin","jumpingreach:12 heading:11 finishing:12 composure:11")
add("strikerall","finishing:11 firsttouch:11 passing:11 offtheball:11")
add("highst","acceleration:12 pace:12 offtheball:12 anticipation:11")
add("far","offtheball:12 anticipation:12 jumpingreach:11")
add("ahalfgoal","finishing:12 offtheball:12 technique:11 anticipation:11")
add("airquality","jumpingreach:13 heading:12 strength:11")
add("secureline securemid","composure:12 decisions:12 passing:11 firsttouch:11")
add("crossquality","crossing:12 technique:11 decisions:11")
add("secureconnect","firsttouch:12 composure:12 passing:11 decisions:11")
# Additional specialist differentiation, rather than global pace or CA.
def refine(keys,spec):
 for k in keys.split():
  RULES[k].update({a:int(v) for a,v in (w.split(":") for w in spec.split())})
refine("dair mair airquality","strength:12 anticipation:11")
refine("dfeet mfeet","strength:11 concentration:11")
refine("dboth mboth","strength:12 positioning:11 concentration:11")
refine("dall mall","positioning:11 strength:11 anticipation:11")
refine("pass","vision:11 composure:11")
refine("build dhalfbuild","firsttouch:11 composure:11")
refine("dconnect","anticipation:11 composure:11")
refine("box","tackling:12 anticipation:12 strength:12 heading:11")
refine("stop","marking:12 anticipation:12 concentration:11")
refine("keeper","concentration:12")
refine("area","handling:12 decisions:11")
refine("starter","vision:11 handling:11")
refine("dhalf","marking:11 concentration:11")
refine("anchor","concentration:12 strength:11")
refine("tempo","technique:11 composure:11")
refine("creator mhalfcreator wingcreator achances ahalfassist","firsttouch:11 composure:11")
refine("widewin","pace:12 positioning:11 anticipation:11")
refine("cross wing","pace:12 agility:11 technique:11")
refine("invert","vision:11 agility:11 composure:11")
refine("inside cut","acceleration:12 pace:12 finishing:11")
refine("widehybrid ahybrid","pace:12 firsttouch:11 agility:11")
refine("press apress","anticipation:12 pace:11")
refine("resist","balance:12 agility:11")
refine("carry","pace:12 agility:12 technique:11")
refine("b2b","tackling:11 acceleration:11 offtheball:11")
refine("mhalf","vision:11 composure:11")
refine("mhalfrun runner","agility:11 stamina:11")
refine("finisher footfin","anticipation:12 acceleration:11")
refine("target","finishing:11 firsttouch:11")
refine("connect dropst","vision:11 composure:11 strength:11")
refine("headfin","offtheball:12 strength:11 finishing:11")
refine("mixfin","offtheball:12 anticipation:11")
refine("strikerall","technique:11 acceleration:11")
refine("highst","finishing:12 composure:11")
refine("far","heading:11 finishing:11 acceleration:11")
refine("ahalfgoal","acceleration:11 dribbling:11")
refine("secureline securemid","positioning:11 anticipation:11")
refine("crossquality","acceleration:12 pace:12")
refine("secureconnect","vision:11 teamwork:11")
# Initial DM hybrid deliberately weights the requested eight equally.
def profile_weights(k):
 return {a:(5 if f>=13 else 4 if f>=12 else 3 if f>=11 else 2) for a,f in RULES[k].items()}

assert set(RULES)==set(P),(set(P)-set(RULES),set(RULES)-set(P))

def checks(attrs,rules,title,required,level,weights=None):
    items=[]
    for attr,floor in rules.items():
        v=attrs.get(attr)
        if type(v) is not int or not 1<=v<=20:v=None
        reference=level["stats"].get(attr) if isinstance(level,dict) else None
        items.append({"weight":(weights or {}).get(attr,1),"basis":reference["basis"] if reference else "TEST-Niveau","sample":reference["n"] if reference else None,"good":reference["p75"] if reference else None,"title":title,"required":required,"key":attr,"label":LABEL.get(attr,attr),
            "value":v,"min":floor,"status":"offen" if v is None else "stop" if v<floor else "ok"})
    return items

def assess(raw,pick,chosen,level=DEFAULT_LEVEL):
    attrs=adjusted_attributes(raw);items=[];role_scores=[];profile_states={}
    for k,req in chosen:
        a=checks(attrs,scaled(RULES[k],level),P[k].title,req=="Muss",level,profile_weights(k));items+=a
        profile_states[k]="stop" if any(x["status"]=="stop" for x in a) else "offen" if any(x["status"]=="offen" for x in a) else "ok"
    for phase,k in zip(("ip","oop"),pick[1:]):
        if not k:continue
        row=roles.catalog().get((phase,k))
        if not row:continue
        from role_priority472 import floors,weights
        thresholds=floors(phase,k)
        items+=checks(attrs,scaled(thresholds,level),"FM: "+roles.label(row),True,level,weights(phase,k))
        v=roles.fit(attrs,phase,k)
        role_scores.append(v*5 if v is not None else None)
    hard=[x for x in items if x["required"]]
    hard_stop=any(x["status"]=="stop" for x in hard)
    hard_open=any(x["status"]=="offen" for x in hard)
    if chosen and not any(req=="Muss" for _,req in chosen):
        if all(profile_states[k]=="stop" for k,_ in chosen):hard_stop=True
        elif not any(profile_states[k]=="ok" for k,_ in chosen):hard_open=True
    warnings=[]
    injury=attrs.get("injuryproneness")
    if type(injury) is int and injury>=15:warnings.append(f"Verletzungsanfälligkeit {injury}/20 – Risiko prüfen (kein automatischer Ausschluss).")
    failures=[f'{x["title"]}: {x["label"]} {x["value"]} < {x["min"]}'+(" (Bonus)" if not x["required"] else "") for x in items if x["status"]=="stop"]
    unknown=[f'{x["title"]}: {x["label"]} fehlt (Soll ≥ {x["min"]})' for x in items if x["status"]=="offen"]
    return {"status":"stop" if hard_stop else "offen" if hard_open else "ok","checks":items,
            "passed":sum(x["status"]=="ok" for x in items),"total":len(items),"failures":failures,"unknown":unknown,
            "warnings":warnings,"profile_states":profile_states,"role_score":round(sum(role_scores)/len(role_scores),1) if role_scores and all(x is not None for x in role_scores) else None,
            "level":level["label"] if isinstance(level,dict) else level,"rule":"TEST / LEO-Mindestattribute nach Zielniveau; Rollenaufgabe, Community-Positionstests und Liga-Referenz; keine native FM-Grenze"}

def apply(raw,pick,chosen,perf,level=DEFAULT_LEVEL):
    gate=assess(raw,pick,chosen,level)
    perf=dict(perf)
    perf["season_status"]=perf["status"]
    if gate["status"]=="stop":perf["status"]="ausgeschlossen"
    elif gate["status"]=="offen" and perf["status"]=="passt":perf["status"]="prüfen"
    return perf,gate

"""Formation-aware automatic selections that remain separate from FM's own picks."""
import gem_model as gems
from leo_roles import position_ratings
import recruit_plan
import role_panel as roles
import team_source as tm
import lineup_constraints as lc

MODES={
    "Beste Elf":"best",
    "Beste junge Elf (U23)":"young",
    "Beste erfahrene Elf (28+)":"veteran",
    "Erholteste passende Elf":"fresh",
    "Rotation mit Rollenfit":"rotate",
}
POS={"TW":"gk","RV":"dr","LV":"dl","IV":"dc","LWB":"wbl","RWB":"wbr","SW":"sw",
     "DM":"dm","RM":"mr","LM":"ml","ZM":"mc","LA":"aml","RA":"amr","OM":"amc","ST":"stc"}

def requirements(tactic):
    with_ball,valid=tm.board(tactic,"ip")
    without,_=tm.board(tactic,"oop")
    pair={q["pick"]:q for q in without if q["pick"] is not None} if valid else {}
    names={(ph,r["name"]):key for (ph,key),r in roles.catalog().items()}
    output=[]
    for q in with_ball:
        fields=[]
        for phase,slot in (("ip",q),("oop",pair.get(q["pick"]))):
            if slot is None or slot["pos"] not in POS:continue
            fields.append((phase,POS[slot["pos"]],names.get((phase,slot["role"]))))
        output.append((q["slot"],fields))
    return output, valid

def compare(req,candidate):
    out=[]
    natural,known,attrs=candidate
    for phase,pos,role in req:
        score=known.get(pos) if pos not in natural else 20
        if score is None or score<14:return None
        if role:
            val=gems.weighted(attrs,phase,role)
            if val is None:return None
            strength=val[0]
        else:
            same=[x[0] for k,_ in gems.standard(pos,phase) if (x:=gems.weighted(attrs,phase,k))]
            if not same:return None
            # A position is known, but its actual role is not: use a conservative positional range.
            levels=sorted(same)
            strength=levels[len(levels)//2]-.30
        out.append(strength-(20-score)*.18)
    return .72*sum(out)/len(out)+.28*min(out) if out else None

def choose(tactic,players,mode,fitness=None,starters=(),*,rules=None,details=None):
    if mode not in MODES.values():raise ValueError("Unbekanntes Aufstellungsprofil.")
    fitness=fitness or {}
    if mode=="fresh" and not any(p.get("condition") is not None for p in fitness.values()):
        raise ValueError("Keine aktuelle Live-Kondition. FM offen lassen und „Aus laufendem FM lesen“ drücken.")
    requirements_by_slot,paired=requirements(tactic)
    if not any(req for _,req in requirements_by_slot):
        raise ValueError("Keine lesbaren Positionscodes für diese Formation.")
    pool=[];features=[];fitness_rows=[]
    for p in sorted(players,key=lambda p:(p["name"].casefold(),p["n"])):
        read=fitness.get(p["n"],{})
        if read.get("injuries",0)>0:
            continue
        if mode=="fresh" and read.get("condition") is None:
            continue
        pool.append(p);fitness_rows.append(read)
        features.append((roles.natural(p["position"]),position_ratings(p["raw"]),roles.attributes(p["raw"])))
    base=[];weighted=[]
    existing=set(starters)
    for _,req in requirements_by_slot:
        quals=[compare(req,c) for c in features]
        base.append(quals)
        best=max((f for f in quals if f is not None),default=0)
        line=[]
        for p,q,health in zip(pool,quals,fitness_rows):
            if q is None:
                line.append(None);continue
            val=q
            age=p["age"]
            alternate=q>=max(6.5,best-3.0)
            if mode=="young" and type(age) is int and age<=23 and alternate:
                val+=2.1+min(3,23-age)*.12
            if mode=="veteran" and type(age) is int and age>=28 and alternate:
                val+=2.0+min(5,age-28)*.10
            if mode=="fresh":
                # Prefer better recovery without sacrificing basic suitability at a position.
                energy=health["condition"]/100
                fatigue=max(0,health.get("jadedness") or 0)
                val+=min(2.2,max(-4,(energy-85)*.12))-min(1.6,fatigue/1100)
                if q<best-3 and energy<92:val-=1
            if rules:
                quality=features[len(line)][2]
                for label,attrs in (("Speed",("pace","acceleration")),("Technical",("technique","firsttouch","passing"))):
                    observed=[quality[k] for k in attrs if k in quality]
                    if observed:val+=rules.preferences.get(label,0)*(sum(observed)/len(observed)-10)/10
            if mode=="rotate" and p["n"] not in existing and alternate:
                val+=1.55
            line.append(val if val>0 else None)
        weighted.append(line)
    slot_ids=[i for i,_ in requirements_by_slot]
    picked=(lc.solve(weighted,slot_ids,pool,rules) if rules else recruit_plan.assign(weighted))
    if details is not None and rules:
        details["bank"],details["uncovered"]=lc.reserves(pool,base,slot_ids,[q for _,q in requirements_by_slot],picked,rules)
        details["u21"]=sum(j is not None and type(pool[j]["age"]) is int and pool[j]["age"]<21 for j in picked)
    proposal={}
    for i,who in enumerate(picked):
        if who is None:
            continue
        slot,req=requirements_by_slot[i]
        p=pool[who];health=fitness_rows[who]
        proposal[slot]={"slot":slot,"name":p["name"],"n":p["n"],"fit":base[i][who],"age":p["age"],
                        "condition":health.get("condition"),"bans":health.get("bans"),"bench":False}
    return proposal,paired

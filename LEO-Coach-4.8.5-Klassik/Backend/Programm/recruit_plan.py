"""Plan first, players second: local and explainable reverse scouting."""
from math import hypot,sqrt
from statistics import median
import gem_model as gems
import role_panel as roles
import transfer_fees as fees
from leo_roles import position_ratings

PHASES=("ip","oop")
POS={"gk":(.5,.89),"dl":(.11,.72),"dc":(.5,.72),"dr":(.89,.72),"dm":(.5,.55),
     "wbl":(.11,.54),"wbr":(.89,.54),"ml":(.11,.38),"mc":(.5,.38),"mr":(.89,.38),
     "aml":(.11,.22),"amc":(.5,.22),"amr":(.89,.22),"stc":(.5,.07)}
BASE=[("gk",.50,.90,"GK-IP","GK-OOP"),("dl",.11,.72,"WB-IP","FB-OOP"),
      ("dc",.40,.72,"BCB","CB-OOP"),("dc",.60,.72,"CB-IP","CB-OOP"),("dr",.89,.72,"FB-IP","FB-OOP"),
      ("dm",.40,.54,"DLP","DM-OOP"),("dm",.60,.54,"DM-IP","PDM"),
      ("aml",.11,.22,"IF","TW"),("amc",.50,.25,"AM-IP","TAM"),
      ("amr",.89,.22,"W-IP","W-OOP"),("stc",.50,.10,"CFD-IP","TCF")]
RULE_OPTIONS={
 "width":("Ausgewogen","Breiter","Enger"),"focus":("Gemischt","Über die Flügel","Durch die Mitte"),
 "press":("Mittlerer Block","Hohes Pressing","Tiefer Block"),"cover":("Ausgewogen","Ein Außenverteidiger bleibt"),
}
RULE_LABELS={"width":"Angriffsbreite","focus":"Angriffsfokus","press":"Pressinghöhe","cover":"Absicherung"}
DESCR={"aufbau":"Aufbauverteiler","kreation":"Chancenkreator","halbraum":"Halbraumspieler","breite":"Breitengeber",
       "tiefe":"Tiefenläufer","vorruecken":"nachrückender Spieler","sicherheit":"sicherer Verbindungsspieler",
       "absichern":"Absicherer","tor":"Torwart","ablage":"Wandspieler","decken":"Raumverteidiger",
       "outlet":"Umschaltstation","pressen":"Pressingspieler","tracking":"Rückwärtsarbeiter"}

def role(p,k):
    return roles.catalog().get((p,k)) or {}
def default_board():
    p=[]
    for i,(pos,x,y,ip,oop) in enumerate(BASE):
        r={}
        for phase,k in zip(PHASES,(ip,oop)):
            if pos not in role(phase,k).get("positions",[]):
                opts=roles.choices(phase,pos);k=next(iter(opts.values()),"")
            r[phase]={"pos":pos,"x":x,"y":y,"role":k}
        p.append({"i":i,**r})
    return p

def move(node,x,y,phase,derive):
    node["x"]=min(.94,max(.06,x));node["y"]=min(.92,max(.065,y))
    if derive and node["pos"]!="gk":
        target=min((k for k in POS if k!="gk"),key=lambda k:(2*(POS[k][0]-node["x"])**2+(POS[k][1]-node["y"])**2,k))
        node["pos"]=target
        if target not in role(phase,node["role"]).get("positions",[]):node["role"]=""

def fit(p,slot,attrs=None):
    vals=[]
    available=roles.natural(p["position"])
    familiarity=None
    keys=[]
    for phase in PHASES:
        node=slot[phase]
        key=node["role"];pos=node["pos"]
        if not key:continue
        if pos not in role(phase,key).get("positions",[]):return None
        if pos not in available:
            familiarity=position_ratings(p["raw"]) if familiarity is None else familiarity
            known=familiarity.get(pos)
            if known is None or known<15:return None
            penalty=(20-known)*.10
        else:penalty=0
        keys.append((phase,key,penalty))
    if not keys:return None
    attrs=roles.attributes(p["raw"]) if attrs is None else attrs
    for phase,key,penalty in keys:
        score=gems.weighted(attrs,phase,key)
        if not score:return None
        vals.append(score[0]-penalty)
    if not vals:return None
    base=.72*sum(vals)/len(vals)+.28*min(vals)
    need=slot.get("demands",[])
    known=[attrs[k] for k in need if k in attrs]
    return .88*base+.12*(sum(known)/len(known)) if need and len(known)>=len(need)*.75 else base

def plan_slots(slots,settings):
    import copy
    out=copy.deepcopy(slots)
    for q in out:
        ip=q["ip"];oop=q["oop"]
        a=role("ip",ip["role"]).get("tasks",())
        b=role("oop",oop["role"]).get("tasks",())
        demands=set()
        if settings.get("press")==RULE_OPTIONS["press"][1] and ("pressen" in b or oop["y"]<.4):
            demands.update(("stamina","workrate","anticipation"))
        if (settings.get("width")==RULE_OPTIONS["width"][1] or settings.get("focus")==RULE_OPTIONS["focus"][1]) and "breite" in a:
            demands.update(("crossing","acceleration","offtheball"))
        if settings.get("focus")==RULE_OPTIONS["focus"][2] and (.36<=ip["x"]<=.64) and any(t in a for t in ("aufbau","kreation")):
            demands.update(("passing","decisions","firsttouch"))
        q["demands"]=sorted(demands)
    return out

def assign(matrix):
    """Minimum-cost rectangular assignment. Dummy columns represent uncovered places."""
    n=len(matrix)
    if not n:return []
    width=len(matrix[0])
    c=[[20-(x if x is not None else -1) for x in row]+[20]*n for row in matrix]
    m=width+n
    potential=[0.]*(n+1);price=[0.]*(m+1);owner=[0]*(m+1);parent=[0]*(m+1)
    for i in range(1,n+1):
        owner[0]=i;j0=0;distance=[float("inf")]*(m+1);seen=[False]*(m+1)
        while True:
            seen[j0]=True;i0=owner[j0];delta=float("inf");j1=0
            for j in range(1,m+1):
                if seen[j]:continue
                q=c[i0-1][j-1]-potential[i0]-price[j]
                if q<distance[j]:distance[j]=q;parent[j]=j0
                if distance[j]<delta:delta=distance[j];j1=j
            for j in range(m+1):
                if seen[j]:potential[owner[j]]+=delta;price[j]-=delta
                else:distance[j]-=delta
            j0=j1
            if owner[j0]==0:break
        while j0:
            j1=parent[j0];owner[j0]=owner[j1];j0=j1
    out=[None]*n
    for j in range(1,width+1):
        if owner[j] and matrix[owner[j]-1][j-1] is not None:out[owner[j]-1]=j-1
    return out

def role_name(slot,phase):
    k=slot[phase]["role"];rec=role(phase,k)
    return roles.label(rec) if rec else "offen"

def instructions(slot):
    return " / ".join(role_name(slot,p) for p in PHASES)

def archetype(slot):
    base=[]
    for phase in PHASES:
        r=role(phase,slot[phase]["role"])
        if r:
            first=next((x for x in r.get("tasks",[]) if x in DESCR),None)
            if first and DESCR[first] not in base:base.append(DESCR[first])
    return " + ".join(base) or "Rolle noch offen"

def analyze(slots,squad,cohort=()):
    slots=[q for q in slots if all(q[ph]["role"] for ph in PHASES)]
    mapped=[[fit(p,q) for p in squad] for q in slots]
    assignment=assign(mapped)
    result=[]
    for i,q in enumerate(slots):
        m=[v for v in mapped[i] if v is not None]
        qualified=[(f,p["club"]) for p in cohort if (f:=fit(p,q)) is not None]
        peer=sorted(f for f,_ in qualified)
        clubs={club for _,club in qualified}
        benchmark=peer[int(.60*(len(peer)-1))] if len(peer)>=10 and len(clubs)>=4 else None
        exact=assignment[i];best=mapped[i][exact] if exact is not None else None
        levels=sorted(m,reverse=True)
        reference=benchmark if benchmark is not None else (median(levels) if len(levels)>=3 else None)
        if not any(q[p]["role"] for p in PHASES):continue
        gap=(max(0.,reference-best) if reference is not None and best is not None else 0)
        urgency=(4 if best is None else 0)+gap+(1.15 if len(levels)<2 else 0)
        result.append({"slot":q,"name":squad[exact]["name"] if exact is not None else None,
                       "fit":best,"second":levels[1] if len(levels)>1 else None,"coverage":len(levels),
                       "benchmark":benchmark,"peer_n":len(peer),"reference":reference,
                       "urgency":urgency,"kind":archetype(q)})
    return sorted(result,key=lambda r:(-r["urgency"],r["fit"] if r["fit"] is not None else -1,r["slot"]["i"]))[:3]

def synergy(slots,settings):
    def group(phase,tag):
        return [s[phase] for s in slots if tag in role(phase,s[phase]["role"]).get("tasks",[])]
    advice=[]
    for phase,title in (("ip","Mit Ball"),("oop","Ohne Ball")):
        overlaps=[]
        nodes=[s[phase] for s in slots if s[phase]["role"]]
        for i,a in enumerate(nodes):
            for b in nodes[i+1:]:
                if hypot(a["x"]-b["x"],a["y"]-b["y"])<.080:
                    overlaps.append(f'{a["pos"].upper()} und {b["pos"].upper()}')
        if overlaps:advice.append((title+" · Raumkonflikt","Sehr nahe Entwurfspositionen: "+", ".join(overlaps[:2])+". Prüfe, wer absinkt oder ausweicht."))
    wide=group("ip","breite")
    for left,side in ((True,"links"),(False,"rechts")):
        onside=lambda x:x<.43 if left else x>.57
        half=[q for q in group("ip","halbraum") if onside(q["x"]) and q["y"]<.60]
        flank=[q for q in wide if onside(q["x"])]
        if half and flank:
            advice.append(("Mit Ball · "+side.capitalize(), "Halbraumrolle plus Breitengeber: Die Aufgaben ergänzen sich auf dieser Seite. Teste, ob außen eine freie Anspielstation bleibt."))
        elif half and settings.get("focus")==RULE_OPTIONS["focus"][1]:
            advice.append(("Mit Ball · "+side.capitalize(),"Du willst über die Flügel angreifen, aber hier zieht die Rolle eher ein und kein Breitengeber ist geplant."))
    deep=group("ip","tiefe")
    if group("ip","kreation") and deep:
        advice.append(("Mit Ball · Verbindung","Kreative Rolle und Tiefenläufer ergänzen sich: einer bietet sich für den letzten Pass an, der andere bedroht den Raum dahinter."))
    if not deep:
        advice.append(("Mit Ball · Tiefe","Keine geplante Rolle mit klarer Tiefenaufgabe. Gegen eine hoch stehende Abwehr kann das den Weg hinter die Kette kosten."))
    if settings.get("press")==RULE_OPTIONS["press"][1]:
        press=group("oop","pressen")
        if len(press)<2:
            advice.append(("Ohne Ball · Pressing","Hohes Pressing ist geplant, aber höchstens eine Rolle ist ausdrücklich als Pressingspieler hinterlegt. Die vordere Staffelung im Spiel prüfen."))
        elif not group("oop","absichern"):
            advice.append(("Ohne Ball · Absicherung","Mehrere aktive Pressingrollen, aber keine ausdrückliche Absicherung. Prüfe, wer den Pass hinter die erste Linie abfängt."))
        else:advice.append(("Ohne Ball · Pressing","Pressingrollen und eine Absicherung sind geplant. Ob die Abstände passen, muss der Spielvergleich zeigen."))
    advances=[q for q in group("ip","vorruecken") if q["pos"] in ("dl","dr","wbl","wbr")]
    if len(advances)>=2 and settings.get("cover")==RULE_OPTIONS["cover"][1]:
        advice.append(("Mit Ball · Widerspruch","Beide Außenverteidiger haben eine aufrückende Rolle, obwohl einer absichern soll. Lege fest, welche Seite zurückbleibt."))
    if settings.get("width")==RULE_OPTIONS["width"][1] and not wide:
        advice.append(("Mit Ball · Breite","Breite ist gewünscht, aber keine Rollenaufgabe hält ausdrücklich außen. Rolle oder Einstellung gegenprüfen."))
    return advice

def price(row,today,known):
    clauses=[q["amount"] for q in known if q["kind"]=="clause" and q.get("amount",0)>0]
    if clauses:return min(clauses),"Ausstiegsklausel"
    guess=fees.estimate(row,today)
    if guess:return guess["high"],"Schätzobergrenze"
    return row["value_high"],"nur Marktwert"

def target_list(candidates,need,budget,today,fee_rows,league_members=(),limit=12):
    found=[]
    benchmark=need.get("benchmark")
    starter=need.get("fit")
    for p in candidates:
        amount,basis=price(p,today,fee_rows.get(str(p["tag"]),()))
        if type(amount) is not int or amount<0 or amount>budget:continue
        q=fit(p,need["slot"])
        if q is None or (benchmark is not None and q<benchmark):continue
        if starter is not None and need.get("coverage",0)>=2 and q<starter+.15:continue
        # The price bonus is capped: superior tactical fit still comes first.
        score=q+1.35*(1-sqrt(amount/budget))
        if basis=="nur Marktwert":score-=.45
        signal=None
        if p["n"] in league_members:
            score+=.10
            if (perf:=p.get("season")) and perf.get("club")==p["club"]:
                tags=set().union(*(set(role(ph,need["slot"][ph]["role"]).get("tasks",[])) for ph in PHASES))
                lens=("goal" if "tiefe" in tags and need["slot"]["ip"]["pos"]=="stc" else
                      "press" if "pressen" in tags else "assist" if "kreation" in tags else None)
                if lens:
                    signal,bonus=gems.stat_signal(perf,lens,need["slot"]["ip"]["pos"])
                    score+=min(.65,bonus)
        gem=bool(benchmark is not None and q>=benchmark+.35 and amount<=.65*budget and basis!="nur Marktwert")
        found.append({"n":p["n"],"name":p["name"],"club":p["club"],"fit":q,"price":amount,"basis":basis,
                      "gem":gem,"rank":score,"same_league":p["n"] in league_members,"signal":signal})
    return sorted(found,key=lambda r:(r["basis"]=="nur Marktwert",-r["rank"],r["price"],r["name"]))[:limit]

def package(rows,budget):
    """Choose one candidate per need, without counting one player or the money twice."""
    from itertools import product
    choices=[[None]+[p for p in r if p["basis"]!="nur Marktwert"] for r in rows]
    best=None
    for picks in product(*choices):
        used=[p["n"] for p in picks if p]
        cost=sum(p["price"] for p in picks if p)
        if cost>budget or len(set(used))!=len(used):continue
        metric=(len(used),sum(3-i for i,p in enumerate(picks) if p),
                sum(p["rank"] for p in picks if p),-cost)
        if best is None or metric>best[0]:best=(metric,picks,cost)
    return (best[1],best[2]) if best else ((),0)

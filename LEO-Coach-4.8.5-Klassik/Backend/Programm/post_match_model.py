"""Post-match projections. No live sources or estimated events."""
from collections import Counter
import math
SIDES=("own","other")
GROUPS=("Allgemein","Offensiv","Defensiv")
VIEWS={
 "Allgemein":("Aktionsdichte","Passwege","Schüsse","Flanken","Aktionen","Passverbindungen","Standards"),
 "Offensiv":("Passwege","Schüsse","Flanken","Schussentstehung","Passverbindungen","Aktionsdichte","Standards"),
 "Defensiv":("Ballverluste","Ballgewinne","Defensivaktionen","Gegnerische Abschlüsse","Aktionsdichte","Aktionen"),
}
DEF=frozenset(("Ballgewinn","Ballverlust","Tackling gewonnen","Tackling verloren","Luftduell gewonnen","Luftduell verloren","Ball festgehalten","Ball abgewehrt","Ball zur Seite gelenkt"))
def point(v):
    return isinstance(v,(tuple,list)) and len(v)==2 and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<=1.25 for x in v)
def number(v):return type(v) in (int,float) and math.isfinite(v)
def rows(game,side,k):
    src=game.get("retained_crosses") if k=="crosses" else (game.get("retained_events") or {}).get(k)
    return (src or {}).get(side,())
def own_pass(r):return r.get("counted") is True
def progression(r):
    a,b=r.get("start"),r.get("end")
    return r.get("completed") is True and r.get("restart")=="Offenes Spiel" and point(a) and point(b) and b[1]-a[1]>=0.20-1e-8
def name(game,side,slot):
    if slot is None:return "Nicht zugeordnet"
    people=(game.get("event_players") or {}).get(side,{})
    p=people.get(str(slot),people.get(slot,{}))
    return p.get("name") or f"Slot {slot}"
def chains(game,side):
    from collections import defaultdict
    shots=defaultdict(list)
    for r in rows(game,side,"shots"):
        if r.get("event") is not None:shots[r["event"]].append(r)
    for k in ("passes","crosses"):
        for r in rows(game,side,k):
            link=r.get("shot")
            if not isinstance(link,dict) or link.get("event") is None:continue
            targets=shots.get(link["event"],())
            if len(targets)!=1:continue
            target=targets[0]
            if r.get("receiver") is None or r["receiver"]!=target.get("actor") or link.get("clock")!=target.get("clock"):continue
            if type(r.get("clock")) is not int or type(target.get("clock")) is not int or target["clock"]<r["clock"]:continue
            yield k,r,target
def projection(game,view,sides,phase,detail,period=(1,130),actor=None):
    if view=="Gegnerische Abschlüsse":sides=("other",)
    group={
       "Passwege":("passes",),"Flanken":("crosses",),"Schüsse":("shots",),
       "Gegnerische Abschlüsse":("shots",),"Passverbindungen":("passes",),
       "Aktionen":("actions",),"Ballverluste":("actions",),"Ballgewinne":("actions",),
       "Defensivaktionen":("actions",),"Standards":("passes","crosses"),
       "Aktionsdichte":("passes","crosses","shots","actions"),
       "Schussentstehung":("passes","crosses")
    }[view]
    def keep(k,r):
        if not point(r.get("start")):return False
        minute=r.get("minute")
        if not number(minute) or not period[0]<=minute<=period[1]:return False
        if k=="passes" and view!="Standards" and not own_pass(r):return False
        if k=="actions":
            if view=="Ballverluste":return r.get("type")=="Ballverlust"
            if view=="Ballgewinne":return r.get("type")=="Ballgewinn"
            if view=="Defensivaktionen" or (view=="Aktionsdichte" and phase=="Defensiv"):return r.get("type") in DEF
            if view=="Aktionsdichte" and phase=="Offensiv":return r.get("type")=="Dribbling"
        elif view=="Aktionsdichte" and phase=="Defensiv":return False
        if view=="Standards" and r.get("restart") not in ("Ecke","Einwurf","Freistoß"):return False
        if detail=="Angekommen":return r.get("completed") is True
        if detail=="Nicht angekommen":return r.get("completed") is False
        if detail=="Schlüsselpass":return r.get("key_pass") is True
        if detail=="Chancenmarker":return r.get("chance_marked") is True
        if detail=="Progressiv (LEO)":return progression(r)
        if detail=="Tore":return r.get("result")=="Tor"
        return True
    pairs=[]
    for s in sides:
        if actor is not None and actor[0]!=s:continue
        if view=="Schussentstehung":
            pairs.extend((s,k,r,t) for k,r,t in chains(game,s) if keep(k,r) and (actor is None or r.get("actor")==actor[1]))
        else:
            pairs.extend((s,k,r,None) for k in group for r in rows(game,s,k) if keep(k,r) and (actor is None or r.get("actor")==actor[1]))
    return pairs
def density(pairs,nx=16,ny=22):
    cells=Counter()
    for side,_,r,_ in pairs:
        x,y=r["start"]
        if -1<=x<=1 and -1<=y<=1:cells[side,min(nx-1,int((x+1)*nx/2)),min(ny-1,int((y+1)*ny/2))]+=1
    return cells
def connections(pairs):
    return Counter((s,r["actor"],r["receiver"]) for s,k,r,_ in pairs if r.get("completed") is True and r.get("actor") is not None and r.get("receiver") is not None and r["actor"]!=r["receiver"])
def cumulative(game,side):
    vals=[r for r in rows(game,side,"shots") if number(r.get("minute")) and number(r.get("xg")) and 0<=r["xg"]<=1]
    result=[];s=0
    for r in sorted(vals,key=lambda r:(r["minute"],r.get("clock",0))):
        s+=r["xg"];result.append((r["minute"],s))
    return result,len(vals),len(rows(game,side,"shots"))


"""Defensive pass diagnostics from aligned offline trajectories and player frames.

The distances are Studio definitions, not trained expected-pass or proofs of causation.
"""
from bisect import bisect_left
from collections import defaultdict,Counter
from math import hypot

ZONES=("links","Mitte","rechts")
DEPTH=("letztes Drittel","Mitteldrittel","Aufbaudrittel")
PRESSURE_RADIUS=3.0
LANE_RADIUS=1.8
MAX_TICK_GAP=4

def zone(xy):
    x,y=xy
    return min(2,int(x*3)),min(2,int(y*3))
def zone_name(key):
    x,y=key
    return DEPTH[y]+" · "+ZONES[x]

def lane_distance(p,a,b):
    vx=b[0]-a[0];vy=b[1]-a[1]
    d=vx*vx+vy*vy
    if d<25:return None
    t=((p[0]-a[0])*vx+(p[1]-a[1])*vy)/d
    return hypot(p[0]-a[0]-t*vx,p[1]-a[1]-t*vy) if .15<t<.85 else None

def build(record,team):
    width,length=record["size"]
    def meters(xy):return xy[0]*2*width,xy[1]*2*length
    by_tick=defaultdict(list)
    for f in record["frames"]:by_tick[f[0]].append(f)
    ticks=sorted(by_tick)
    other="away" if team=="home" else "home"
    result=[]
    for e in record["events"]:
        if not (e["team"]==team and 6<=e["type"]<=11 and not e["standard"] and e.get("start")):continue
        row=dict(e,zone=zone(e["start"]),near=None,lane=None,nearest_m=None,
                 pressure_source="Kein zeitnahes vollständiges Positionsbild",
                 length_m=None,minute=None)
        a=meters(e["start"]);b=meters(e["end"]) if e.get("end") else None
        if b:row["length_m"]=hypot(a[0]-b[0],a[1]-b[1])
        i=bisect_left(ticks,e["tick"])
        nearest=[ticks[j] for j in (i-1,i) if 0<=j<len(ticks)]
        if nearest:
            t=min(nearest,key=lambda v:abs(v-e["tick"]))
            if abs(t-e["tick"])<=MAX_TICK_GAP:
                f=by_tick[t]
                row["minute"]=f[0][1]//240+1
                defenders={p[4]:meters((1-p[6],1-p[7])) for p in f if p[3]==other}
                passer=next((p for p in f if p[3]==team and p[4]==e["player"]),None)
                consistent=passer and hypot((passer[6]-e["start"][0])*2*width,(passer[7]-e["start"][1])*2*length)<=6
                if len(defenders)>=7 and consistent:
                    dist=min(hypot(a[0]-p[0],a[1]-p[1]) for p in defenders.values())
                    row.update(near=dist<=PRESSURE_RADIUS,nearest_m=round(dist,1),
                               pressure_source=f"{len(defenders)} Gegner im zeitnahen Positionsbild")
                    if b:
                        ds=[v for p in defenders.values() if (v:=lane_distance(p,a,b)) is not None]
                        row["lane"]=bool(ds and min(ds)<=LANE_RADIUS)
        result.append(row)
    return result

def per_zone(rows):
    by=defaultdict(lambda:[0,0])
    for r in rows:
        a=by[r["zone"]]
        a[0]+=1;a[1]+=r["type"]!=7
    return dict(by)

def profile(rows,player=None):
    if player is not None:rows=[r for r in rows if r["player"]==player]
    labels=("Gegnernah (≤3 m)","Kein Gegner ≤3 m","Positionslage unbekannt")
    return {name:{"versuche":len(group),"fehlpässe":sum(r["type"]!=7 for r in group),
                  "spur_nah":sum(r["lane"] is True for r in group),"spur_belegt":sum(r["lane"] is not None for r in group)}
            for name,key in zip(labels,(True,False,None)) if (group:=[r for r in rows if r["near"] is key])}
def explain(rows):
    cases=[]
    for k,(n,f) in sorted(per_zone(rows).items(),key=lambda x:x[1][1],reverse=True):
        if n<12 or f<4:continue
        sample=[r for r in rows if r["zone"]==k]
        prof=profile(sample)
        close=prof.get("Gegnernah (≤3 m)",{})
        clear=prof.get("Kein Gegner ≤3 m",{})
        a,b=close.get("versuche",0),clear.get("versuche",0)
        if a>=6 and b>=6:
            qa=close["fehlpässe"]/a;qb=clear["fehlpässe"]/b
            if qa>=qb+.20:
                cases.append({"Zone":zone_name(k),"Beleg":f'{close["fehlpässe"]}/{a} Fehlpässe gegnernah, {clear["fehlpässe"]}/{b} ohne nahen Gegner.',
                             "Gegenprobe":"Gleiche Zone, Passlänge und Abnehmer vergleichen; mehrere Spieler betroffen spricht eher für eine strukturelle Prüfung.",
                             "Grenze":"Gegnernähe ist keine nachgewiesene Ursache. Passintention und Entscheidungsoptionen bleiben unbekannt."})
        if not cases:
            count=Counter(r["player"] for r in sample if r["type"]!=7)
            cases.append({"Zone":zone_name(k),"Beleg":f"{f}/{n} aufgezeichnete Pässe misslangen; verteilt über {len(count)} Passgeber.",
                         "Gegenprobe":"Fehlpässe im selben Drittel nach Richtung, Druck und Passlänge auftrennen.",
                         "Grenze":"Die Daten belegen noch nicht, ob Passweg, Ausführung oder die Entscheidung das Problem war."})
        if len(cases)>=3:break
    return cases


# No direct attribution from external aggregate tactic results.
def explain_with_research(rows):
    from research_classic_bridge46 import defensive_context
    return {"classic_explanation":explain(rows),"research":defensive_context()}


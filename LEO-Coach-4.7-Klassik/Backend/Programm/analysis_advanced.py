"""Reproducible, offline Data Center calculations; missing values stay unknown."""
from math import hypot, isfinite
from statistics import median

import analysis_derived as derived
import analysis_defense as defense
import analysis_record as spatial

PASS_TYPES = set(range(6,18))
COMPLETED = {7,12}
SHOTS = {1,2,3,4,5}
PASS_LENGTHS = ("Alle Distanzen","Kurz < 15 m","Mittel 15–<30 m","Lang ≥ 30 m","Endpunkt fehlt")
PASS_DIRECTIONS = ("Alle Richtungen","Zum Tor ≥ 5 m","Zurück ≥ 5 m","Quer / < 5 m","Endpunkt fehlt")
PASS_RESULTS = ("Alle Ergebnisse","Angekommen","Nicht angekommen")
ALL_SIDES = ("Alle Spielorte","Heim","Auswärts")


def known(x):
    return type(x) in (int,float) and isfinite(x) and x>=0


def mean(values):
    rows=[x for x in values if known(x)]
    return (sum(rows)/len(rows) if rows else None,len(rows))


def venue(games,where):
    lookup={"Heim":"home","Auswärts":"away"}
    return [g for g in games if g.get("own_side")==lookup[where]] if where in lookup else list(games)


def summary(games):
    n=len(games)
    results=[g for g in games if known(g.get("gf")) and known(g.get("ga"))]
    wins=sum(g["gf"]>g["ga"] for g in results)
    draws=sum(g["gf"]==g["ga"] for g in results)
    defeats=len(results)-wins-draws
    a=sum(g["gf"] for g in results); b=sum(g["ga"] for g in results)
    out={"Spiele":(n,n),"S/U/N":(f"{wins}/{draws}/{defeats}" if results else None,len(results)),
         "Tore":(a if results else None,len(results)),"Gegentore":(b if results else None,len(results)),
         "Tordifferenz":(a-b if results else None,len(results)),
         "Formpunkte pro Spiel":((3*wins+draws)/len(results) if results else None,len(results)),
         "Zu null":(sum(g["ga"]==0 for g in results) if results else None,len(results))}
    for label,side,key in (("xG pro Spiel","own","expected_goals"),("xGA pro Spiel","other","expected_goals"),
                            ("Ballbesitz %","own","possession_percent")):
        out[label]=mean((g.get(side) or {}).get(key) for g in games)
    pairs=[((g.get("own") or {}).get("expected_goals"),(g.get("other") or {}).get("expected_goals")) for g in games]
    pairs=[(x,y) for x,y in pairs if known(x) and known(y)]
    out["xG-Differenz pro Spiel"]=(sum(x-y for x,y in pairs)/len(pairs) if pairs else None,len(pairs))
    # A missing opponent report does not invalidate correctly stored own values.
    for label,numerator,denominator,mult in (("xG je Schuss","expected_goals","shots",1),
                                             ("Passquote %","passes_completed","passes_attempted",100)):
        known_own=[]
        for g in games:
            row=g.get("own") or {}
            x,y=row.get(numerator),row.get(denominator)
            if known(x) and known(y) and y>0 and (mult==1 or x<=y):known_own.append((x,y))
        out[label]=(mult*sum(x for x,_ in known_own)/sum(y for _,y in known_own) if known_own else None,len(known_own))
    return out


def comparison(a,b):
    one,two=summary(a),summary(b)
    rows=[]
    for label,(x,n) in one.items():
        y,m=two[label]
        delta=x-y if n and m and type(x) in (int,float) and type(y) in (int,float) else None
        rows.append((label,x,y,delta,n,m))
    return rows


def project(row,target,remaining_games=None,remaining_minutes=None):
    if type(target) is not int or not 1<=target<=999:
        raise ValueError("Torziel: ganze Zahl zwischen 1 und 999.")
    for raw,upper,label in ((remaining_games,199,"Restspiele"),(remaining_minutes,20000,"Restminuten")):
        if raw is not None and (type(raw) is not int or not 0<=raw<=upper):
            raise ValueError(f"{label}: ganze Zahl zwischen 0 und {upper}.")
    goals,minutes,xg,shots=(row.get(k) for k in ("goals","minutes","expected_goals","shots"))
    goals,minutes,xg,shots=(v if known(v) else None for v in (goals,minutes,xg,shots))
    left=max(0,target-goals) if goals is not None else None
    rate=90*goals/minutes if goals is not None and minutes else None
    return {"Torziel":target,"Ligatore":goals,"Ligaminuten":minutes,"Noch benötigte Tore":left,
            "Tore je 90":rate,"xG je 90":90*xg/minutes if xg is not None and minutes else None,
            "xG je Schuss":xg/shots if xg is not None and shots else None,
            "xG gesamt":xg,"Schüsse gesamt":shots,
            "Restspiele (Eingabe)":remaining_games,"Restminuten (Eingabe)":remaining_minutes,
            "Nötige Tore je Restspiel":left/remaining_games if left is not None and remaining_games else None,
            "Nötige Tore je 90 Restminuten":90*left/remaining_minutes if left is not None and remaining_minutes else None,
            "Lineare Hochrechnung bei gleicher Torquote":goals+rate*remaining_minutes/90 if rate is not None and
                     remaining_minutes is not None and minutes>=450 else None}


def pass_rows(record,team):
    width,length=(2*x for x in record["size"])
    context={(e["tick"],e["player"],e["type"],e["start"],e["end"]):e for e in defense.build(record,team)}
    rows=[]
    for e in record["events"]:
        if e["team"]!=team or e["type"] not in PASS_TYPES or e["standard"] or not e["start"]:continue
        point=e["end"]
        dx=(point[0]-e["start"][0])*width if point else None
        dy=(e["start"][1]-point[1])*length if point else None
        dist=hypot(dx,dy) if point else None
        length_group=(1 if dist<15 else 2 if dist<30 else 3) if dist is not None else 4
        direction=(1 if dy>=5 else 2 if dy<=-5 else 3) if dy is not None else 4
        observed=context.get((e["tick"],e["player"],e["type"],e["start"],e["end"]),{})
        rows.append(dict(e,complete=e["type"] in COMPLETED,length=dist,gain=dy,dist_group=length_group,
                         direction=direction,zone=defense.zone(e["start"]),near=observed.get("near"),
                         lane=observed.get("lane"),minute=observed.get("minute")))
    return rows


def select_passes(rows,*,sender=None,receiver=None,result=0,length=0,direction=0,zone=None):
    return [r for r in rows if (sender is None or r["player"]==sender)
            and (receiver is None or r["complete"] and r["receiver"]==receiver)
            and (not result or r["complete"]==(result==1)) and (not length or r["dist_group"]==length)
            and (not direction or r["direction"]==direction) and (zone is None or r["zone"]==zone)]


def pass_context(rows):
    n=len(rows)
    dist=[r["length"] for r in rows if r["length"] is not None]
    near=[r for r in rows if r["near"] is not None]
    return {"Gelesene offene Pässe":n,"Angekommen":sum(r["complete"] for r in rows),
            "Mit Endpunkt":len(dist),"Median gemessene Meter":round(median(dist),1) if dist else None,
            "Mit belastbarer Gegnernähe":len(near),"Gegnernah":sum(r["near"] is True for r in near) if near else None}


def source_matrix(games,season,record):
    paired=sum((g.get("own") is not None and g.get("other") is not None) for g in games)
    metrics=lambda key:sum(known((g.get("own") or {}).get(key)) for g in games)
    events=(record or {}).get("events",[])
    return [
     ("Mannschaft / Form","Gespeicherte Resultate und Teamberichte",f"{len(games)} Spiele · {paired} Paarberichte","Kein Liga-Rang ohne vollständige Tabelle."),
     ("Abschlussqualität","FM-xG und Schusszahl",f"{metrics('expected_goals')} Spiele mit eigenem xG · {metrics('shots')} mit Schüssen","Einzel-xG nur mit eigenem xG je Ereignis."),
     ("Spieler / Projekt 100","Spieler-ID und Saison-Ligawerte",f"{len(season)} Ligazeilen","Manuelle Restspiele/Minuten; keine garantierte Prognose."),
     ("Passanalyse","Aufgezeichnete Start- und Endpunkte",f"{sum(e['type'] in PASS_TYPES and bool(e['start']) for e in events)} Pässe mit Startpunkt","Weg und Ergebnis sind kein Beweis der Absicht."),
     ("Schusskarte","Aufgezeichnete Schusspositionen",f"{sum(e['type'] in SHOTS and bool(e['start']) for e in events)} Abschlüsse mit Startpunkt","Kein Post-Shot-xG ohne Schussplatzierung und Modell."),
     ("Heatmaps / Laufwege","Positionsbilder, kurze zusammenhängende Abschnitte",f"{(record or {}).get('frame_ticks',0)} Positionsbilder","Keine Vollstrecken oder Sprints aus Lücken interpolieren."),
     ("Gegnerdruck","Zeitnahe, ausreichend volle Positionsbilder","Nur je geprüftem Ereignis","Gegnernähe ist nicht Pressingintensität oder Ursache."),
     ("Symbiose / Pitch Control","Gemeinsame Einsatzzeit, vollständiges Tracking, Spielkontext","Nicht belastbar angeschlossen","Kein 0–100-Score und keine modellierte Fläche als FM-Fakt."),
     ("xPass / xT / VAEP / xPoints","Geeignetes, validiertes Modell und vollständige Eingaben","Nicht angeschlossen","Keine scheinexakten Annäherungen aus Team-Summen."),
     ("Zeit- und Ereignisketten","Durchgängige zeitlich zugeordnete Ballbesitz- und Ereignisfolgen","Nur einzelne statische Ereignisse","Keine Ursachenkette oder Auswechslung ohne Nachweis."),
    ]


def heat_compare(record,team,player=None):
    """Shares of retained positions per phase. Same raster, scale and orientation."""
    raw=[spatial.heat(record,team,player,ph) for ph in ("ip","oop")]
    counts=[sum(x.values()) for x in raw]
    maps=[{k:n/total for k,n in bins.items()} if total else {} for bins,total in zip(raw,counts)]
    delta=({k:maps[0].get(k,0)-maps[1].get(k,0) for k in set(maps[0])|set(maps[1])}
           if all(counts) else None)
    return maps,counts,delta


def shot_rows(record,team,player=None):
    width,length=(2*x for x in record["size"])
    rows=[]
    for e in record["events"]:
        if e["team"]!=team or e["type"] not in SHOTS or not e["start"] or (player is not None and e["player"]!=player):continue
        x,y=e["start"]
        meters=hypot((x-.5)*width,y*length)
        rows.append(dict(e,distance=meters,outcome=spatial.EVENT[e["type"]],zone=defense.zone(e["start"])))
    return rows


def _hull(points):
    pts=sorted(set(points))
    if len(pts)<3:return pts
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def side(order):
        out=[]
        for p in order:
            while len(out)>=2 and cross(out[-2],out[-1],p)<=0:out.pop()
            out.append(p)
        return out[:-1]
    return side(pts)+side(reversed(pts))


def shape(record,team,phase=None):
    """Geometry of retained on-pitch samples, not occupied/control probability."""
    width,length=(2*x for x in record["size"])
    ticks={}
    for tick,_,_,owner,uid,tag,x,y in record["frames"]:
        if owner==team and (phase is None or tag==phase):
            ticks.setdefault(tick,{})[uid]=(x,y)
    sizes=[];centres=[];pos={};areas=[]
    for dic in ticks.values():
        if len(dic)!=11:continue  # no inference for dismissals, partial samples or missing positions
        vertices=_hull(dic.values())
        area=abs(sum(x*v-u*y for (x,y),(u,v) in zip(vertices,vertices[1:]+vertices[:1])))*width*length/2
        xx,yy=zip(*dic.values())
        centres.append((sum(xx)/11,sum(yy)/11))
        sizes.append(((max(xx)-min(xx))*width,(max(yy)-min(yy))*length))
        areas.append(area)
        for uid,(x,y) in dic.items():
            sx,sy,n=pos.get(uid,(0,0,0));pos[uid]=(sx+x,sy+y,n+1)
    n=len(sizes)
    return {"Bilder geprüft":len(ticks),"Bilder mit 11 Positionen":n,
            "Median Breite (m)":median(x for x,_ in sizes) if n else None,
            "Median Tiefe (m)":median(y for _,y in sizes) if n else None,
            "Median Mannschaftshülle (m²)":median(areas) if n else None,
            "Schwerpunkt":(sum(x for x,_ in centres)/n,sum(y for _,y in centres)/n) if n else None,
            "Einzelpositionen":{uid:(x/k,y/k,k) for uid,(x,y,k) in pos.items()}}

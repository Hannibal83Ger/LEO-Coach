"""Static handoff for future telemetry modules. No network or active game access."""
import json
from collections import Counter,defaultdict
from math import isfinite
from datetime import date

SCHEMA="leo.fm27.match-recording.v1"
# Verified event meanings are from FMMatchLens; unlabelled types remain raw.
EVENT={1:"Tor",2:"Schuss vorbei",3:"Aluminium",4:"Schuss aufs Tor",5:"Schuss geblockt",
       6:"Pass nicht angekommen",7:"Pass angekommen",8:"Pass abgefangen",9:"Pass geblockt",
       10:"Pass nicht angekommen",11:"Pass nicht angekommen",12:"Flanke angekommen",13:"Flanke abgefangen",
       14:"Flanke geblockt",15:"Flanke nicht angekommen",16:"Flanke ins Aus",17:"Flanke nicht angekommen",
       18:"Gefoult",19:"Foul",20:"Gelb",21:"Rot",22:"Elfmeter-Ereignis",23:"Abseits",24:"Klärung",
       25:"Block",26:"Tackling gewonnen",27:"Tackling verloren",28:"Luftduell gewonnen",29:"Luftduell verloren",
       31:"Abfangen",34:"Dribbling gelungen",37:"Ball gehalten",38:"Ball abgewehrt",39:"Ball abgewehrt",
       45:"Wichtiges Tackling",49:"Eigentor",52:"Ballgewinn",53:"Ballverlust",54:"Ballkontakt"}
METRIC_KEYS={"xg","xa","goals","assists","shots","shotsOnTarget","passes","passesCompleted","progressivePasses",
             "finalThirdPasses","keyPasses","crosses","crossesCompleted","tacklesAttempted","tacklesWon","dribbles","sprints",
             "fouls","corners","distanceKm","rating","overallPhysicalCondition","matchSharpness"}
MAX=48*1024*1024

def val(x):
    return x if type(x) in (int,float) and isfinite(x) else None

def uid(x):
    return x if type(x) is int and 0<x<2**53 else None

def side(x):
    return x if x in ("home","away") else None

def position(x,y,w,l,direction,slack=False):
    x,y=val(x),val(y)
    if x is None or y is None:return None
    if abs(x)>w*(1.15 if slack else 1.01) or abs(y)>l*(1.15 if slack else 1.01):return None
    return (min(1,max(0,(direction*x/w+1)/2)),min(1,max(0,(1-direction*y/l)/2)))

def open_file(path,club):
    with open(path,"rb") as f:raw=f.read(MAX+1)
    if len(raw)>MAX:raise ValueError("Die Aufnahme ist größer als 48 MB. Bitte einen gefilterten Export verwenden.")
    return decode(json.loads(raw),club)

def decode(p,club):
    if not isinstance(p,dict) or p.get("schema")!=SCHEMA:raise ValueError("Kein abgeschlossener LEO-Aufzeichnungsexport (v1).")
    if p.get("complete") is not True:raise ValueError("Live- oder Teilstand wird nicht als abgeschlossene Aufnahme eingelesen.")
    meta=p.get("meta") or {}
    match=meta.get("matchId")
    if not isinstance(match,str) or not 1<=len(match)<=160:raise ValueError("Aufnahme ohne eindeutige Match-ID.")
    day=date.fromisoformat(meta.get("matchDate") or "").isoformat()
    owned=[k for k in ("home","away") if club and (meta.get(k) or {}).get("clubUid")==club]
    if len(owned)!=1:raise ValueError("Die Aufnahme gehört nicht eindeutig zum betreuten Verein.")
    w,l=val(meta.get("halfPitchWidth")),val(meta.get("halfPitchLength"))
    if w is None or l is None or not 20<=w<=48 or not 40<=l<=65:raise ValueError("Spielfeldgröße nicht plausibel.")
    frame_data=p.get("frames")
    event_data=p.get("events")
    if not isinstance(frame_data,dict) or not isinstance(event_data,dict) or any(t.get("matchId")!=match for t in (frame_data,event_data)):
        raise ValueError("Positions- und Ereignisdaten gehören nicht zur selben Partie.")
    frames=frame_data.get("frames")
    events=event_data.get("events")
    if not isinstance(frames,list) or len(frames)>1600 or not isinstance(events,list) or len(events)>30000:
        raise ValueError("Aufnahme überschreitet die Grenzen für Positionen oder Ereignisse.")
    names={}
    for q in (meta.get("players") or [])[:300]:
        if uid(q.get("playerId")) and side(q.get("team")):
            names[(q["team"],q["playerId"])]=str(q.get("displayName") or "Spieler ohne Namen")[:100]
    samples=[];stats={};seq=set();teamstats={};clock_by_tick={};conflicting_clock=set()
    for f in frames:
        if f.get("matchId")!=match:raise ValueError("Gemischte Partien in den Positionsdaten.")
        tick=f.get("tick");clock=f.get("displayTick");period=f.get("period")
        if type(tick) is not int or tick<0 or type(clock) is not int or clock<0 or period not in (1,2):continue
        if tick in seq:
            if clock_by_tick.get(tick)!=(clock,period):conflicting_clock.add(tick)
            continue
        seq.add(tick)
        clock_by_tick[tick]=(clock,period)
        for t in ("home","away"):
            record=f.get(t,{})
            if isinstance(record,dict) and (t not in teamstats or tick>teamstats[t]["tick"]):
                teamstats[t]={"tick":tick,"values":{k:x for k in METRIC_KEYS if (x:=val(record.get(k))) is not None}}
        for q in (f.get("players") or [])[:100]:
            team=side(q.get("team"));player=uid(q.get("playerId"))
            if not team or not player:continue
            if (team,player) not in stats or tick>stats[(team,player)]["tick"]:
                stats[(team,player)]={"tick":tick,"values":{k:x for k in METRIC_KEYS if (x:=val(q.get(k))) is not None}}
            if q.get("isOnPitch") is not True:continue
            sign=1 if (team=="home")!=(period==2) else -1
            if (xy:=position(q.get("x"),q.get("y"),w,l,sign)) is None:continue
            phase="ip" if f.get("possessionTeam")==team else "oop" if side(f.get("possessionTeam")) else None
            samples.append((tick,clock,period,team,player,phase,*xy))
    native={}
    for wrapper in events:
        q=wrapper.get("event") or {};team=side(q.get("team"));player=uid(q.get("playerId"))
        typ=q.get("eventType");fl=q.get("flags")
        index=wrapper.get("sequenceIndex",q.get("sequenceIndex"));rev=wrapper.get("revision",0);tick=q.get("tick")
        if (not team or not player or type(typ) is not int or not 0<=typ<=255 or type(fl) is not int
            or type(index) is not int or index<0 or type(rev) is not int or type(tick) is not int or tick<0):continue
        if index in native and native[index]["rev"]>=rev:continue
        # Same orientation as the FMMatchLens pass view: neutralize native direction,
        # then rotate the away side so both attack from the bottom up.
        reverse=bool(fl&0x100)
        sign=(-1 if (not reverse if team=="home" else reverse) else 1)*(1 if team=="home" else -1)
        points=q.get("trajectoryPoints") or []
        start=points[0] if points else {}
        end=points[-1] if len(points)>1 else {}
        xy=position(start.get("lateralPosition",q.get("lateralPosition")),start.get("longitudinalPosition",q.get("longitudinalPosition")),w,l,sign,True)
        to=position(end.get("lateralPosition"),end.get("longitudinalPosition"),w,l,sign,True)
        native[index]={"sequence":index,"rev":rev,"tick":tick,"type":typ,"team":team,"player":player,"receiver":uid(q.get("receiverPlayerId")),
                       "start":xy,"end":to,"standard":bool(fl&0x78),"keypass":6<=typ<=17 and bool(fl&2)}
    return {"match":match,"date":day,"own":owned[0],"size":(w,l),"names":names,"frames":sorted(samples),
            "events":sorted(native.values(),key=lambda x:(x["tick"],x["sequence"])),"frame_ticks":len(seq),"stats":stats,"teamstats":teamstats,
            "clock":[(t,c,p) for t,(c,p) in sorted(clock_by_tick.items()) if t not in conflicting_clock],
            "clock_conflicts":sorted(conflicting_clock),
            "home":str(meta["home"].get("name") or "Heim"),"away":str(meta["away"].get("name") or "Auswärts")}

def heat(record,team,player=None,phase=None):
    rows=[p for p in record["frames"] if p[3]==team and (player is None or p[4]==player) and (phase is None or p[5]==phase)]
    return Counter((min(13,int(p[6]*14)),min(19,int(p[7]*20))) for p in rows)

def connections(record,team,player=None):
    counts=Counter()
    for e in record["events"]:
        if e["team"]!=team or e["type"]!=7 or e["standard"] or not e["receiver"] or e["receiver"]==e["player"]:continue
        if player is not None and player not in (e["receiver"],e["player"]):continue
        counts[(e["player"],e["receiver"])]+=1
    return counts

def runs(record,team,player,minute=None):
    if player is None:return []
    picked=[p for p in record["frames"] if p[3]==team and p[4]==player and (minute is None or p[1]//240==minute)]
    return [(a[6:],b[6:]) for a,b in zip(picked,picked[1:]) if a[2]==b[2] and 0<b[0]-a[0]<=8
            and (a[6]-b[6])**2+(a[7]-b[7])**2<=.008]

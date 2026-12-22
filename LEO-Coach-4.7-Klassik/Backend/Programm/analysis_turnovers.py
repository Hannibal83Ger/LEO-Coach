"""Conservative event windows from a finished, local recording.

No possession reconstructions: a following action is an observation, not a cause.
"""
from bisect import bisect_left
from collections import Counter

import analysis_defense as defense
import analysis_record as spatial

TICKS_PER_SECOND=4
MINUTE=TICKS_PER_SECOND*60
WINDOWS=(3,5,10,15,30)
MAX_CLOCK_GAP=8
SAMPLE_SHOTS={1,2,3,4,5}
RESTARTS={18,19,20,21,22,23}
KINDS={"gain":52,"loss":53}


class Clock:
    def __init__(self,record):
        raw=record.get("clock")
        if raw is None:
            # Older in-memory fixtures may retain clock only with positions.
            raw=((f[0],f[1],f[2]) for f in record.get("frames",()))
        self.frames={}
        self.bad=set(record.get("clock_conflicts",()))
        for tick,display,period in raw:
            if tick in self.frames and self.frames[tick]!=(display,period):self.bad.add(tick)
            self.frames[tick]=(display,period)
        self.ticks=sorted(set(self.frames)|self.bad)

    def at(self,tick):
        if tick in self.bad:return None
        if tick in self.frames:return self.frames[tick]
        ix=bisect_left(self.ticks,tick)
        if ix==0 or ix==len(self.ticks):return None
        a,b=self.ticks[ix-1],self.ticks[ix]
        if a in self.bad or b in self.bad or b-a>MAX_CLOCK_GAP:return None
        left,right=self.frames[a],self.frames[b]
        if left[1]!=right[1] or right[0]-left[0]!=b-a:return None
        return left[0]+tick-a,left[1]

    def distance(self,t0,t1,a,b):
        if not a or not b or a[1]!=b[1] or t0>=t1:return None
        display_gap=b[0]-a[0]
        if display_gap<=0 or display_gap!=t1-t0:return None
        ia,ib=bisect_left(self.ticks,t0),bisect_left(self.ticks,t1)
        for t in self.ticks[ia:ib]:
            if t in self.bad or self.frames[t]!=(a[0]+t-t0,a[1]):return None
        return display_gap/TICKS_PER_SECOND


def time_label(clock):
    if clock is None:return "Zeit offen"
    seconds=clock[0]//TICKS_PER_SECOND
    return f"{seconds//60:02d}:{seconds%60:02d}"


def build(record,team,kind,seconds):
    if kind not in KINDS or seconds not in WINDOWS:raise ValueError("Unbekannte Ereignisauswahl.")
    if team not in ("home","away"):raise ValueError("Unbekannte Mannschaft.")
    other="away" if team=="home" else "home"
    side=team if kind=="gain" else other
    proof=Clock(record)
    events=sorted(record["events"],key=lambda e:(e["tick"],e.get("sequence",0)))
    clocks=[proof.at(e["tick"]) for e in events]
    reports=[]
    for i,anchor in enumerate(events):
        if anchor["team"]!=team or anchor["type"]!=KINDS[kind] or anchor["standard"]:continue
        start=clocks[i]
        outcome={"shot":None,"goal":None,"next_turn":None}
        follow=[]
        stop="Ende der gespeicherten Daten"
        observed_window=False
        for j in range(i+1,min(i+41,len(events))):
            e=events[j]
            t=e["tick"]
            # Even without a traceable clock, never display a chain through a known restart or half boundary.
            if start and clocks[j] and start[1]!=clocks[j][1]:
                stop="Halbzeitgrenze";break
            if t-anchor["tick"]>seconds*TICKS_PER_SECOND:
                observed_window=proof.distance(anchor["tick"],t,start,clocks[j]) is not None
                stop="Suchfenster erreicht (Abdeckung nicht garantiert)";break
            dt=proof.distance(anchor["tick"],t,start,clocks[j])
            if e["standard"] or e["type"] in RESTARTS:
                stop="Gespeicherte Unterbrechung";break
            follow.append((e,dt))
            if dt is not None and dt<=seconds:
                if e["team"]==side and e["type"] in SAMPLE_SHOTS and outcome["shot"] is None:outcome["shot"]=dt
                if e["team"]==side and e["type"]==1:outcome["goal"]=dt
                if kind=="loss" and e["team"]==team and e["type"]==52:outcome["next_turn"]=dt
                if kind=="gain" and e["team"]==team and e["type"]==53:outcome["next_turn"]=dt
            if dt is None and (start is not None and clocks[j] is not None and t!=anchor["tick"]):
                stop="Nicht durchgängig belegte Uhr";break
            if e["type"] in (52,53,1,49):
                stop="Nächster Ballwechsel oder Tor";break
        else:
            if i+41<len(events):stop="Ausschnitt auf 40 Folgeereignisse begrenzt"
        zone=defense.zone(anchor["start"]) if anchor["start"] else None
        earlier=[]
        for j in range(i-1,max(-1,i-9),-1):
            e=events[j]
            if anchor["tick"]-e["tick"]>seconds*TICKS_PER_SECOND:break
            if e["standard"] or e["type"] in RESTARTS or (start and clocks[j] and start[1]!=clocks[j][1]):break
            dt=proof.distance(e["tick"],anchor["tick"],clocks[j],start)
            if dt is None and start is not None and clocks[j] is not None and e["tick"]!=anchor["tick"]:break
            earlier.append((e,-dt if dt is not None else None))
        reports.append({"event":anchor,"zone":zone,"clock":start,"before":list(reversed(earlier)),
                        "after":follow,"outcome":outcome,"stop":stop,"reached":observed_window,"kind":kind})
    return reports


def brief(rows):
    return {"Gelesene Ballwechsel":len(rows),
            "Mit zuordenbarer Uhr":sum(r["clock"] is not None for r in rows),
            "Zonenzählung":dict(Counter(defense.zone_name(r["zone"]) for r in rows if r["zone"] is not None)),
            "Mit belegtem Folgeabschluss":sum(r["outcome"]["shot"] is not None for r in rows),
            "Mit belegtem Folgetor":sum(r["outcome"]["goal"] is not None for r in rows),
            "Mit belegtem erneutem Wechsel":sum(r["outcome"]["next_turn"] is not None for r in rows)}


def description(record,e):
    return {"Team":record["home"] if e["team"]=="home" else record["away"],
            "Spieler":record["names"].get((e["team"],e["player"]),str(e["player"])),
            "Aktion":spatial.EVENT.get(e["type"],f'Ereigniscode {e["type"]}')}

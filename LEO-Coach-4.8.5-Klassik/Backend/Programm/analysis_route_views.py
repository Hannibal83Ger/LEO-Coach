"""Source-labelled plot helpers for large saved-game maps and archive tracking."""
from collections import defaultdict
from math import hypot

import zipper_theme as z
from fm_map_hover import get as hover


def point(p):
    from analysis_match_cards import point as measured
    return measured(p)


def badges(c, points, picked, choose, *, archive=False):
    """Clickable shirts are labels at measured positions, not inferred starters."""
    from analysis_view import pitch
    from analysis_save_maps import coords
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50 or not points:
        return
    prior=set(c.find_all())
    xy,_,_=pitch(c,w,h,studio=True)
    if prior:
        for item in set(c.find_all())-prior:c.delete(item)
    t=hover(c);hints=dict(t.items)
    for key,p in points.items():
        px,py=p["xy"]
        # The archive renderer keeps the same original axes as Tracking.
        x,y=xy((1+px)/2,(1+py)/2) if archive else coords((px,py),xy)
        size=13
        path=[(-.54,-.74),(-1,-.38),(-.83,.03),(-.58,-.06),(-.58,.74),(.58,.74),(.58,-.06),(.83,.03),(1,-.38),(.54,-.74),(.27,-.82),(0,-.52),(-.27,-.82)]
        color=z.NEUTRAL if key==picked else z.TEAL
        b=c.create_polygon(*[v for a,q in path for v in (x+a*size,y+q*size)],
                           fill=z.SIDE,outline=color,width=3 if key==picked else 1,
                           activeoutline=z.INK,tags=("map-player-badge",))
        n=c.create_text(x,y+1,text=str(p.get("shirt") or p.get("position") or "•"),fill=color,
                        font=("Segoe UI",8,"bold"),tags=("map-player-badge",))
        sentence=(p["name"]+" · "+("letzter gemessener Archivpunkt" if archive else
                  "belegte Matchposition der Startelf (Positionsgruppe)" if p.get("historical") else "Ø bestätigter Aktionsort")
                  +("\nAnklicken: nur Spielbericht, keine belegte Ereignisverknüpfung" if isinstance(key,tuple) and key[0]=="uid" else
                    "\nAnklicken: Spielszenen für diesen Spieler"))
        for item in (b,n):
            c.tag_bind(item,"<Button-1>",lambda _,ident=key:choose(ident))
            hints[item]=sentence
    t.set(t.summary,hints)


def saved_markers(game,side):
    from analysis_save_maps import rows_for, slot, label
    people=(game.get("event_players") or {}).get(side,{})
    by=defaultdict(list)
    for _,r in rows_for(game,side):
        if slot(r.get("actor")) and point(r.get("start")):
            by[r["actor"]].append(r["start"])
    return {i:{"xy":tuple(sum(p[d] for p in raw)/len(raw) for d in (0,1)),
               "name":label(people,i),"shirt":(people.get(str(i)) or people.get(i) or {}).get("shirtNumber"),
               "position":(people.get(str(i)) or people.get(i) or {}).get("match_position")}
            for i,raw in by.items()}


# Display bins for actual Matchposition groups, not measured starting coordinates.
START_GROUPS={"TW":(.5,.91),"RV":(.84,.72),"IV":(.5,.72),"LV":(.16,.72),"RS":(.89,.59),"LS":(.11,.59),
              "DM":(.5,.53),"RM":(.85,.44),"LM":(.15,.44),"ZM":(.5,.43),"RA":(.83,.27),"LA":(.17,.27),"OM":(.5,.27),"ST":(.5,.12)}

def field_markers(game,side):
    """Use a fully confirmed same-match XI, else clearly identified mean action origins."""
    from analysis_save_maps import slot
    starters=[p for p in game.get("players",()) if p.get("side")==side and p.get("match_starter") is True]
    if (len(starters)!=11 or None in {p.get("id") for p in starters}
        or len({str(p["id"]) for p in starters})!=11 or any(p.get("match_position") not in START_GROUPS for p in starters)):
        return saved_markers(game,side),False
    by_id=defaultdict(list)
    for k,row in ((game.get("event_players") or {}).get(side,{}) or {}).items():
        try:n=int(k)
        except (ValueError,TypeError):continue
        if slot(n) and row.get("id") is not None:by_id[str(row["id"])].append((n,row))
    groups=defaultdict(list)
    for p in starters:groups[p["match_position"]].append(p)
    points={}
    for pos,members in groups.items():
        x,y=START_GROUPS[pos]
        for j,p in enumerate(sorted(members,key=lambda q:(q.get("name") or "",str(q["id"])))):
            found=by_id.get(str(p["id"]),[])
            k,row=found[0] if len(found)==1 else (("uid",str(p["id"])),{})
            xs=min(.96,max(.04,x+(j-(len(members)-1)/2)*.16))
            points[k]={"xy":(2*xs-1,1-2*y),"name":p.get("name") or row.get("name") or f"Spieler {p['id']}",
                       "position":pos,"shirt":row.get("shirtNumber"),"historical":True}
    return points,True


def capture_players(capture,side):
    if not capture:
        return {}
    oside=capture.get("own")
    if oside not in ("home","away"):
        return {}
    native=oside if side=="own" else ("away" if oside=="home" else "home")
    return {("track",p["uid"]):p for p in capture.get("players",())
            if type(p.get("uid")) is int and p["uid"]>0 and p.get("side")==native and p.get("routes")}


def segments(p,phase=None):
    rows=[]
    for r in p.get("routes",()):
        if not isinstance(r,(tuple,list)) or len(r)!=8:
            continue
        a,b,period,own,x,y,x1,y1=r
        if (type(a) is int and type(b) is int and b-a==4 and type(period) is int
            and own in ("MB","OB","unknown") and (phase is None or own==phase)
            and point((x,y)) and point((x1,y1)) and max(abs(x),abs(y),abs(x1),abs(y1))<=1):
            rows.append(r)
    return rows


def tracking(c, players, picked, choose, *, phase=None, part=0):
    from analysis_view import pitch
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:
        return 0,0
    xy,_,_=pitch(c,w,h,studio=True)
    src=segments(players.get(picked,{}),phase)
    # First to last of four chronological route portions; no join across dropped data.
    total=len(src)
    if 1<=part<=4:
        start=(part-1)*total//4;end=part*total//4
        src=src[start:end]
    count=len(src)
    stride=max(1,(count+499)//500)
    for a,b,_,style,x,y,x1,y1 in src[::stride]:
        c.create_line(*xy((x+1)/2,(y+1)/2),*xy((x1+1)/2,(y1+1)/2),width=2,
                      fill={"MB":z.TEAL,"OB":z.OPPONENT}.get(style,z.MUTED),tags=("map-real-run",))
    points={}
    for k,p in players.items():
        history=segments(p)
        if not history:
            continue
        last=history[-1]
        points[k]={"xy":last[-2:],"name":p.get("name") or f"Spieler {k[1]}",
                   "shirt":p.get("shirtNumber"),"position":p.get("position")}
    if not count:
        c.create_text(w/2,h/2,text="Spielertrikot wählen" if points and picked is None else "Keine gemessenen Segmente in dieser Auswahl",
                      fill=z.MUTED,justify="center",tags=("map-run-empty",))
    badges(c,points,picked,choose,archive=True)
    return total,count


def event_trace(c, game, side, picked, choose):
    """Show isolated observed action locations; absolutely no inferred route."""
    from analysis_view import pitch
    from analysis_save_maps import coords,rows_for
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:
        return 0
    xy,_,_=pitch(c,w,h,studio=True)
    rows=[(k,r) for k,r in rows_for(game,side,actor=picked) if point(r.get("start"))]
    stride=max(1,(len(rows)+699)//700)
    for typ,r in rows[::stride]:
        x,y=coords(r["start"],xy)
        color=z.NEUTRAL if typ=="Schüsse" else z.TEAL if typ=="Pässe" else z.OPPONENT
        c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline=z.SIDE,tags=("map-action-only",))
    if not rows:
        c.create_text(w/2,h/2,text="Keine belegten Aktionsorte für diese Auswahl",fill=z.MUTED,width=max(80,w-24))
    t.set("Nur gespeicherte Aktionsorte, kein Laufweg.")
    badges(c,field_markers(game,side)[0],picked,choose)
    return len(rows)


def goal_rows(game, side, player=None):
    from analysis_save_maps import rows_for
    from analysis_action_sheets import errors_to_goals
    from data_center_model import scene
    rival="other" if side=="own" else "own"
    errors=defaultdict(list)
    for picked in (side,rival):
        attacking="other" if picked=="own" else "own"
        for error,goal in errors_to_goals(game,picked)[0]:
            errors[(attacking,goal.get("event"))].append(error)
    out=[]
    for attack in (side,rival):
        for _,shot in rows_for(game,attack,"Schüsse"):
            if shot.get("result")!="Tor":
                continue
            relation=scene(game,attack,shot)
            chain=relation["chain"]
            faults=errors[(attack,shot.get("event"))]
            if player is not None:
                if attack==side and shot.get("actor")!=player and not any(
                   player in (r.get("actor"),r.get("receiver")) for r in chain):
                    continue
                if attack!=side and not any(e.get("actor")==player for e in faults):
                    continue
            out.append({"side":attack,"shot":shot,"chain":chain,"errors":faults,
                        "assist":relation["assist"]})
    return sorted(out,key=lambda a:tuple(a["shot"].get(k) or 0 for k in ("minute","second","clock")))


def goals(c, rows, side, selected, choose):
    from analysis_view import pitch,num
    from analysis_save_maps import coords
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:
        return
    xy,_,_=pitch(c,w,h,studio=True);hints={}
    def screen(pt, team):
        return coords(pt if team==side else (-pt[0],-pt[1]),xy)
    if selected is not None:
        for i,r in enumerate(selected["chain"],1):
            a,b=r.get("start"),r.get("end")
            if point(a) and point(b):
                x,y=screen(a,selected["side"]);u,v=screen(b,selected["side"])
                line=c.create_line(x,y,u,v,fill=z.TEAL,width=2,arrow="last",tags=("map-goal-supply",))
                hints[line]=f"{i}. belegtes Zuspiel · XY-Endpunkte"
        other="other" if selected["side"]=="own" else "own"
        for error in selected["errors"]:
            if point(error.get("start")):
                x,y=screen(error["start"],other)
                item=c.create_rectangle(x-6,y-6,x+6,y+6,outline=z.OPPONENT,width=2,tags=("map-goal-error",))
                hints[item]="Nativ verknüpfter Fehler · keine rekonstruierte Laufspur."
    visible=0
    for i,r in enumerate(rows):
        shot=r["shot"];pt=shot.get("start")
        if not point(pt):continue
        visible+=1
        x,y=screen(pt,r["side"]);radius=10 if r is selected else 6
        color=z.NEUTRAL if r["side"]==side else z.OPPONENT
        k=c.create_oval(x-radius,y-radius,x+radius,y+radius,fill=color,outline=z.DARK,
                         width=2,activefill=z.INK,tags=("map-goal-event",))
        hints[k]=f'{shot.get("minute","—")}′ · '+("Tor" if r["side"]==side else "Gegentor")+f' · {num(shot.get("xg"),3)} xG'
        c.tag_bind(k,"<Button-1>",lambda _,key=i:choose(key))
    if not visible:
        c.create_text(w/2,h/2,text="Keine belegten Torpositionen · kein Torort aus dem Ergebnis abgeleitet.",fill=z.MUTED,width=max(80,w-24))
    t.set("Gold = Tor, Rosa = Gegentor. Nur belegte Zuspiele des ausgewählten Tors sind als Pfeile sichtbar.",hints)


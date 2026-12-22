"""Readable saved-match views built from identified event endpoints, not inferred lineups."""
from collections import Counter, defaultdict
from math import hypot

import zipper_theme as z
from fm_map_hover import get as hover


def slot(value):
    return type(value) is int and 0<=value<255


def rows_for(game, side, category=None, actor=None):
    g=game or {}
    event=g.get("retained_events") or {}
    groups={"Pässe":event.get("passes"),"Schüsse":event.get("shots"),
            "Andere Aktionen":event.get("actions"),"Flanken":g.get("retained_crosses")}
    return [(r["type"] if category=="Ballwechsel" else kind,r)
            for kind,group in groups.items() if not category or category==kind or category=="Ballwechsel" and kind=="Andere Aktionen"
            for r in (group or {}).get(side,()) if (actor is None or r.get("actor")==actor)
            and (category!="Ballwechsel" or r.get("type") in ("Ballgewinn","Ballverlust"))]


def label(people, n):
    return (people.get(str(n)) or people.get(n) or {}).get("name") or f"Slot {n+1}"


def participants(game, side):
    """Match roster + observed event slots. Do not equate roster IDs with slots."""
    people=(game.get("event_players") or {}).get(side,{})
    known={}
    for k,row in people.items():
        try:n=int(k)
        except (ValueError,TypeError):continue
        if slot(n):known[n]=row
    observed={r.get("actor") for _,r in rows_for(game,side)}
    observed.update(r.get("receiver") for _,r in rows_for(game,side,"Pässe"))
    roster={}
    for row in game.get("players",()):
        if row.get("side")!=side or row.get("id") is None or not row.get("name"):continue
        uid=str(row["id"])
        if uid not in roster:roster[uid]=row
    linked={str(v["id"]) for v in known.values() if v.get("id") is not None}
    result={}
    for n in set(known)|{a for a in observed if slot(a)}:
        v=known.get(n,{})
        uid=str(v["id"]) if v.get("id") is not None else None
        match=roster.get(uid)
        who=v.get("name") or (match or {}).get("name") or f"Slot {n+1} · Name offen"
        result[n]=(who,match)
    for uid,row in roster.items():
        if uid not in linked:result[("uid",uid)]=(row["name"]+" · nur Spielbericht",row)
    return dict(sorted(result.items(),key=lambda item:(not isinstance(item[0],int),
                        item[1][0].startswith("Slot "),item[1][0].casefold(),str(item[0]))))


def pass_counts(rows):
    passes=[r for r in rows if r.get("counted") is True]
    arrived=sum(r.get("completed") is True for r in passes)
    failed=sum(r.get("completed") is False for r in passes)
    return len(passes),arrived,len(passes)-arrived-failed


def ratio_text(attempted,arrived,unknown=0):
    if attempted is None or arrived is None or unknown or attempted<=0 or not 0<=arrived<=attempted:
        return "—"
    return (f"{100*arrived/attempted:.1f}".replace(".",",")+" %")


def pass_text(rows):
    n,yes,unknown=pass_counts(rows)
    return f"Versuche: {n} · Angekommen: {yes} · Quote: {ratio_text(n,yes,unknown)}"+(
           f" · Ergebnis bei {unknown} offen" if unknown else "")


def report_pass_text(row):
    if not row:return None
    n,yes=row.get("passes_attempted"),row.get("passes_completed")
    if type(n) is not int and type(yes) is not int:return None
    if type(n) is not int:n=None
    if type(yes) is not int:yes=None
    return f"FM-Spielbericht gesamt: {n if n is not None else '—'} versucht · {yes if yes is not None else '—'} angekommen · {ratio_text(n,yes)}"

def network(rows, people):
    """Mean origins/receiving points of verified completed directed passes."""
    from analysis_match_cards import point
    samples=defaultdict(list)
    connections=defaultdict(list)
    attempted=defaultdict(list)
    outgoing=defaultdict(list)
    for r in rows:
        a,b=r.get("actor"),r.get("receiver")
        if r.get("counted") is True and slot(a):
            outgoing[a].append(r)
            if slot(b) and a!=b:attempted[a,b].append(r)
        if (r.get("counted") is not True or r.get("completed") is not True or
                not slot(a) or not slot(b) or a==b or not point(r.get("start")) or not point(r.get("end"))):
            continue
        samples[a].append(r["start"]);samples[b].append(r["end"])
        connections[a,b].append(r)
    players={}
    for n,pts in samples.items():
        person=people.get(str(n)) or people.get(n) or {}
        nr=person.get("shirtNumber")
        players[n]={"xy":tuple(sum(p[i] for p in pts)/len(pts) for i in (0,1)),
                    "name":label(people,n),"count":len(pts),"verified":bool(person.get("name")),
                    "position":person.get("match_position") or person.get("position"),
                    "shirt":nr if type(nr) is int and nr>0 else None}
    ranked=sorted(connections.items(),key=lambda item:(-len(item[1]),item[0]))
    return {"players":players,"links":ranked,"total":sum(len(r) for r in connections.values()),
            "named":sum(v["verified"] for v in players.values()),"attempted":attempted,"outgoing":outgoing}


def zone_id(pt):
    from analysis_match_cards import point
    if not point(pt):return None
    x,y=pt
    return (min(2,int((x+1)*1.5)),min(2,int((1-y)*1.5)))


def zone_name(zone):
    x,y=zone
    return f'{("Angriff","Mittelfeld","Aufbau")[y]} · {("links","Mitte","rechts")[x]}'


def zone_flows(rows):
    groups=defaultdict(list)
    local=[]
    for r in rows:
        a,b=zone_id(r.get("start")),zone_id(r.get("end"))
        if a is None or b is None:continue
        if a==b:
            local.append(r)
        else:
            groups[a,b].append(r)
    return sorted(groups.items(),key=lambda item:(-len(item[1]),item[0])),local


def action_zones(game, side, category=None, actor=None):
    groups=defaultdict(list)
    for kind,row in rows_for(game,side,category,actor):
        key=zone_id(row.get("start"))
        if key is not None:groups[key].append((kind,row))
    return groups


def coords(pt, xy):
    return xy((pt[0]+1)/2,(1-pt[1])/2)


def blank(c, text):
    c.delete("all")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:return
    c.create_text(w/2,h/2,text=text,width=max(80,w-24),fill=z.MUTED,justify="center")


def render_network(c, net, *, player=None, clicked=None, clicked_player=None, maximum=8):
    from analysis_view import pitch
    c.delete("all")
    t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<58:return
    if not net["players"]:
        blank(c,"Kein belegtes Passnetz");return
    xy,_,_=pitch(c,w,h,studio=True)
    links=[e for e in net["links"] if player is None or player in e[0]]
    shown=links[:maximum]
    peak=max((len(rows) for _,rows in shown),default=1)
    hints={}
    compact=h<270
    bend=5 if compact else 10
    for (a,b),rows in reversed(shown):
        left,right=net["players"][a],net["players"][b]
        x0,y0=coords(left["xy"],xy);x1,y1=coords(right["xy"],xy)
        dx,dy=x1-x0,y1-y0
        length=hypot(dx,dy)
        padding=min(13 if not compact else 6,length*.25)
        if length<3:continue
        ux,uy=dx/length,dy/length
        sx,sy=x0+ux*padding,y0+uy*padding
        ex,ey=x1-ux*padding,y1-uy*padding
        mx,my=(sx+ex)/2-uy*bend,(sy+ey)/2+ux*bend
        width=1.5+(1.6 if compact else 4)*(len(rows)/peak)**.55
        k=c.create_line(sx,sy,mx,my,ex,ey,smooth=True,width=width,fill="#58c9b0",activefill=z.INK,
                        arrow="last",arrowshape=(7,9,3) if compact else (11,14,5),capstyle="round",
                        tags=("save-pass-link",))
        attempts=net.get("attempted",{}).get((a,b),rows)
        hints[k]=f'{left["name"]} → {right["name"]}\n{pass_text(attempts)}\nNur Versuche mit belegtem Empfänger.'
        if clicked:
            c.tag_bind(k,"<Button-1>",lambda _,r=attempts,l=hints[k]:clicked(l,r))
    for n,p in sorted(net["players"].items(),key=lambda item:item[1]["count"]):
        x,y=coords(p["xy"],xy);r=5 if compact else 10
        color=z.TEAL if p["verified"] else z.MUTED
        ring=c.create_oval(x-r,y-r,x+r,y+r,fill=z.SIDE,outline=color,width=2 if not compact else 1,
                           tags=("save-pass-player",))
        initial=p["name"].split()[-1]
        name=(initial[:13] if p["verified"] else f"S{n+1}")
        if p["position"] and not compact:
            name+=" · "+p["position"]
        badge=c.create_text(x,y,text=str(p["shirt"]) if p["shirt"] is not None else "",
                            fill=z.INK,font=("Segoe UI",8,"bold"),tags=("save-pass-shirt",))
        txt=c.create_text(x+r+3,y,anchor="w",text=name,fill=z.INK,font=("Segoe UI",8 if compact else 10,"bold"),
                          tags=("save-pass-player-label",)) if h>=165 else None
        for ident in (i for i in (ring,txt,badge) if i is not None):
            hints[ident]=f'{p["name"]} · {p["position"] or "Position offen"} · '+(f'Nr. {p["shirt"]}' if p["shirt"] else "Nr. nicht belegt")+f'\n{p["count"]} beteiligte Passpunkte · Ø Passorte, keine Startposition'
            hints[ident]+="\n"+pass_text(net.get("outgoing",{}).get(n,[]))+" ausgehend"
            if clicked_player:
                c.tag_bind(ident,"<Button-1>",lambda _,value=n:clicked_player(value))
    t.set(f'{len(shown)} von {len(links)} Verbindungen · Ø Passorte, keine Startformation',hints)


def render_zones(c, groups, *, clicked=None):
    from analysis_view import pitch
    c.delete("all")
    t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:return
    xy,_,_=pitch(c,w,h,studio=True)
    if not groups:
        c.create_text(w/2,h/2,text="Keine belegten Aktionsorte",fill=z.MUTED);return
    peak=max(len(v) for v in groups.values())
    hints={}
    for (x,y),rows in sorted(groups.items()):
        n=len(rows);q=(n/peak)**.6
        fill=f"#{int(18+33*q):02x}{int(57+113*q):02x}{int(59+100*q):02x}"
        k=c.create_rectangle(*xy(x/3,y/3),*xy((x+1)/3,(y+1)/3),fill=fill,outline="#8ba99b",
                             stipple="gray50",tags=("match-action-cell",))
        text=c.create_text(*xy((x+.5)/3,(y+.5)/3),text=str(n),fill=z.INK,font=("Segoe UI",10,"bold"),
                           tags=("match-zone-count",))
        detail=" · ".join(f"{kind}: {count}" for kind,count in Counter(kind for kind,_ in rows).most_common())
        for item in (k,text):
            hints[item]=zone_name((x,y))+"\n"+detail
            if clicked: c.tag_bind(item,"<Button-1>",lambda _,key=(x,y),items=rows:clicked(zone_name(key),items))
    t.set(f"{sum(len(v) for v in groups.values())} belegte Aktionen · keine Lauf-Heatmap",hints)


def render_flows(c, rows, clicked=None, maximum=8):
    from analysis_view import pitch
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<60:return
    xy,_,_=pitch(c,w,h,studio=True)
    links,local=zone_flows(rows)
    hints={}
    for (a,b),items in reversed(links[:maximum]):
        x0,y0=xy((a[0]+.5)/3,(a[1]+.5)/3);x1,y1=xy((b[0]+.5)/3,(b[1]+.5)/3)
        dx,dy=x1-x0,y1-y0;l=hypot(dx,dy)
        ux,uy=dx/l,dy/l
        k=c.create_line(x0+ux*8,y0+uy*8,(x0+x1)/2-uy*12,(y0+y1)/2+ux*12,x1-ux*8,y1-uy*8,
                        smooth=True,width=2+5*(len(items)/len(links[0][1])),fill=z.BLUE,arrow="last",
                        arrowshape=(11,13,5),activefill=z.INK,tags=("save-zone-flow",))
        info=f'{zone_name(a)} → {zone_name(b)}\n{pass_text(items)}'
        hints[k]=info
        if clicked:c.tag_bind(k,"<Button-1>",lambda _,i=info,r=items:clicked(i,r))
    t.set(f'{min(maximum,len(links))} Hauptwege · {len(local)} Pässe innerhalb derselben Zone',hints)
    if not links:
        c.create_text(w/2,h/2,text="Keine zonenübergreifenden Pässe",fill=z.MUTED)


def render_lineup(c, records, clicked=None):
    """Render the stored match-position groups, not a with/without-ball shape."""
    from analysis_view import pitch
    c.delete("all")
    starters=[p for p in records if p.get("match_starter") is True]
    if len(starters)!=11 or len({p.get("id") for p in starters})!=11:
        blank(c,f"{len(starters)}/11 belegte Starter · keine vollständige Aufstellung")
        return
    anchors={"TW":(.5,.91),"RV":(.84,.72),"IV":(.5,.72),"LV":(.16,.72),
             "RS":(.89,.59),"LS":(.11,.59),"DM":(.5,.53),"RM":(.85,.44),"LM":(.15,.44),"ZM":(.5,.43),
             "RA":(.83,.27),"LA":(.17,.27),"OM":(.5,.27),"ST":(.5,.12)}
    if any(p.get("match_position") not in anchors for p in starters):
        blank(c,"Startelf erkannt, aber nicht alle Matchpositionen sind lesbar.")
        return
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:return
    xy,_,_=pitch(c,w,h,studio=True)
    by=defaultdict(list)
    for p in starters:by[p["match_position"]].append(p)
    tips={}
    for pos,group in by.items():
        x,y=anchors[pos]
        for j,p in enumerate(sorted(group,key=lambda p:(p.get("name") or "",p["id"]))):
            sx,sy=xy(min(.96,max(.04,x+(j-(len(group)-1)/2)*.16)),y)
            circle=c.create_oval(sx-11,sy-11,sx+11,sy+11,fill=z.SIDE,outline=z.TEAL,width=2,tags=("stored-starter",))
            txt=c.create_text(sx,sy,text=pos,fill=z.INK,font=("Segoe UI",8,"bold"),tags=("stored-starter",))
            nm=c.create_text(sx,sy+15,anchor="n",text=(p.get("name") or "—").split()[-1],fill=z.INK,font=("Segoe UI",8))
            for last in (circle,txt,nm):
                tips[last]=f'{p["name"]} · {pos}\nGespeicherte Matchposition, keine MB-/OB-Formation.'
                if clicked:c.tag_bind(last,"<Button-1>",lambda _,uid=p["id"]:clicked(uid))
    hover(c).set("Positionsgruppen aus ursprünglichem Spielbericht; keine erfasste Spielerkette",tips)


def render_cross_routes(c, rows, clicked=None):
    """Aggregated cross corridors; endpoint is not a measured flight path."""
    from analysis_view import pitch, num
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<60:return
    xy,_,_=pitch(c,w,h,studio=True)
    links,local=zone_flows(rows)
    ranked=sorted(links,key=lambda pair:(-sum(bool(r.get("contact") and r["contact"].get("shot")) for r in pair[1]),
                                       -len(pair[1]),pair[0]))[:7]
    top=max((len(v) for _,v in ranked),default=1)
    hints={}
    for (a,b),items in reversed(ranked):
        n=len(items);good=sum(r.get("completed") is True for r in items)
        shots=[r["contact"]["shot"] for r in items if r.get("contact") and r["contact"].get("shot")]
        xgs=[s.get("xg") for s in shots if s.get("xg") is not None]
        x0,y0=xy((a[0]+.5)/3,(a[1]+.5)/3);x1,y1=xy((b[0]+.5)/3,(b[1]+.5)/3)
        color=z.NEUTRAL if shots else z.TEAL if good else z.OPPONENT
        k=c.create_line(x0,y0,(x0+x1)/2+12,(y0+y1)/2-12,x1,y1,smooth=True,width=2+5*n/top,
                        fill=color,activefill=z.INK,arrow="last",arrowshape=(11,13,5),tags=("cross-zone-route",))
        ring=c.create_oval(x0-10,y0-10,x0+10,y0+10,fill=z.SIDE,outline=color,width=2)
        tag=c.create_text(x0,y0,text=str(n),fill=z.INK,font=("Segoe UI",8,"bold"))
        text=(f"{zone_name(a)} → {zone_name(b)}\n{good}/{n} angekommen · {len(shots)} direkte Schüsse"+
              (f" · {num(sum(xgs),3)} xG" if xgs else ""))
        for item in (k,ring,tag):
            hints[item]=text
            if clicked: c.tag_bind(item,"<Button-1>",lambda _,r=items,l=text:clicked(l,r))
    if local:
        c.create_text(8,h-12,anchor="sw",text=f"{len(local)} Flanken innerhalb derselben Zone (siehe Liste)",fill=z.MUTED,font=("Segoe UI",8))
    if not links:
        c.create_text(w/2,h/2,text="Keine belegten Zonenwege in dieser Auswahl",fill=z.MUTED)
    t.set("Gold: bestätigter direkter Abschluss · Türkis: mindestens eine Flanke angekommen",hints)


def player_summary(game, side, actor):
    """Side- and fixture-scoped player facts with explicit denominators."""
    attempts=[r for _,r in rows_for(game,side,"Pässe",actor) if r.get("counted") is True]
    made=sum(r.get("completed") is True for r in attempts)
    receivers=Counter(r["receiver"] for r in attempts if r.get("completed") is True and slot(r.get("receiver")))
    samples=rows_for(game,side,actor=actor)
    counts=Counter(kind for kind,_ in samples)
    shots=[r for kind,r in samples if kind=="Schüsse"]
    xgs=[r["xg"] for r in shots if type(r.get("xg")) in (int,float)]
    zones=action_zones(game,side,actor=actor)
    top_zone=min(zones,key=lambda key:(-len(zones[key]),key)) if zones else None
    return {"attempts":len(attempts),"made":made,"contacts":len(samples),"counts":counts,
            "recipients":sorted(receivers.items(),key=lambda i:(-i[1],i[0]))[:3],
            "xg":sum(xgs) if xgs else None,"xg_n":len(xgs),"shots":len(shots),
            "zone":zone_name(top_zone) if top_zone is not None else None,
            "zone_n":len(zones[top_zone]) if top_zone is not None else 0}


def player_ring(c, report):
    c.delete("all")
    w,h=c.winfo_width(),c.winfo_height()
    if w<75 or h<65:return
    r=min(28,(h-12)/2)
    x,y=34,h/2
    box=x-r,y-r,x+r,y+r
    c.create_oval(*box,fill=z.SIDE,outline=z.EDGE)
    a,b=report["made"],report["attempts"]
    if b and a==b:c.create_oval(*box,fill=z.TEAL,width=0)
    elif b and a:c.create_arc(*box,start=90,extent=-360*a/b,fill=z.TEAL,width=0)
    rr=r*.74;c.create_oval(x-rr,y-rr,x+rr,y+rr,fill=z.PANEL,width=0)
    c.create_text(x,y,text=f"{a/b:.0%}" if b else "–",fill=z.INK,font=("Segoe UI",8,"bold"))
    c.create_text(73,y-8,anchor="w",text="Passquote",fill=z.INK,font=("Segoe UI",9,"bold"))
    c.create_text(73,y+9,anchor="w",text=f"{a}/{b} gezählte Pässe angekommen" if b else "Keine gezählten Passversuche",fill=z.MUTED,font=("Segoe UI",8))

"""Source-aware match dashboard cards; no cross-fixture fallbacks."""
from collections import Counter
from math import isfinite

import zipper_theme as z

GRID = (12,18)
PAIRS = (("Schüsse aufs Tor","shots_on_target","shots"),
         ("Pässe angekommen","passes_completed","passes_attempted"),
         ("Flanken angekommen","crosses_completed","crosses_attempted"))


def point(p):
    # A small off-field tolerance is useful for drawing pass endpoints,
    # but not for counting the density of actions inside the pitch.
    return (isinstance(p,(tuple,list)) and len(p)==2 and
            all(type(x) in (float,int) and isfinite(x) and abs(x)<=1 for x in p))


def event_grid(game, side):
    """Count recorded action origins, not time spent or tracking samples."""
    game=game or {}
    event = game.get("retained_events") or {}
    groups = (event.get("passes"),event.get("shots"),event.get("actions"),game.get("retained_crosses"))
    w,h=GRID
    cells=Counter()
    for by_side in groups:
        for row in (by_side or {}).get(side,()):
            pt=row.get("start")
            if point(pt):
                x,y=pt
                cells[(min(w-1,int((x+1)*w/2)),min(h-1,int((1-y)*h/2)))]+=1
    return cells


def source(game, packet, kind, side="own"):
    from fm_retained_view import selected_report
    from fm_retained_maps import heat, edges, average_xy
    from analysis_giant_maps import _rows
    game=game or {}
    team=game.get("team_id" if side=="own" else "opponent_id")
    report=selected_report(packet,team)
    if kind=="Passnetz":
        if report:
            pos=average_xy(report)
            if any(a in pos and b in pos for a,b,*_ in edges(report)):
                return "native_pass",report,"Geprüftes FM-Passnetz · Ø Positionen"
        rows=_rows(game,side)
        if rows:
            from analysis_save_maps import network
            origin="lokales Archiv" if game.get("scene_source") else "FM-Save"
            people=(game.get("event_players") or {}).get(side,{})
            positions={p["id"]:p.get("match_position") for p in game.get("players",()) if p.get("side")==side}
            net=network(rows,{k:r | ({"match_position":positions[r["id"]]} if positions.get(r.get("id")) else {})
                              for k,r in people.items()})
            if net["total"]:
                return "save_pass",net,f'{net["named"]}/{len(net["players"])} mit Namen · {net["total"]} angekommene Pässe mit Empfänger · {origin}'
            from analysis_save_maps import zone_flows
            links,_=zone_flows(rows)
            if links:
                return "save_zone_flows",rows,f'{len(rows)} Pässe · Zonenwege ohne eindeutige Empfänger · {origin}'
        return "missing_pass",None,"Für diese Partie sind keine Passwege belegt."
    if kind!="Heatmap":
        raise ValueError("Unbekannte Kartenart")
    if heat(report) is not None:
        return "native_heat",report,"Geprüfte FM-Heatmap · Ortsverteilung"
    from analysis_save_maps import action_zones
    cells=action_zones(game,side)
    if cells:
        return "action_density",cells,f"{sum(len(rows) for rows in cells.values())} Aktionsorte · keine Lauf-Heatmap"
    if game.get("event_paths"):
        return "missing_heat",None,"Positionspfade vorhanden; Zuordnung und Maßstab noch nicht geprüft."
    return "missing_heat",None,"Für diese Partie sind keine verifizierten Positionsdaten belegt."


def drawing(c,card,stats=None):
    from fm_retained_view import paint
    from analysis_save_maps import render_network, render_flows, render_zones, blank
    mode,data,label=card
    if mode.startswith("native"):
        paint(c,data,"Passnetz" if mode=="native_pass" else "Heatmap",match_stats=stats)
    elif mode=="save_pass":
        render_network(c,data)
    elif mode=="save_zone_flows":
        render_flows(c,data)
    elif mode=="action_density":
        render_zones(c,data)
    else:
        blank(c,label)


def share(row, numerator, denominator):
    row=row or {}
    a,b=row.get(numerator),row.get(denominator)
    if any(type(x) not in (int,float) or not isfinite(x) or x<0 for x in (a,b)) or b<=0 or a>b:
        return None
    return a,b


def rings(c, own, other, numerator, denominator, labels=("Eigene","Gegner")):
    """Two independent rates; no whole inferred from missing inputs."""
    c.delete("all")
    w,h=c.winfo_width(),c.winfo_height()
    if w<120 or h<45:return
    r=max(9,min(25,(h-20)/2,(w-30)/5))
    cy=max(r+2,(h-12)/2)
    for x,label,row,color in ((w*.27,labels[0],own,z.TEAL),(w*.73,labels[1],other,z.OPPONENT)):
        ratio=share(row,numerator,denominator)
        box=(x-r,cy-r,x+r,cy+r)
        c.create_oval(*box,fill=z.SIDE,outline=z.MUTED,width=1)
        if ratio:
            a,b=ratio
            extent=360*a/b
            if extent>=360:
                c.create_oval(*box,fill=color,width=0,tags=("match-donut",))
            elif extent>0:
                c.create_arc(*box,start=90,extent=-extent,fill=color,width=0,tags=("match-donut",))
            value=f"{a:g}/{b:g}"
        else:
            value="–"
        rr=r*.73
        c.create_oval(x-rr,cy-rr,x+rr,cy+rr,fill=z.DEEP,width=0)
        c.create_text(x,cy,text=value,fill=z.INK,font=("Segoe UI",8,"bold"),tags=("match-donut-value",))
        c.create_text(x,cy+r+2,text=label,anchor="n",fill=z.MUTED,font=("Segoe UI",7))

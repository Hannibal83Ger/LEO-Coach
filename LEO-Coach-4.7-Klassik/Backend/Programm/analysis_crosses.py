"""Flankenzahlen und Lagegrafik aus dem bestehenden Save, ohne Live-Telemetrie."""

import studio_edition as edition
from collections import Counter
import tkinter as tk
from tkinter import ttk

import zipper_theme as z
from fm_map_hover import get as hover


def summarize(rows):
    shot=[r["shot"] for r in rows if r.get("shot")]
    x=[s["xg"] for s in shot if s["xg"] is not None]
    return {"Flanken":len(rows),"Angekommen":sum(r["completed"] for r in rows),
            "Abschlusskandidaten":len(shot),"Abschlussart":dict(Counter(s["body"] for s in shot)),
            "Höhe belegt":sum(r.get("height") is not None for r in rows),
            "xG belegter Anschlusskandidaten":round(sum(x),3) if x else None,"Mit Anschluss-xG":len(x),
            "Ursprung":dict(Counter(r["depth"] for r in rows)),"Flügel":dict(Counter(r["flank"] for r in rows)),
            "Ergebnis":dict(Counter(r["outcome"] for r in rows))}


def render(c,rows):
    from analysis_view import pitch, num
    c.delete("all");h=c.winfo_height();w=c.winfo_width();tips=hover(c)
    tips.set("")
    if min(h,w)<80:return
    if not rows:
        c.create_text(w/2,h/2,text="Keine belegten Einzel-Flanken für diese Auswahl",fill=z.MUTED)
        return
    xy,_,_=pitch(c,w,h)
    point=lambda pt:xy((max(-1,min(pt[0],1))+1)/2,(1-max(-1,min(pt[1],1)))/2)
    items={}
    for r in rows:
        x,y=point(r["start"])
        color=z.TEAL if r["completed"] else z.OPPONENT
        if r.get("shot"):color=z.NEUTRAL
        mark=c.create_line(x,y,*point(r["end"]),fill=color,width=2,activewidth=4,arrow="last",
                           tags=("cross-vector",)) if r["end"] is not None else None
        dot=c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline="",tags=("cross-origin",))
        info=f'{r["minute"]}:{r["second"]:02d} · {r["flank"]} / {r["depth"]}\n{r["restart"]} · {r["outcome"]}\nFlughöhe: {r["height"] or "Nicht belegt"}'
        if s:=r["shot"]:
            info+=f'\nAnschlusskandidat: {s["body"]} · {s["result"]} · {num(s["xg"],3)} xG'
        items[dot]=info
        if mark:items[mark]=info
    c.create_text(8,9,text="Angriff ↑ · Pfeile: Abspielpunkt → letzter gespeicherter XY-Punkt",
                  fill=z.MUTED,anchor="nw",font=("Segoe UI",8))
    tips.set("Türkis: angekommen · Rosa: nicht angekommen / Ergebnis offen\nGold: belegter Nahanschluss beim Empfänger (Kandidat, keine kausale Zuordnung)",items)


def studio(d,u,game,coach):
    from analysis_view import popup, canvas, tree, num
    from analysis_save_view import plot
    from analysis_save_maps import label as player_name, render_cross_routes, zone_flows, zone_name, slot

    title=f'{game["date"]} · {game["gf"]}:{game["ga"]} {game["opponent"]}'
    detail=game.get("retained_crosses")
    origin=d.src
    w=popup(d,u,"Flankenstudio",title+" · gespeicherte FM-Partie")
    line=u.frm(w);line.pack(fill="x",padx=12)
    def menu(values,width):
        box=ttk.Combobox(line,values=values,state="readonly",width=width)
        box.pack(side="left",padx=(0,5),pady=4);box.current(0)
        return box
    side=menu(("Eigene Mannschaft","Gegner"),21)
    restart=menu(("Alle Entstehungen","Offenes Spiel","Ecke","Freistoß"),18)
    depth=menu(("Alle Startzonen","Aus der Tiefe","Mittlere Höhe","Grundlinie"),16)
    body=menu(("Alle Abschlüsse","Kopf","Fuß","Ohne belegte Abschlussart"),24)
    actor=menu(("Alle Flankengeber",),21)
    summary=tk.StringVar()
    label=u.lbl(w,textvariable=summary,size=9,padx=12,pady=4,wraplength=1050)
    label.pack(fill="x");label.bind("<Configure>",lambda e:label.configure(wraplength=max(200,e.width-24)))
    pages=ttk.Notebook(w);pages.pack(fill="both",expand=True,padx=12)
    field=u.frm(pages);pages.add(field,text="Flankenkarte")
    compare=u.frm(pages);pages.add(compare,text="Aus der Tiefe / Mitte / Grundlinie")
    current={};table_index={};actors=[]
    split=ttk.Panedwindow(field,orient="horizontal")
    split.pack(fill="both",expand=True,padx=6,pady=6)
    map_panel=z.border(u.frm(split,z.SIDE),z.EDGE);side_panel=z.border(u.frm(split,z.PANEL),z.EDGE)
    split.add(map_panel,weight=4);split.add(side_panel,weight=2)
    z.tag(map_panel,u,"FLANKEN  /  HAUPTWEGE IN DIE ZIELZONEN").pack(anchor="w")
    z.tag(side_panel,u,"BELEGTE VERBINDUNGEN  /  VERSUCHE & ABSCHLÜSSE").pack(anchor="w")
    context=tk.StringVar()
    u.lbl(side_panel,textvariable=context,size=9,color=z.MUTED,padx=8,pady=4,wraplength=310).pack(fill="x")
    highlights=u.frm(side_panel,z.PANEL);highlights.pack(fill="x",padx=8,pady=5)
    pitch_canvas=canvas(map_panel,lambda c:draw_pitch(c))
    chart=canvas(compare,lambda c:plot(c,current.get("chart",[]),unit="Versuche / angekommen"))
    grid=u.frm(pages);pages.add(grid,text="Einzelflanken")
    table=tree(grid,u,(("min","Zeit"),("name","Flankengeber → Empfänger"),("other","Ausgang"),("height","Flughöhe"),
                       ("body","Abschluss"),("value","Anschluss-xG")),[],height=5)
    def key():
        return "own" if side.current()==0 else "other"
    def names():
        return (game.get("event_players") or {}).get(key(),{})
    def who(v):
        return player_name(names(),v) if slot(v) else "Empfänger offen"
    def fill(rows):
        table.delete(*table.get_children());table_index.clear()
        for r in rows:
            shot=r["shot"] or {}
            iid=table.insert("","end",values=(f'{r["minute"]}:{r["second"]:02d}',who(r.get("actor"))+" → "+who(r.get("receiver")),
                            r["outcome"],r["height"] or "Nicht belegt",shot.get("body","—"),num(shot.get("xg"),3)))
            table_index[iid]=r
    def focus(text, rows):
        context.set(text)
        current["focus"]=rows
        fill(rows)
        show_details.configure(text=f"Einzelflanken öffnen · {len(rows)}")
    show_details=u.btn(side_panel,"Einzelflanken öffnen",lambda:pages.select(grid))
    show_details.pack(anchor="e",padx=9,pady=5)
    def draw_pitch(c):
        selected=table_index.get(table.selection()[0]) if table.selection() else None
        if selected:
            render(c,[selected])
        else:
            render_cross_routes(c,current.get("rows",[]),focus)
    def apply_individual(_=None):
        selected=table_index.get(table.selection()[0]) if table.selection() else None
        if selected:render(pitch_canvas,[selected])
        else:render_cross_routes(pitch_canvas,current.get("rows",[]),focus)
    def reset_actor(_=None):
        actors[:]=sorted({r.get("actor") for r in (detail or {}).get(key(),[]) if slot(r.get("actor"))},key=lambda p:(who(p),p))
        actor.configure(values=("Alle Flankengeber",*(who(p) for p in actors)))
        actor.current(0)
        draw()
    def draw(_=None):
        known=detail is not None
        if not known:
            for filterbox in (restart,depth,body,actor):filterbox.configure(state="disabled")
        src=(detail or {}).get(key(),[])
        report=game.get(key()) or {}
        rows=[]
        for r in src:
            if actor.current()>0 and r.get("actor")!=actors[actor.current()-1]:continue
            if restart.current()>0 and r["restart"]!=restart.get():continue
            if depth.current()>0 and r["depth"]!=depth.get():continue
            b=(r["shot"] or {}).get("body")
            if body.current() in (1,2) and b!=body.get():continue
            if body.current()==3 and b in ("Kopf","Fuß"):continue
            rows.append(r)
        counts=summarize(rows)
        if known:
            n,a=counts["Flanken"],counts["Angekommen"]
            quote=f'{a/n:.1%}'.replace(".",",") if n else "—"
            hint=f'{a}/{n} angekommen ({quote}) · Flughöhe: {counts["Höhe belegt"]}/{n} belegt · {counts["Abschlusskandidaten"]} unmittelbare Anschlusskandidaten'
            hint+=f' · Kopf {counts["Abschlussart"].get("Kopf",0)}, Fuß {counts["Abschlussart"].get("Fuß",0)}'
            hint+=f' · {sum(bool(r.get("contact")) for r in rows)} bestätigte Empfängerkontakte'
            hint+=". Flach/hoch nicht aus XY ableitbar. „Aus der Tiefe“ beschreibt den Abspielort."
            counts["Quelle"]="Abgeglichene Einzelevents aus der gespeicherten Partie"
        else:
            a,n=report.get("crosses_completed"),report.get("crosses_attempted")
            hint=f'FM-Spielbericht: {num(a)}/{num(n)} Flanken angekommen. Keine abgeglichenen Einzelflanken für diese Partie.'
            counts={"Quelle":"Nur aggregierter FM-Spielbericht","Versucht":n,"Angekommen":a}
        summary.set(hint)
        columns=[(k,sum(r["depth"]==k for r in rows),sum(r["depth"]==k and r["completed"] for r in rows))
                 for k in ("Aus der Tiefe","Mittlere Höhe","Grundlinie")] if known and rows else [
                     ("FM-Bericht",n,a)] if not known else []
        current.update(rows=rows,chart=columns,counts=counts)
        current["focus"]=None
        fill(rows)
        for child in highlights.winfo_children():child.destroy()
        show_details.configure(text=f"Einzelflanken öffnen · {len(rows)}")
        links,local=zone_flows(rows)
        for (start,end),subset in links[:5]:
            text=f"{zone_name(start)} → {zone_name(end)}"
            direct=sum(bool((r.get("contact") or {}).get("shot")) for r in subset)
            arrived=sum(bool(r.get("completed")) for r in subset)
            card=z.border(u.frm(highlights,z.DEEP),z.EDGE);card.pack(fill="x",pady=3)
            u.lbl(card,text,9,z.INK,bg=z.DEEP,padx=6,pady=4,wraplength=275).pack(fill="x")
            row=u.frm(card,z.DEEP);row.pack(fill="x",padx=6,pady=(0,4))
            u.lbl(row,f"{arrived}/{len(subset)} angekommen",9,z.TEAL,bg=z.DEEP).pack(side="left")
            u.lbl(row,f"{direct} direkt",9,z.NEUTRAL,bg=z.DEEP).pack(side="right")
            for control in (card,row,*card.winfo_children(),*row.winfo_children()):
                control.bind("<Button-1>",lambda _,lab=text,batch=subset:focus(lab,batch))
                control.configure(cursor="hand2")
        context.set("Gold = direkter Abschluss belegt. Klick auf einen Weg grenzt die Einzelereignisse ein.")
        render_cross_routes(pitch_canvas,rows,focus);plot(chart,columns,unit="Versuche / angekommen")
    def ask():
        if origin!=d.src:return
        mark=table_index.get(table.selection()[0]) if table.selection() else None
        coach({"Flankenanalyse":{"Partie":title,"Seite":side.get(),"Filter":[restart.get(),depth.get(),body.get()],
             "Kennzahlen":current["counts"],"Markierte Flanke":mark,
             "Grenze":"XY ist keine Flughöhe. Kurz verknüpfter Anschluss ist nur ein Kandidat und kein kausaler Nachweis."}})
    footer=u.frm(w,z.PANEL);footer.pack(fill="x",padx=12,pady=5)
    if edition.WITH_AI:
        u.btn(footer,"Flanken mit Leo besprechen",ask,True).pack(side="right",padx=4)
    def related(preset):
        from analysis_giant_maps import open_big
        return open_big(d,u,game,None,"Heatmap","own" if side.current()==0 else "other",preset)
    for label1,sub in (("Offensive ↗","Offensive"),("Standards ↗","Standards"),("Abschlüsse ↗","Abschlüsse")):
        u.btn(footer,label1,lambda preset=sub:related(preset)).pack(side="left",padx=4)
    side.bind("<<ComboboxSelected>>",reset_actor)
    for box in (restart,depth,body,actor):box.bind("<<ComboboxSelected>>",draw)
    table.bind("<<TreeviewSelect>>",apply_individual)
    reset_actor()
    return w


def supply_comparison(passes, crosses):
    """Overlapping cuts of one fixture and one side. Only exact contact shots count."""
    groups = [
        ("Geometrie · frühe Flanke", [r for r in crosses if r["start"][1] < .45]),
        ("Geometrie · mittlere Zone", [r for r in crosses if .45 <= r["start"][1] < .78]),
        ("Geometrie · Grundlinie", [r for r in crosses if r["start"][1] >= .78]),
    ]
    for restart in ("Ecke", "Freistoß", "Einwurf"):
        groups.append(("Standard · "+restart, [r for r in passes+crosses if r["restart"]==restart]))
    contacts = [(r.get("contact") or {}).get("shot") for r in passes+crosses]
    unique = Counter(s["event"] for s in contacts if s)
    result = []
    for name, rows in groups:
        shots = [(r.get("contact") or {}).get("shot") for r in rows]
        shots = [s for s in shots if s and unique[s["event"]]==1]
        values = [s["xg"] for s in shots if s.get("xg") is not None]
        result.append((name,len(rows),len(shots),len(values),sum(values) if values else None))
    return result

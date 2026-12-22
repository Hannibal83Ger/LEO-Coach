"""Show existing database products without rebuilding a map from a recording."""

import studio_edition as edition
from collections import Counter
from math import hypot

import tkinter as tk
from tkinter import filedialog,ttk

import fm_retained_maps as maps
import zipper_theme as z
from fm_map_hover import get as hover


def selected_report(packet,team,person=None):
    if not packet:return None
    return packet["reports"].get((team,person))


def percent(n,total):
    return f"{100*n/total:.1f}".replace(".",",")+" %" if total else "—"


def pass_preview(routes, totals, positions, match_stats=None, group=None, teamwide=True):
    n=sum(totals.values())
    a,b=(match_stats or {}).get("passes_attempted"),(match_stats or {}).get("passes_completed")
    raw=(f"Separater FM-Spielbericht: {b:g}/{a:g} Pässe ({percent(b,a)})" if teamwide and
         all(type(v) in (int,float) for v in (a,b)) and 0<=b<=a and a>0 else None)
    if not routes:
        return "Passnetz · keine abgeglichenen FM-Verbindungen zu dieser Auswahl."+("\n"+raw if raw else "")
    start="PASSNETZ · GESPEICHERTE FM-DATEN"
    qualifier="Netz" if teamwide else "Ausschnitt"
    winner=routes[0]
    ranked=sorted(((i,k) for k,i in totals.items() if i and k not in maps.DIRECTIONS[-2:]),reverse=True)
    visible=sum(i for i,_ in ranked)+totals[maps.DIRECTIONS[-2]]
    lines=[start,f"{n} angekommene Pässe · {len(routes)} gerichtete Verbindungen",
           f"Stärkste Verbindung: {winner[2]} → {winner[3]} ({winner[4]})",
           f"Ø Positionen: {positions} · Mit Richtung: {sum(i for i,_ in ranked)}/{n}"]
    if ranked:
        lines.append("Kartenrichtungen: "+"  ·  ".join(f"{key} {i}" for i,key in ranked[:3]))
    if visible<n:
        lines.append(f"Ohne Ø-Position: {n-visible}")
    if group:
        lines.append(f"Filter: {group} · {totals.get(group,0)}/{n} im {qualifier}")
    if raw:
        lines.append(raw)
    lines.append("Richtungen zwischen Ø-Positionen, keine einzelnen Passwege.")
    return "\n".join(lines)


def paint(c,report,mode,*,group=None,match_stats=None,focus=None):
    from analysis_view import pitch
    tool=hover(c);tool.set("")
    c.delete("all")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:return
    matrix=maps.heat(report) if mode=="Heatmap" else None
    points=maps.average_xy(report)
    routes=maps.edges(report) if mode=="Passnetz" else []
    if focus is not None:routes=[r for r in routes if focus in r[:2]]
    directions,classification=maps.direction_groups(report,routes,points)
    note=pass_preview(routes,directions,len(points),match_stats,group,
                      teamwide=(report or {}).get("person_native_id") is None) if mode=="Passnetz" else ""
    if group and group!="Alle Richtungen":
        shown=[edge for edge in routes if classification[edge[0],edge[1]]==group]
    else:
        shown=routes
    required=matrix is not None if mode=="Heatmap" else bool(points and any(a in points and b in points for a,b,*_ in routes)) if mode=="Passnetz" else bool(points)
    tool.set(note)
    if not required:
        msg=("Keine räumlichen FM-Kartendaten zur Partie" if not report else
             "Verbindungen nur als Tabelle" if routes else "Diese Kartenart ist hier nicht belegt")
        c.create_text(w/2,h/2,text=msg,width=max(80,w-24),fill=z.MUTED,font=("Segoe UI",10));return
    xy,_,_=pitch(c,w,h)
    if matrix:
        rows,cols=len(matrix),len(matrix[0])
        for yy,row in enumerate(matrix):
            for xx,v in enumerate(row):
                if v<=0:continue
                base=(14,48,41);target=(239,201,60)
                color="#"+''.join(f'{round(a+(b-a)*v):02x}' for a,b in zip(base,target))
                c.create_rectangle(*xy(xx/cols,yy/rows),*xy((xx+1)/cols,(yy+1)/rows),fill=color,outline="")
        c.create_text(7,4,text="Gelieferte Intensität 0–1 · native Achsen",fill=z.INK,anchor="nw")
        return
    names={}
    into=Counter();out=Counter();total=sum(t[4] for t in routes)
    pairs={(a,b) for a,b,_,_,_ in shown}
    items={}
    for a,b,x,y,n in routes:
        names[a]=x;names[b]=y;into[b]+=n;out[a]+=n
    for a,b,x,y,n in reversed(shown[:200]):
        if a in points and b in points:
            ax,ay=xy(*points[a]);bx,by=xy(*points[b])
            length=hypot(bx-ax,by-ay)
            if length<1:continue
            if (b,a) in pairs:
                ox,oy=(by-ay)*4/length,(ax-bx)*4/length
                ax+=ox;bx+=ox;ay+=oy;by+=oy
            k=c.create_line(ax,ay,bx,by,fill=z.TEAL,activefill=z.INK,width=min(8,2+n/5),
                            activewidth=min(10,4+n/5),arrow="last",tags=("pass-connection",))
            items[k]=(f"{x} → {y}\nVersuche: — · Angekommen: {n} · Quote: — (FM-Netz hat nur erfolgreiche Pässe)\n{classification[a,b]}\n"
                      f"{percent(n,out[a])} der gelesenen Zuspiele von {x} ({n}/{out[a]})\n"
                      f"{percent(n,into[b])} der gelesenen Zuspiele an {y} ({n}/{into[b]})\n"
                      f"{percent(n,total)} im ausgewählten Passnetz")
    for p in report.get("average_positions") or []:
        names.setdefault(p.get("canonical_person_id"),p.get("person_name"))
    for uid,q in points.items():
        x,y=xy(*q);dot=c.create_oval(x-4,y-4,x+4,y+4,fill=z.INK,outline="")
        name=names.get(uid)
        label=c.create_text(x,y+12,text=name,fill=z.INK,font=("Segoe UI",8)) if name and w>220 else None
        if mode=="Passnetz":
            hint=f"{name or 'Spieler '+str(uid)} · Ø-Position\nAusgehende Zuspiele: {out[uid]} · Empfangen: {into[uid]}\nNur abgeglichene erfolgreiche Pässe im gewählten Netz."
            items[dot]=hint
            if label:items[label]=hint
    if mode=="Passnetz" and not any(a in points and b in points and points[a]!=points[b] for a,b,*_ in shown):
        c.create_text(w/2,h/2,text="Keine zeichnbare Verbindung in dieser Richtung",width=max(80,w-24),fill=z.INK)
    c.create_text(7,4,text="Kartenrichtung · keine verifizierte Angriffsrichtung",fill=z.MUTED,anchor="nw",font=("Segoe UI",8))
    if mode=="Passnetz":
        tool.set(note,items)


def open_maps(d,u,packet,game,initial,expected_path,coach,refresh=None,tactic_check=None):
    from analysis_view import popup,canvas,tree
    src=d.src
    w=popup(d,u,"FM-Karten · gespeicherte Partie",
            f'{game["date"]} · {game["gf"]}:{game["ga"]} {game["opponent"]} · Keine Live-Aufnahme')
    menu=u.frm(w);menu.pack(fill="x",padx=10,pady=4)
    label=tk.StringVar()
    scope=ttk.Combobox(menu,state="readonly",values=("Eigene Mannschaft","Gegner"),width=19)
    scope.current(0);scope.pack(side="left")
    mode=ttk.Combobox(menu,state="readonly",values=("Passnetz","Heatmap","Ø Positionen"),width=17)
    mode.set(initial);mode.pack(side="left",padx=4)
    player=ttk.Combobox(menu,state="readonly",width=23);player.pack(side="left",padx=4)
    u.lbl(w,textvariable=label,size=9,color=z.MUTED,padx=10,pady=5,wraplength=1000).pack(fill="x")
    selector=u.frm(w);selector.pack(fill="x",padx=10)
    filterbox=ttk.Combobox(selector,state="readonly",width=24)
    filterbox.pack(side="left",padx=(0,8))
    breakdown=tk.StringVar()
    tip=u.lbl(selector,textvariable=breakdown,size=9,color=z.INK,padx=6,pady=4,wraplength=730)
    tip.pack(side="left",fill="x",expand=True)
    tip.bind("<Configure>",lambda e:tip.configure(wraplength=max(140,e.width-14)))
    people=[]
    current={}
    def draw(c):
        return paint(c,current.get("row"),mode.get(),group=current.get("group"),match_stats=current.get("match_stats"),focus=current.get("focus"))
    c=canvas(w,draw)
    grid=u.frm(w);grid.pack(fill="x")
    tab=tree(grid,u,(("name","Passgeber"),("other","Empfänger"),("value","Angekommen"),("direction","Kartenrichtung")),[],height=5)
    tab.column("name",width=235);tab.column("other",width=235)
    def reload(_=None):
        team=game["team_id"] if scope.current()==0 else game["opponent_id"]
        detail=people[player.current()-1] if player.current()>0 else None
        row=selected_report(packet,team,detail)
        match_stats=game.get("own" if scope.current()==0 else "other") if detail is None else None
        focus=None
        if mode.get()=="Passnetz" and detail is not None and not isinstance(detail,tuple) and not maps.edges(row):
            row=selected_report(packet,team)
            focus=detail
        routes=maps.edges(row)
        if focus is not None:routes=[edge for edge in routes if focus in edge[:2]]
        counts,labels=maps.direction_groups(row,routes)
        old=current.get("group") if current.get("scope")== (team,detail) else None
        if _ is not None and _.widget is filterbox:
            index=filterbox.current()
            old=current["options"][index] if index>=0 else None
        options=[None,*[key for key,v in counts.items() if v]]
        group=old if old in options else None
        filterbox.configure(values=["Alle Richtungen",*[f"{key} ({counts[key]})" for key in options[1:]]],
                            state="readonly" if routes else "disabled")
        filterbox.current(options.index(group))
        current.update(row=row,match_stats=match_stats,focus=focus,group=group,options=options,scope=(team,detail),
                       counts={key:counts[key] for key in options[1:]})
        tab.delete(*tab.get_children())
        if mode.get()=="Passnetz":
            if not selector.winfo_manager():selector.pack(fill="x",before=c,padx=10)
            if not grid.winfo_manager():grid.pack(fill="x",after=c)
            total=sum(counts.values())
            classified=total-sum(counts[key] for key in maps.DIRECTIONS[-2:])
            stat="  ·  ".join(f"{key} {counts[key]} ({percent(counts[key],total)})" for key in options[1:])
            breakdown.set(f"Richtung belegt: {classified}/{total} · "+stat if total else "Keine Richtungsverteilung ohne abgeglichene Passverbindungen.")
            for a,b,x,y,n in [edge for edge in routes if not group or labels[edge[0],edge[1]]==group][:120]:
                tab.insert("","end",values=(x,y,n,labels[a,b]))
        else:
            if selector.winfo_manager():selector.pack_forget()
            if grid.winfo_manager():grid.pack_forget()
        if isinstance(detail,tuple):
            from analysis_save_maps import report_pass_text
            saved=next((x for x in game.get("players",()) if x.get("side")==("own" if scope.current()==0 else "other")
                        and str(x.get("id"))==detail[1]),None)
            label.set("Keine eindeutige Verbindung zur FM-Karte. "+(report_pass_text(saved) or "Nur Matchdaten vorhanden."))
        elif detail is not None and mode.get()=="Heatmap" and not maps.heat(row):
            label.set("Für diesen Spieler wurde keine eigene FM-Heatmap gespeichert.")
        elif not packet:
            label.set("Kein Kartenpaket zur Partie. Der Save-Bericht allein liefert keine Koordinaten.")
        elif mode.get()=="Passnetz":
            label.set("Maus über die Karte für die Übersicht, über Spieler oder Linien für Details. Richtung zwischen Ø-Positionen, keine Flugbahnen.")
        else:
            label.set("Vorhandene FM-Matchdaten · Heatmap-Werte kommen fertig aus dem Datenleser.")
        draw(c)
        pairs.configure(state="normal" if routes else "disabled")
    def change(_=None):
        team=game["team_id"] if scope.current()==0 else game["opponent_id"]
        reports=(packet or {}).get("reports",{})
        team_report=reports.get((team,None))
        names={p.get("canonical_person_id"):p.get("person_name") for p in
               ((team_report or {}).get("average_positions") or []) if p.get("canonical_person_id") is not None}
        for a,b,x,y,_ in maps.edges(team_report):
            names.setdefault(a,x);names.setdefault(b,y)
        for t,p in reports:
            if t==team and p is not None:names.setdefault(p,None)
        side="own" if scope.current()==0 else "other"
        roster=[r for r in game.get("players",()) if r.get("side")==side and r.get("name") and r.get("id") is not None]
        if not names:
            names.update({("match",str(r["id"])):r["name"]+" · nur Spielbericht" for r in roster})
        people[:]=sorted(names,key=lambda p:(str(names[p] or "").casefold(),str(p)))
        player.configure(values=["Mannschaft",*[names.get(p) or f"Spieler {p}" for p in people]])
        player.current(0);reload()
    for box in (mode,player,filterbox):box.bind("<<ComboboxSelected>>",reload)
    scope.bind("<<ComboboxSelected>>",change)
    footer=u.frm(w);footer.pack(fill="x",padx=10,pady=4)
    def copy_path():
        w.clipboard_clear();w.clipboard_append(str(expected_path))
        label.set("Erwarteter Übergabepfad für den vorhandenen FM-Datenleser kopiert.")
    u.btn(footer,"Kartenpfad kopieren",copy_path).pack(side="left")
    def import_report():
        nonlocal packet
        if d.src!=src:label.set("Spielstand gewechselt. Kartenfenster neu öffnen.");return
        path=filedialog.askopenfilename(parent=w,filetypes=[("Ergebnis eines FM-Datenlesers","*.json")])
        if not path or d.src!=src:return
        try:packet=maps.import_reader_result(path,d.root,src,game)
        except (OSError,ValueError,TypeError,AttributeError,KeyError) as exc:
            label.set(str(exc)[:155] if isinstance(exc,ValueError) else "FM-Resultat nicht lesbar.");return
        change()
        if refresh is not None:refresh()
    u.btn(footer,"Vorhandenes FM-Resultat öffnen",import_report).pack(side="left",padx=5)
    def pair_study():
        from analysis_save_view import connections
        connections(d,u,maps.edges(current.get("row")),f'{game["date"]} · {game["opponent"]} · {scope.get()} · {player.get()}',
                    coach,teamwide=player.current()==0)
    pairs=u.btn(footer,"Passverbindungen auswerten",pair_study)
    pairs.pack(side="left",padx=5)
    def ask():
        row=current.get("row")
        coach({"FM-Kartenauswahl":{"Partie":game["date"]+" · "+game["opponent"],"Seite":scope.get(),
              "Ansicht":mode.get(),"Auswahl":player.get(),"Belegte Verbindungen":[[x,y,n] for _,_,x,y,n in maps.edges(row)[:10]],
              "Heatmap vorhanden":maps.heat(row) is not None,
              "Richtungen (zugespielte Bälle je Verbindung von Ø-Position zu Ø-Position)":current.get("counts"),
              "Richtungsfilter":current.get("group") or "Alle Richtungen",
              "Hinweis":"Nur Kartenachsen, keine bestätigte Angriffsrichtung, keine Flugbahnen und keine einzelnen Passrichtungen."}})
    if edition.WITH_AI:
        u.btn(footer,"Mit Leo besprechen",ask,True).pack(side="right")
    if tactic_check:u.btn(footer,"Taktik-Soll/Ist",tactic_check).pack(side="right",padx=5)
    change()
    return w

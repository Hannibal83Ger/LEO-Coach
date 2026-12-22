"""Native focused Data Center studies, sharing the existing coach and save context."""

import studio_edition as edition
import json
import tkinter as tk
from tkinter import ttk

import analysis_advanced as a
import analysis_defense as defense
import analysis_record as spatial
import zipper_theme as z


def _combo(host,values,width=18):
    w=ttk.Combobox(host,values=values,state="readonly",width=width)
    if values:w.current(0)
    return w


def passes(d,u,record,coach):
    from analysis_view import popup,pitch,canvas,num,tree
    w=popup(d,u,"Passlabor",f'{record["date"]} · {record["home"]} – {record["away"]} · abgeschlossene Aufzeichnung')
    bar=u.frm(w);bar.pack(fill="x",padx=10,pady=4)
    who=_combo(bar,("Eigene Mannschaft","Gegner"),18);who.pack(side="left")
    sender=_combo(bar,(),19);sender.pack(side="left",padx=3)
    receiver=_combo(bar,(),19);receiver.pack(side="left",padx=3)
    result=_combo(bar,a.PASS_RESULTS,20);result.pack(side="left",padx=3)
    distance=_combo(bar,a.PASS_LENGTHS,17);distance.pack(side="left",padx=3)
    direction=_combo(bar,a.PASS_DIRECTIONS,20);direction.pack(side="left",padx=3)
    u.lbl(w,"Türkis: angekommen · Rosa: nicht angekommen · Grauer Punkt: Endpunkt fehlt. Zonenklick filtert Startpunkte.",
          9,z.MUTED,wraplength=1080,padx=10,pady=3).pack(fill="x")
    status=tk.StringVar()
    u.lbl(w,textvariable=status,size=10,color=z.TEAL,padx=10,pady=3).pack(fill="x")
    body=u.frm(w);body.pack(fill="both",expand=True)
    left=u.frm(body,z.PANEL);left.pack(side="left",fill="both",expand=True,padx=(10,4))
    right=u.frm(body,z.PANEL);right.pack(side="right",fill="both",expand=True,padx=(4,10))
    table=tree(right,u,(("value","Minute*"),("name","Von → An"),("other","m / Vorwärts"),("distance","Ergebnis")),
               [],height=12)
    from analysis_save_maps import ratio_text
    table.column("name",width=200,minwidth=105)
    table.column("value",width=66,minwidth=52)
    table.column("other",width=100,minwidth=80)
    table.column("distance",width=115,minwidth=75)
    data={};rows=[];ids=[];receivers=[];selected_rows={};mapping={};state={"zone":None,"selected":None}
    def team():
        return record["own"] if who.current()==0 else ("away" if record["own"]=="home" else "home")
    def name(uid):
        return record["names"].get((team(),uid),str(uid)) if uid is not None else "—"
    def plot(c):
        c.delete("all");ww,hh=c.winfo_width(),c.winfo_height()
        if ww<80 or hh<80:return
        xy,_,_=pitch(c,ww,hh)
        mapping["corners"]=(xy(0,0),xy(1,1))
        for i in (1,2):
            c.create_line(*xy(i/3,0),*xy(i/3,1),fill=z.MARK,dash=(4,3))
            c.create_line(*xy(0,i/3),*xy(1,i/3),fill=z.MARK,dash=(4,3))
        if state["zone"]:
            xx,yy=state["zone"]
            c.create_rectangle(*xy(xx/3,yy/3),*xy((xx+1)/3,(yy+1)/3),outline=z.NEUTRAL,width=2)
        for r in rows[-900:]:
            start=xy(*r["start"])
            col=z.TEAL if r["complete"] else z.OPPONENT
            if r["end"]:
                c.create_line(*start,*xy(*r["end"]),fill=col,width=3 if r is state["selected"] else 1,arrow="last")
            else:
                x,y=start;c.create_oval(x-3,y-3,x+3,y+3,fill=z.MUTED,outline="")
        if state["selected"]:
            r=state["selected"];x,y=xy(*r["start"])
            c.create_oval(x-6,y-6,x+6,y+6,outline=z.NEUTRAL,width=3)
    chart=canvas(left,plot)
    def draw(_=None):
        source=ids[sender.current()-1] if sender.current()>0 else None
        target=receivers[receiver.current()-1] if receiver.current()>0 else None
        rows[:]=a.select_passes(data[team()],sender=source,receiver=target,result=result.current(),
                              length=distance.current(),direction=direction.current(),zone=state["zone"])
        selected_rows.clear();table.delete(*table.get_children())
        state["selected"]=None
        for r in rows[-350:]:
            destination=name(r["receiver"]) if r["complete"] else "Zielspieler offen"
            ix=table.insert("","end",values=(num(r["minute"]),f'{name(r["player"])} → {destination}',
                           f'{num(r["length"])} / {num(r["gain"])}',"Angekommen" if r["complete"] else "Nicht angekommen"))
            selected_rows[ix]=r
        c=a.pass_context(rows)
        zone=defense.zone_name(state["zone"]) if state["zone"] else "Alle Zonen"
        status.set(f'{zone} · Versuche: {len(rows)} · Angekommen: {c["Angekommen"]} · Quote: {ratio_text(len(rows),c["Angekommen"])} · {c["Mit Endpunkt"]} mit Endpunkt'
                   +(f' · letzte 350 Ereignisse in Tabelle' if len(rows)>350 else ""))
        plot(chart)
    def pick_team(_=None):
        selected=team()
        if selected not in data:data[selected]=a.pass_rows(record,selected)
        ids[:]=sorted({r["player"] for r in data[selected]},key=name)
        receivers[:]=sorted({r["receiver"] for r in data[selected] if r["complete"] and r["receiver"]},key=name)
        for combo,items,label in ((sender,ids,"Alle Passgeber"),(receiver,receivers,"Alle Empfänger")):
            combo.configure(values=[label,*map(name,items)]);combo.current(0)
        state["zone"]=None;draw()
    def zone_click(e):
        bounds=mapping.get("corners")
        if not bounds:return
        (x0,y0),(x1,y1)=bounds
        if not (x0<=e.x<=x1 and y0<=e.y<=y1):return
        zone=defense.zone(((e.x-x0)/(x1-x0),(e.y-y0)/(y1-y0)))
        state["zone"]=None if state["zone"]==zone else zone
        draw()
    def select(_=None):
        ix=table.selection()
        if not ix:return
        r=selected_rows.get(ix[0])
        if r:
            state["selected"]=r
            pressure="unbekannt" if r["near"] is None else "Gegner ≤ 3 m" if r["near"] else "Kein Gegner ≤ 3 m"
            status.set(f'{name(r["player"])} · {defense.zone_name(r["zone"])} · Gegnernähe: {pressure} · Keine Ursachenzuweisung')
            plot(chart)
    def consult():
        coach({"Passlabor-Auswahl":{"Quelle":"Abgeschlossene Aufzeichnung","Datum":record["date"],
              "Seite":"Eigene Mannschaft" if who.current()==0 else "Gegner","Passgeber":sender.get(),
              "Empfänger":receiver.get(),"Filter":[result.get(),distance.get(),direction.get()],
              "Zone":defense.zone_name(state["zone"]) if state["zone"] else "Alle",
              "Befund":a.pass_context(rows),"Hinweis":"Endpunkt und Gegnernähe belegen weder Absicht noch Ursache."}})
    footer=u.frm(w);footer.pack(fill="x",padx=10,pady=5)
    u.lbl(footer,"* Minute nur aus nahem Positionsbild. Richtung = gemessener Weg, kein FM-Progressivlabel.",
          9,z.MUTED).pack(side="left")
    if edition.WITH_AI:
        u.btn(footer,"Passauswahl mit Leo",consult,True).pack(side="right")
    who.bind("<<ComboboxSelected>>",pick_team)
    for combo in (sender,receiver,result,distance,direction):combo.bind("<<ComboboxSelected>>",draw)
    table.bind("<<TreeviewSelect>>",select);chart.bind("<Button-1>",zone_click)
    pick_team()
    return w


def compare(d,u,games,previous,coach):
    from analysis_view import popup,num,tree
    w=popup(d,u,"A/B · Mannschaftsvergleich",
            "Gleicher Save-Stand und aktueller Zeitraum · Formpunkte sind 3/1/0, keine Ligatabelle · keine Kausalwirkung")
    bar=u.frm(w);bar.pack(fill="x",padx=12)
    kind=_combo(bar,("Heim gegen Auswärts","Auswahl gegen früher","Zwei Einzelspiele"),25);kind.pack(side="left")
    labels=[f'{g["date"]} · {g["opponent"]} · {g.get("competition") or "—"}' for g in games]
    left=_combo(bar,labels,26);left.pack(side="left",padx=5)
    right=_combo(bar,labels,26);right.pack(side="left",padx=5)
    if len(games)>1:right.current(1)
    info=tk.StringVar()
    u.lbl(w,textvariable=info,size=10,color=z.TEAL,padx=12,pady=6).pack(fill="x")
    table=tree(w,u,(("metric","Kennzahl"),("value","A"),("other","B"),("delta","A − B"),("min","Belege A / B")),[])
    view={"a":"","b":"","rows":[]}
    def draw(_=None):
        use_games=kind.current()==2
        for c in (left,right):c.configure(state="readonly" if use_games and games else "disabled")
        scope=kind.current()
        if scope==0:
            aa,bb=a.venue(games,"Heim"),a.venue(games,"Auswärts"); x,y="Heim","Auswärts"
        elif scope==1:
            aa,bb=games,previous;x,y="Auswahl","Früher · gleiche Wettbewerbe"
        else:
            i,j=left.current(),right.current()
            aa,bb=([games[i]] if i>=0 else []),([games[j]] if j>=0 and i!=j else [])
            x,y=left.get(),right.get() if i!=j else "Anderes Spiel wählen"
        rows=a.comparison(aa,bb)
        view.update(a=x,b=y,rows=rows)
        info.set(f"A · {x} ({len(aa)})   /   B · {y} ({len(bb)})")
        table.delete(*table.get_children())
        def value(v):return v if isinstance(v,str) else num(v,3)
        for label,x,y,delta,n,m in rows:
            table.insert("","end",values=(label,value(x),value(y),value(delta),f"{n}/{m}"))
    def consult():
        coach({"A/B Mannschaft":{"Quelle":"Feste Spielberichte, deskriptiv", "A":view["a"],"B":view["b"],
              "Belege je Kennzahl":[[label,x,y,n,m] for label,x,y,_,n,m in view["rows"]]}})
    for c in (kind,left,right):c.bind("<<ComboboxSelected>>",draw)
    if edition.WITH_AI:
        u.btn(w,"Vergleich mit Leo",consult,True).pack(anchor="e",padx=12,pady=5)
    draw()
    return w


def project(d,u,season,journal,coach):
    from analysis_view import popup,num,tree
    w=popup(d,u,"Projekt 100 · Stürmer", "Liga-Werte aus dem Save · Restspiele und erwartete Restminuten sind deine Annahmen.")
    top=u.frm(w);top.pack(fill="x",padx=12)
    players=sorted(season,key=lambda p:(p.get("goals") or 0,p.get("minutes") or 0),reverse=True)
    target=_combo(top,[f'{p["name"]} · ID {p["id"]}' for p in players],29)
    target.pack(side="left")
    key="project-100:"+journal.career if journal else None
    entry=d.db.execute("select value from settings where key=?",(key,)).fetchone() if key else None
    values=json.loads(entry[0]) if entry else {}
    if values:
        ix=next((i for i,p in enumerate(players) if p["id"]==values.get("player")),0)
        if players:target.current(ix)
    boxes=[]
    for label,field,default in (("Torziel","goal","100"),("Restspiele","games",""),("Restminuten","minutes","")):
        u.lbl(top,label,9,z.MUTED,padx=5).pack(side="left")
        e=ttk.Entry(top,width=8);e.insert(0,str(values.get(field,default)));e.pack(side="left");boxes.append(e)
    message=tk.StringVar()
    u.lbl(w,textvariable=message,size=10,color=z.TEAL,padx=12,pady=6).pack(fill="x")
    t=tree(w,u,(("metric","Kennzahl"),("value","Liga / Szenario")),[])
    status={}
    def draw(_=None,save=False):
        status.clear();t.delete(*t.get_children())
        if target.current()<0:
            message.set("Keine Spieler-Ligawerte in diesem Save-Stand gelesen.");return
        p=players[target.current()]
        try:
            goal,games,minutes=(int(e.get().strip()) if e.get().strip() else None for e in boxes)
            result=a.project(p,goal,games,minutes)
        except ValueError as exc:
            message.set(str(exc));return
        status.update(result)
        message.set("Hochrechnung erst ab 450 gelesenen Minuten. Kein Versprechen, keine Pokaltore.")
        for label,value in result.items():
            t.insert("","end",values=(label,num(value,2)))
        if save and key and d.src==journal.src:
            with d.db:d.db.execute("insert or replace into settings values(?,?)",(key,json.dumps(
                     {"player":p["id"],"goal":boxes[0].get(),"games":boxes[1].get(),"minutes":boxes[2].get()})))
            message.set("Ziel und Annahmen beim Verein gespeichert.")
    u.btn(top,"Berechnen",draw,True).pack(side="left",padx=6)
    controls=u.frm(w);controls.pack(fill="x",padx=12,pady=5)
    u.btn(controls,"Ziel speichern",lambda:draw(save=True),state="normal" if key and players else "disabled").pack(side="left")
    def consult():
        draw()
        if status:
            coach({"Projekt 100":{"Spieler":players[target.current()]["name"],"Quelle":"FM-Ligawerte und ausdrücklich eingegebene Annahmen",
                                  "Rechnung":dict(status)}})
    if edition.WITH_AI:
        u.btn(controls,"Mit Leo besprechen",consult,True).pack(side="right")
    target.bind("<<ComboboxSelected>>",draw)
    for e in boxes:e.bind("<Return>",draw)
    draw()
    return w


def sources(d,u,games,season,record,coach):
    from analysis_view import popup,tree
    w=popup(d,u,"Datenbasis & Grenzen","Fest gelesene Spielstände, getrennte Aufzeichnung und berechnete Kennzahlen · keine Live-Verbindung.")
    rows=a.source_matrix(games,season,record)
    t=tree(w,u,(("name","Analyse"),("required","Benötigt"),("available","Vorhanden"),("limit","Grenze")),rows)
    for col,width in (("name",160),("required",265),("available",215),("limit",350)):t.column(col,width=width)
    if edition.WITH_AI:
        u.btn(w,"Datenbasis mit Leo prüfen",lambda:coach({"Datenanforderungen":[list(r) for r in rows]}),True).pack(anchor="e",padx=12,pady=5)
    return w


def heat(d,u,record,coach):
    from analysis_view import popup,pitch,canvas
    w=popup(d,u,"Heatmap · Phasenvergleich",
            record["date"]+" · abgeschlossene Aufzeichnung · Anteil der Positionsproben je Phase · gleiche Farbskala")
    menu=u.frm(w);menu.pack(fill="x",padx=10)
    side=_combo(menu,("Eigene Mannschaft","Gegner"),21);side.pack(side="left")
    player=_combo(menu,(),27);player.pack(side="left",padx=6)
    note=tk.StringVar()
    u.lbl(w,textvariable=note,size=10,color=z.MUTED,padx=10,pady=5).pack(fill="x")
    wrap=u.frm(w);wrap.pack(fill="both",expand=True,padx=10)
    for i in range(3):wrap.columnconfigure(i,weight=1,uniform="heats")
    wrap.rowconfigure(0,weight=1)
    ids=[];data={};plots=[]
    def side_key():return record["own"] if side.current()==0 else ("away" if record["own"]=="home" else "home")
    def draw(c,i):
        c.delete("all");ww,hh=c.winfo_width(),c.winfo_height()
        if ww<80 or hh<80 or not data:return
        xy,_,_=pitch(c,ww,hh)
        maps,counts,delta=data["values"]
        values=maps[i] if i<2 else delta
        if not (counts[i] if i<2 else delta is not None):
            c.create_text(ww/2,hh/2,text="Keine vergleichbaren Proben",fill=z.MUTED)
            return
        max_value=(max(abs(v) for v in delta.values()) if i==2 and delta else
                   max((v for cells in maps for v in cells.values()),default=0)) or 1
        for (x,y),value in values.items():
            ratio=min(1,abs(value)/max_value)**.5
            if ratio==0:continue
            base=(22,51,43);target=(0,229,212) if i<2 or value>0 else (255,82,107)
            color="#"+''.join(f'{round(k+(p-k)*ratio):02x}' for k,p in zip(base,target))
            c.create_rectangle(*xy(x/14,y/20),*xy((x+1)/14,(y+1)/20),fill=color,outline="")
        c.create_text(8,hh-5,text=f"Skalenmaximum {max_value*100:.1f} %",anchor="sw",fill=z.MUTED)
    for i,title in enumerate(("MIT BALL","OHNE BALL","DIFFERENZ · MB − OB")):
        panel=z.border(u.frm(wrap,z.PANEL));panel.grid(row=0,column=i,sticky="nsew",padx=4)
        z.tag(panel,u,title).pack(fill="x")
        plots.append(canvas(panel,lambda c,i=i:draw(c,i)))
    def redraw(_=None):
        who=ids[player.current()-1] if player.current()>0 else None
        maps,counts,delta=a.heat_compare(record,side_key(),who)
        data["values"]=maps,counts,delta
        note.set(f"{counts[0]} Proben mit Ball · {counts[1]} ohne Ball · Differenz: Türkis mehr mit Ball, Rosa mehr ohne Ball.")
        for i,c in enumerate(plots):draw(c,i)
    def switch(_=None):
        ids[:]=sorted({p[4] for p in record["frames"] if p[3]==side_key()})
        player.configure(values=["Alle Spieler",*[record["names"].get((side_key(),i),str(i)) for i in ids]])
        player.current(0);redraw()
    side.bind("<<ComboboxSelected>>",switch);player.bind("<<ComboboxSelected>>",redraw)
    def consult():
        _,counts,delta=data["values"]
        changes=sorted((delta or {}).items(),key=lambda x:abs(x[1]),reverse=True)[:5]
        coach({"Heatmap-Phasenvergleich":{"Datum":record["date"],"Mannschaft":side.get(),"Spieler":player.get(),
              "Proben mit/ohne Ball":counts,
              "Zelle (Spalte/Zeile) und Differenz Prozentpunkte":[[list(k),round(v*100,1)] for k,v in changes],
              "Skala":"Raster 14 × 20, Tor oben; Positionsproben, keine belegte Raumkontrolle."}})
    if edition.WITH_AI:
        u.btn(w,"Heatmaps mit Leo",consult,True).pack(anchor="e",padx=12,pady=6)
    switch()
    return w


def shots(d,u,record,coach):
    from analysis_view import popup,pitch,canvas,num,tree
    w=popup(d,u,"Schussstudio",record["date"]+" · Gemessener Startpunkt und Distanz zur Tormitte · kein Einzel-xG im Aufzeichnungsformat")
    bar=u.frm(w);bar.pack(fill="x",padx=10)
    side=_combo(bar,("Eigene Mannschaft","Gegner"),20);side.pack(side="left")
    player=_combo(bar,(),22);player.pack(side="left",padx=4)
    filters=_combo(bar,("Alle Abschlüsse","Tore","Aufs Tor","Daneben","Geblockt","Aluminium"),20)
    filters.pack(side="left")
    status=tk.StringVar();u.lbl(w,textvariable=status,size=10,color=z.TEAL,padx=10,pady=6).pack(fill="x")
    work=u.frm(w);work.pack(fill="both",expand=True)
    left=u.frm(work,z.PANEL);left.pack(side="left",fill="both",expand=True,padx=8)
    right=u.frm(work,z.PANEL);right.pack(side="right",fill="both",expand=True,padx=8)
    table=tree(right,u,(("name","Spieler"),("value","Ergebnis"),("other","Distanz m")),[])
    selected={};clicks={};ids=[];rows=[]
    colors={1:z.POSITIVE,2:z.MUTED,3:z.NEUTRAL,4:z.BLUE,5:z.OPPONENT}
    types=(None,1,4,2,5,3)
    def team():return record["own"] if side.current()==0 else ("away" if record["own"]=="home" else "home")
    def name(uid):return record["names"].get((team(),uid),str(uid))
    def plot(c):
        c.delete("all");clicks.clear();ww,hh=c.winfo_width(),c.winfo_height()
        if ww<60 or hh<60:return
        xy,_,_=pitch(c,ww,hh)
        active=table.selection()
        for ix,r in selected.items():
            x,y=xy(*r["start"]);rad=7 if ix in active else 4
            item=c.create_oval(x-rad,y-rad,x+rad,y+rad,fill=colors[r["type"]],outline=z.FACE if ix in active else "")
            clicks[item]=ix
    c=canvas(left,plot)
    def draw(_=None):
        p=ids[player.current()-1] if player.current()>0 else None
        wanted=types[filters.current()]
        rows[:]=[r for r in a.shot_rows(record,team(),p) if wanted is None or r["type"]==wanted]
        table.delete(*table.get_children());selected.clear()
        for r in rows[-350:]:
            ix=table.insert("","end",values=(name(r["player"]),r["outcome"],num(r["distance"])))
            selected[ix]=r
        status.set(f"{len(rows)} Abschlüsse mit Startpunkt. Gleiche Symbolgröße: kein xG je Schuss verfügbar.")
        plot(c)
    def switch(_=None):
        ids[:]=sorted({r["player"] for r in a.shot_rows(record,team())},key=name)
        player.configure(values=["Alle Spieler",*map(name,ids)]);player.current(0);draw()
    def click(event):
        hit=next((clicks[i] for i in reversed(c.find_overlapping(event.x-3,event.y-3,event.x+3,event.y+3)) if i in clicks),None)
        if hit:
            table.selection_set(hit);table.see(hit);plot(c)
    def consult():
        coach({"Schussstudio-Auswahl":{"Datum":record["date"],"Seite":side.get(),"Spieler":player.get(),
              "Ergebnisfilter":filters.get(),"Nachgewiesene Abschlüsse":len(rows),
              "Tore":sum(r["type"]==1 for r in rows),"Einzel-xG":None,
              "Beispiele":[[name(r["player"]),r["outcome"],round(r["distance"],1)] for r in rows[-8:]]}})
    side.bind("<<ComboboxSelected>>",switch)
    for box in (player,filters):box.bind("<<ComboboxSelected>>",draw)
    c.bind("<Button-1>",click);table.bind("<<TreeviewSelect>>",lambda _:plot(c))
    if edition.WITH_AI:
        u.btn(w,"Schussauswahl mit Leo",consult,True).pack(anchor="e",padx=12,pady=5)
    switch()
    return w


def shape(d,u,record,coach):
    from analysis_view import popup,pitch,canvas,num,tree
    w=popup(d,u,"Raumaufteilung",record["date"]+" · Nur Bilder mit elf erfassten Positionen · keine Raumkontrolle oder Formationszuweisung")
    bar=u.frm(w);bar.pack(fill="x",padx=10)
    side=_combo(bar,("Eigene Mannschaft","Gegner"),21);side.pack(side="left")
    phase=_combo(bar,("Alle Phasen","Mit Ball","Ohne Ball"),17);phase.pack(side="left",padx=5)
    body=u.frm(w);body.pack(fill="both",expand=True)
    left=u.frm(body,z.PANEL);left.pack(side="left",fill="both",expand=True,padx=8)
    right=u.frm(body,z.PANEL);right.pack(side="right",fill="both",expand=True,padx=8)
    t=tree(right,u,(("metric","Kennzahl"),("value","Wert")),[])
    result={}
    def team():return record["own"] if side.current()==0 else ("away" if record["own"]=="home" else "home")
    def draw(c):
        c.delete("all");ww,hh=c.winfo_width(),c.winfo_height()
        if ww<80 or hh<80:return
        xy,_,_=pitch(c,ww,hh)
        points=result.get("Einzelpositionen",{})
        if not points:
            c.create_text(ww/2,hh/2,text="Keine vollständigen Positionsbilder",fill=z.MUTED);return
        for uid,(x,y,n) in points.items():
            X,Y=xy(x,y)
            c.create_oval(X-4,Y-4,X+4,Y+4,fill=z.TEAL,outline="")
            label=record["names"].get((team(),uid),str(uid))
            c.create_text(X,Y+13,text=f"{label} · n={n}",fill=z.INK,font=("Segoe UI",8))
        X,Y=xy(*result["Schwerpunkt"])
        c.create_line(X-8,Y,X+8,Y,fill=z.NEUTRAL,width=2)
        c.create_line(X,Y-8,X,Y+8,fill=z.NEUTRAL,width=2)
    c=canvas(left,draw)
    def refresh(_=None):
        result.clear();result.update(a.shape(record,team(),(None,"ip","oop")[phase.current()]))
        t.delete(*t.get_children())
        for label,value in result.items():
            if label not in ("Schwerpunkt","Einzelpositionen"):t.insert("","end",values=(label,num(value)))
        draw(c)
    def consult():
        coach({"Raumaufteilung":{"Datum":record["date"],"Seite":side.get(),"Phase":phase.get(),
                 "Quelle":"Vollständige Positionsbilder der abgeschlossenen Aufzeichnung",
                 "Kennzahlen":{k:v for k,v in result.items() if k not in ("Schwerpunkt","Einzelpositionen")}}})
    for box in (side,phase):box.bind("<<ComboboxSelected>>",refresh)
    if edition.WITH_AI:
        u.btn(w,"Raumaufteilung mit Leo",consult,True).pack(anchor="e",padx=12,pady=5)
    refresh()
    return w

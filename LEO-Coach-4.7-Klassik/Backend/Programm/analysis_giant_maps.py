"""Full-size independent views for retained pass endpoints and FM heatmaps."""
from math import isfinite
import tkinter as tk
from tkinter import ttk
from fm_map_hover import get as hover
import zipper_theme as z
import analysis_route_views as route


def _valid(p):
    return isinstance(p,(list,tuple)) and len(p)==2 and all(type(v) in (float,int) and isfinite(v) and abs(v)<=1.2 for v in p)


def _rows(g,side):
    return [r for r in ((g.get('retained_events') or {}).get('passes') or {}).get(side,[])
            if r.get('counted') is True and _valid(r.get('start')) and _valid(r.get('end'))]


def endpoints(c,rows):
    from analysis_view import pitch
    from analysis_save_maps import pass_text
    c.delete('all');tip=hover(c);tip.set('')
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<80:return
    if not rows:
        c.create_text(w/2,h/2,text='Keine belegten Pass-Endpunkte für diese Auswahl.',fill=z.MUTED,font=('Segoe UI',13));return
    xy,_,_=pitch(c,w,h)
    screen=lambda p:xy((max(-1,min(p[0],1))+1)/2,(1-max(-1,min(p[1],1)))/2)
    hints={}
    for r in rows:
        k=c.create_line(*screen(r['start']),*screen(r['end']),fill=z.TEAL if r.get('completed') else z.OPPONENT,
                        width=1,activewidth=4,arrow='last',arrowshape=(5,6,2),tags=('saved-pass-endpoint',))
        hints[k]=f"{r.get('minute','—')}:{r.get('second',0):02d} · {r.get('outcome','—')}\n{pass_text([r])}\nAbspielpunkt → letzter gespeicherter XY-Punkt; keine Flugbahn."
    tip.set('Türkis: angekommen · Rosa: nicht angekommen',hints)


def open_tracking(d,u,capture):
    """No association with the selected Save: this window is sourced only by one archive."""
    own=capture.get("own")
    if own not in ("home","away"):
        raise ValueError("Keine eindeutige eigene Mannschaft in der Aufnahme.")
    other="away" if own=="home" else "home"
    game={"date":capture.get("date","—"),"opponent":capture["teams"][other].get("name","Gegner")}
    return open_big(d,u,game,None,"Heatmap",preset="Laufwege",capture=capture)


def open_big(d,u,game,packet,kind,side='own',preset=None,*,capture=None):
    if kind not in ('Passnetz','Heatmap'):raise ValueError('Unbekannte Kartenart')
    title='Archiv · Laufwege' if capture else 'Ballwechsel' if preset=='Ballwechsel' else 'Passlabor' if preset=='Passlabor' else 'Heatmap' if kind=='Heatmap' else 'Passkarte'
    w=tk.Toplevel(d.r,bg=z.BG);w.title('LEO Data Center · '+title+' groß')
    w.minsize(630,430)
    w.geometry(f'{min(1550,max(630,w.winfo_screenwidth()-32))}x{min(1120,max(430,w.winfo_screenheight()-85))}')
    def full():w.attributes('-fullscreen',not bool(w.attributes('-fullscreen')))
    def leave(_):
        if w.attributes('-fullscreen'):w.attributes('-fullscreen',False)
        else:w.destroy()
    w.bind('<F11>',lambda _:full());w.bind('<Escape>',leave)
    bar=tk.Frame(w,bg=z.PANEL);bar.pack(fill='x',padx=12,pady=8)
    tk.Label(bar,text=f"{title} · {game.get('date','—')} · {game.get('opponent','—')}",bg=z.PANEL,
             fg=z.INK,font=('Segoe UI',15,'bold')).pack(side='left',padx=9,pady=7)
    u.btn(bar,'Vollbild (F11)',full).pack(side='right',padx=6)
    from analysis_match_cards import source, drawing
    from analysis_save_maps import action_zones, label as player_name, network, render_flows, render_network, render_zones, rows_for, slot, render_lineup, player_summary, player_ring, participants, pass_text, report_pass_text
    from analysis_view import tree, num
    tabspec=(("Pässe","Spielernetz"),("Richtung","Passrichtung"),("Offensive","Offensive"),
             ("Abschlüsse","Abschlüsse"),("Defensive","Defensive"),("Standards","Standards"),
             ("Ballwechsel","Ballwechsel"),("Verluste","Ballverluste"),("Torfolgen","Torfolgen"),("Laufwege","Laufwege"))
    primary=("Spielernetz","Zonenwege","Einzelpässe (Auswahl)","Startelf") if kind=="Passnetz" else (
             "Alle Aktionen","Pässe","Schüsse","Flanken","Andere Aktionen","Ballwechsel","Startelf")
    if capture:
        tabspec=(("Laufwege", "Laufwege"),)
        primary=("Laufwege",)
    types=tuple(dict.fromkeys((*primary,*(v for _,v in tabspec))))
    mode=ttk.Combobox(bar,values=types,state="readonly",width=22)
    start_mode="Einzelpässe (Auswahl)" if preset=="Passlabor" else preset
    mode.current(types.index(start_mode) if start_mode in types else 0);mode.pack(side='right',padx=4)
    pick=ttk.Combobox(bar,state="readonly",width=23)
    match_tools=tk.Frame(w,bg=z.PANEL)
    u.lbl(match_tools,"Mannschaft",size=9,color=z.INK,bg=z.PANEL,padx=7).pack(side="left")
    scope=ttk.Combobox(match_tools,values=("Eigene Mannschaft","Gegner"),state="readonly",width=18)
    scope.current(0 if side=="own" else 1);scope.pack(side="left",padx=(0,8))
    if capture:
        match_tools.pack(fill="x",padx=12,pady=4)
        phase=ttk.Combobox(match_tools,values=("Alle Phasen","Mit Ball","Ohne Ball","Unbekannt"),state="readonly",width=16)
        part=ttk.Combobox(match_tools,values=("Gesamte Spur","Ausschnitt 1","Ausschnitt 2","Ausschnitt 3","Ausschnitt 4"),state="readonly",width=20)
        for widget in (phase,part):
            widget.current(0);widget.pack(side="left",padx=5,pady=4)
        u.btn(match_tools,"Auswahl aufheben",lambda:clear_pick()).pack(side="left",padx=5)
        u.lbl(match_tools,"Trikot auf dem Feld anklicken",size=9,color=z.MUTED,bg=z.PANEL,padx=10).pack(side="left")
    else:
        pick.pack(side="right",padx=4)
        match_tools.pack(fill="x",padx=12,pady=4)
        u.btn(match_tools,"Auswahl aufheben",lambda:clear_pick()).pack(side="left",padx=5)
        u.lbl(match_tools,"Trikot auf dem Feld anklicken",size=9,color=z.MUTED,bg=z.PANEL,padx=10).pack(side="left")
    legend=tk.Label(w,text='',bg=z.BG,fg=z.MUTED,justify='left',anchor='w',wraplength=1050)
    legend.pack(fill='x',padx=16,pady=(0,5))
    controls=ttk.Notebook(w,height=1)
    controls.pack(fill="x",padx=13,pady=(0,5))
    for title,_ in tabspec:controls.add(u.frm(controls),text=title)
    if mode.get() in [v for _,v in tabspec]:controls.select([v for _,v in tabspec].index(mode.get()))
    content=ttk.Panedwindow(w,orient="horizontal");content.pack(fill="both",expand=True,padx=12,pady=(0,12))
    left=z.border(u.frm(content,z.SIDE),z.EDGE)
    right=z.border(u.frm(content,z.PANEL),z.EDGE)
    content.add(left,weight=4);content.add(right,weight=2)
    c=tk.Canvas(left,bg=z.SIDE,highlightthickness=0,width=490)
    c.pack(fill='both',expand=True,padx=7,pady=7)
    z.tag(right,u,"PASSKARTE  /  SPIELER & WEGE" if kind=="Passnetz" else "AKTIONSZONEN  /  SPIELER & AKTIONEN").pack(anchor="w")
    summary=tk.StringVar()
    u.lbl(right,textvariable=summary,size=10,color=z.INK,bg=z.PANEL,padx=10,pady=4,wraplength=340).pack(fill="x")
    panel=ttk.Notebook(right);panel.pack(fill="both",expand=True,padx=7,pady=4)
    overview=u.frm(panel,z.PANEL);detailpane=u.frm(panel);squadpane=u.frm(panel)
    panel.add(overview,text="Übersicht");panel.add(detailpane,text="Details");panel.add(squadpane,text="Spieler")
    player_brief=u.frm(overview,z.PANEL);player_brief.pack(fill="x",padx=9,pady=(8,0))
    highlights=u.frm(overview,z.PANEL);highlights.pack(fill="x",padx=9,pady=8)
    listing=tree(detailpane,u,(("min","Minute"),("name","Spieler / Richtung"),("value","Zahl / Aktion")),[],height=8)
    squad=tree(squadpane,u,(("name","Spieler"),("played","Min."),("min","Rein"),("other","Pos.")),[],height=9)
    for col,pixels in (("name",150),("played",50),("min",55),("other",55)):
        squad.column(col,width=pixels,minwidth=38)
    u.lbl(squadpane,"Nur gespeicherte Spielerhistorie. Min. / Rein = Einsatzdauer / gespeicherte Eintrittsminute. Keine Ableitung der Startformation aus Passorten.",
          size=9,color=z.MUTED,padx=8,pady=5,wraplength=320).pack(fill="x")
    scope_values=[]
    selected_passes=None
    selected_goal=None
    detail_rows=[]
    timer=None
    def which_side():
        return 'own' if scope.current()==0 else 'other'
    def people():
        current=(game.get("event_players") or {}).get(which_side(),{})
        positions={p["id"]:p for p in game.get("players",[]) if p.get("side")==which_side()}
        return {key:row | ({"match_position":positions[row["id"]]["match_position"]}
                          if positions.get(row.get("id"),{}).get("match_position") else {}) for key,row in current.items()}
    def name(n):
        if isinstance(n,tuple):
            if n[0]=="track":
                return route.capture_players(capture,which_side()).get(n,{}).get("name") or f"Spieler {n[1]}"
            info=participants(game,which_side()).get(n)
            if info:return info[0]
            markers,_=route.field_markers(game,which_side())
            return markers.get(n,{}).get("name") or "Unbekannt"
        return player_name(people(),n) if slot(n) else "unbekannt"
    def focus():
        i=pick.current()
        return scope_values[i-1] if 0<i<=len(scope_values) else None
    def render_profile(player):
        for child in player_brief.winfo_children():child.destroy()
        if player is None:return
        report=player_summary(game,which_side(),player) if slot(player) else None
        head=z.border(u.frm(player_brief,z.DEEP),z.EDGE);head.pack(fill="x")
        z.tag(head,u,"SPIELER IM FOKUS").pack(anchor="w")
        u.lbl(head,name(player),14,z.INK,bg=z.DEEP,bold=True,padx=9).pack(anchor="w")
        report_row=participants(game,which_side()).get(player,("",None))[1]
        if report_row is None and isinstance(player,tuple) and player[0]=="uid":
            matches=[p for p in game.get("players",()) if p.get("side")==which_side() and str(p.get("id"))==player[1]]
            if len(matches)==1:report_row=matches[0]
        if summary0:=report_pass_text(report_row):
            u.lbl(head,summary0,9,z.INK,bg=z.DEEP,padx=9,wraplength=280).pack(anchor="w")
        if not report:return
        sent=[r for _,r in rows_for(game,which_side(),"Pässe",player)]
        u.lbl(head,pass_text(sent),9,z.INK,bg=z.DEEP,padx=9,wraplength=280).pack(anchor="w")
        chart=tk.Canvas(head,height=68,highlightthickness=0,bg=z.PANEL)
        chart.pack(fill="x",padx=7,pady=4)
        chart.bind("<Configure>",lambda _:player_ring(chart,report))
        xg="—" if report["xg"] is None else num(report["xg"],2)
        u.lbl(head,f'{report["shots"]} Abschlüsse  ·  {xg} xG ({report["xg_n"]}/{report["shots"]} belegt)',
              9,z.INK,bg=z.DEEP,padx=9,pady=3).pack(anchor="w")
        if report["zone"]:
            u.lbl(head,f'Häufigster Aktionsraum: {report["zone"]} ({report["zone_n"]})',9,z.MUTED,bg=z.DEEP,padx=9,pady=2).pack(anchor="w")
        if report["recipients"]:
            to,n=report["recipients"][0]
            u.lbl(head,f'Meistgespielt: {name(to)} · {n} angekommene Pässe',9,z.TEAL,bg=z.DEEP,padx=9,pady=4).pack(anchor="w")

    def fill(items):
        detail_rows[:]=list(items)
        listing.delete(*listing.get_children())
        for i,(minute,text,value,_) in enumerate(items[:100]):
            listing.insert("","end",iid=str(i),values=(minute,text,value))
        for child in highlights.winfo_children():child.destroy()
        if not items:
            u.lbl(highlights,"Spieler oder Ausschnitt auf der Karte wählen.",9,z.MUTED,bg=z.PANEL,padx=5,pady=9).pack(anchor="w")
            return
        peak=max((value for _,_,value,_ in items if type(value) is int),default=1)
        for minute,txt,value,_ in items[:6]:
            cell=z.border(u.frm(highlights,z.DEEP),z.EDGE);cell.pack(fill="x",pady=3)
            row=u.frm(cell,z.DEEP);row.pack(fill="x",padx=7,pady=3)
            u.lbl(row,txt,9,z.INK,bg=z.DEEP,wraplength=230).pack(side="left")
            u.lbl(row,str(value),10,z.TEAL,bg=z.DEEP,bold=True,padx=4).pack(side="right")
            if type(value) is int:
                meter=tk.Canvas(cell,height=3,bg=z.SIDE,highlightthickness=0)
                meter.pack(fill="x",padx=7,pady=(0,5))
                meter.bind("<Configure>",lambda e,v=value,m=peak:(
                    e.widget.delete("all"),e.widget.create_rectangle(0,0,e.width*v/max(1,m),3,fill=z.TEAL,outline="")))
        if len(items)>6:
            u.btn(highlights,f"Details öffnen · {len(items)}",lambda:panel.select(detailpane)).pack(anchor="e",pady=6)
    def path_detail(info, rows):
        nonlocal selected_passes
        selected_passes=rows
        summary.set(info.split("\n")[0]+" · "+pass_text(rows))
        fill([(shot_time(r),name(r.get("actor"))+" → "+name(r.get("receiver")),r.get("outcome","Pass"),[r])
              for r in sorted(rows,key=lambda a:a.get("clock",0))])
        panel.select(detailpane)
    def zone_detail(info, rows):
        from collections import Counter
        counts=Counter(k for k,_ in rows)
        summary.set(info+" · "+" · ".join(f"{n} {k}" for k,n in counts.most_common()))
        fill([(shot_time(r),name(r.get("actor")),r.get("type") if k=="Andere Aktionen" else r.get("result") or k,None)
              for k,r in sorted(rows,key=lambda a:a[1].get("clock",0))])
        panel.select(detailpane)
    def pick_node(n):
        if n in scope_values:
            pick.current(scope_values.index(n)+1)
            change()
    def select_goal(i):
        nonlocal selected_goal
        selected_goal=i
        panel.select(detailpane)
        schedule()
    def clear_pick():
        pick.current(0)
        change()
    def choose_row(_=None):
        if not listing.selection():return
        if mode.get()=="Torfolgen":
            select_goal(int(listing.selection()[0]));return
        if kind!="Passnetz":return
        i=int(listing.selection()[0])
        if i>=len(detail_rows):return
        minute,who,value,rows=detail_rows[i]
        if rows is not None:
            if len(rows)>1 or minute=="—":path_detail(who,rows)
            else:
                nonlocal selected_passes
                selected_passes=rows
            mode.current(2)
            draw()
    def lineup():
        return [r for r in game.get("players",[]) if r.get("side")==which_side()]
    def refresh_people():
        side=which_side()
        options=participants(game,side) if not capture else route.capture_players(capture,side)
        if not capture:
            for k,info in route.field_markers(game,side)[0].items():
                options.setdefault(k,(info["name"],None))
        scope_values[:]=list(options)
        labels=[name(k)+(f" [{k+1}]" if isinstance(k,int) else f" [{k[1]}]") for k in scope_values]
        pick.configure(values=("Alle Spieler",*labels))
        pick.current(0)
        squad.delete(*squad.get_children())
        for r in sorted(lineup(),
                        key=lambda r:(r.get("entered_at_minute") is None,r.get("entered_at_minute") or 0,r.get("name",""))):
            squad.insert("","end",values=(r.get("name","—"),num(r.get("minutes"),0),num(r.get("entered_at_minute"),0),
                                           r.get("match_position") or "—"))
    timer=None
    def track_select(n):
        pick_node(n)
    def mark_players(which,player):
        route.badges(c,route.field_markers(game,which)[0],player,pick_node)
    def pass_report(which, player, markers, historical, note):
        """Keep the field and the same match's available report visible without inventing passes."""
        from analysis_view import pitch
        from analysis_match_cards import share
        c.delete("all")
        width,height=c.winfo_width(),c.winfo_height()
        if min(width,height)>=50:
            pitch(c,width,height,studio=True)
            route.badges(c,markers,player,pick_node)
            c.create_text(width/2,9,text=note,anchor="n",width=width-24,fill=z.INK,
                          justify="center",tags=("pass-report-fallback",))
        team_stats=game.get(which) or {}
        lines=[]
        for title,key in (("Passversuche","passes_attempted"),("Angekommene Pässe","passes_completed")):
            value=team_stats.get(key)
            if type(value) in (int,float) and 0<=value<float("inf"):
                lines.append((title,num(value,0)))
        ratio=share(team_stats,"passes_completed","passes_attempted")
        if ratio:
            lines.append(("Passquote",num(100*ratio[0]/ratio[1],1)+" %"))
        if player is None:
            summary.set("Matchbericht · "+("Eigene Mannschaft" if which=="own" else "Gegner")+
                        ("\n"+" · ".join(f"{label}: {value}" for label,value in lines) if lines
                         else "\nKeine Passsummen im Matchbericht gespeichert."))
            fill([("—",label,value,None) for label,value in lines])
        else:
            report=participants(game,which).get(player,("",None))[1]
            summary.set(report_pass_text(report) or "Keine Passzahlen für diesen Spieler im Matchbericht.")
            fill([])
        legend.configure(text=("Trikots: belegte Matchpositionen der Startelf. " if historical else
                               "Trikots: Ø bestätigte Aktionsorte, keine Aufstellung. " if markers else
                               "Keine belegten Matchpositionen oder Aktionsorte. ")+
                         "Passsummen verraten weder Wege noch Empfänger.")
    def draw():
        nonlocal timer
        timer=None
        which=which_side()
        player=focus()
        render_profile(player)
        sheet=mode.get()
        if capture:
            who=route.capture_players(capture,which)
            wanted=(None,"MB","OB","unknown")[phase.current()]
            total,count=route.tracking(c,who,player,track_select,phase=wanted,part=part.current())
            label=f"{name(player)} · {count} von {total} gemessenen Segmenten im Ausschnitt" if player else "Spielertrikot auf dem Feld anklicken."
            summary.set(label if who else "Die Aufnahme enthält keine identifizierten Laufspuren für diese Seite.")
            legend.configure(text="Abgeschlossene FMMatchLens-Aufnahme · native Achsen · Türkis mit Ball / Rosa ohne Ball / Grau offen. Trikots = je letzter Messpunkt, keine synchrone Formation.")
            fill([])
            return
        markers,historical=route.field_markers(game,which)
        mapped=bool(markers)
        badge_hint=("Trikots: belegte Startelf-Positionsgruppen." if historical else "Trikots: Ø bestätigte Aktionsorte, keine Aufstellung.")
        pitch_pick=sheet in ("Spielernetz","Zonenwege","Einzelpässe (Auswahl)","Passrichtung","Laufwege")
        if mapped and pitch_pick:
            if pick.winfo_manager():pick.pack_forget()
        elif not pick.winfo_manager():
            pick.pack(side="right",padx=4)
        card=source(game,packet,kind,which)
        message=card[2]
        if isinstance(player,tuple) and pitch_pick and kind=="Passnetz" and sheet!="Laufwege":
            pass_report(which,player,markers,historical,"Keine eindeutig zugeordneten Einzelpässe für diesen Spieler.")
            return
        if isinstance(player,tuple) and sheet not in ("Startelf","Laufwege","Torfolgen"):
            from analysis_save_maps import blank
            blank(c,"Spieler im Matchbericht vorhanden. Keine eindeutig zugeordneten Einzelereignisse.")
            summary.set(report_pass_text(participants(game,which).get(player,("",None))[1]) or "Keine Passzahlen für diesen Spieler im Matchbericht.")
            legend.configure(text="Keine Lauf- oder Passwege aus Summen abgeleitet. "+badge_hint)
            if pitch_pick:mark_players(which,player)
            fill([])
            return
        direct={"Offensive","Abschlüsse","Defensive","Standards","Ballverluste","Ballwechsel"}
        if sheet in direct | {"Passrichtung","Torfolgen","Laufwege"}:
            from analysis_action_sheets import rows_for_sheet, groups, breakdown, pass_directions, draw_shots
            from analysis_save_maps import zone_name
            if sheet=="Laufwege":
                hits=route.event_trace(c,game,which,player,pick_node)
                summary.set(f"{hits} belegte Aktionsorte · keine Laufspur im Save belegt.")
                legend.configure(text="Punkte = einzelne Aktionen, keine Laufwege. Echte Spur unter Daten & Archive in einer abgeschlossenen Aufnahme öffnen; Trikot im Feld für Einzelauswahl. "+badge_hint)
                fill([])
                return
            if sheet=="Passrichtung":
                raw=_rows(game,which)
                picked=[r for r in raw if player is None or player in (r.get("actor"),r.get("receiver"))]
                if not picked:
                    pass_report(which,player,markers,historical,"Keine bestätigten Start- und Zielorte für diese Auswahl.")
                    return
                render_flows(c,picked,clicked=path_detail)
                mark_players(which,player)
                directions=pass_directions(picked)
                summary.set(f"{len(picked)} Pässe mit Start und Ende · Richtung relativ zum gegnerischen Tor")
                fill([("—",name,len(rows),rows) for name,rows in directions])
                legend.configure(text="Vorwärts, rückwärts, quer und diagonal · Trikot im Feld anklicken. Richtung ist keine FM-Kennzahl für progressive Pässe. "+badge_hint)
                return
            if sheet=="Torfolgen":
                goals=route.goal_rows(game,which,player)
                chosen=selected_goal
                if chosen is None and goals:
                    own_chains=[i for i,g in enumerate(goals) if g["side"]==which and g["chain"]]
                    chosen=own_chains[-1] if own_chains else len(goals)-1
                marked=goals[chosen] if chosen is not None and 0<=chosen<len(goals) else None
                route.goals(c,goals,which,marked,select_goal)
                score=f'{game.get("gf","—")}:{game.get("ga","—")}'
                status=f"{len(goals)} belegte Tore/Gegentore · Spielbericht {score}"
                if marked:
                    confirm=f'{len(marked["chain"])} belegte Zuspiele · {len(marked["errors"])} nativ verknüpfte Fehler'
                    status+=f' · {shot_time(marked["shot"])} ausgewählt: {confirm}.'
                summary.set(status)
                fill([(shot_time(g["shot"]),
                       ("Tor · " if g["side"]==which else "Gegentor · ")+
                       (f'{len(g["chain"])} belegte Zuspiele' if g["chain"] else "Aufbau offen"),
                       num(g["shot"].get("xg"),3)+" xG",None) for g in goals])
                if chosen is not None and str(chosen) in listing.get_children():listing.selection_set(str(chosen))
                legend.configure(text="Gold: Tor · Rosa: Gegentor. Klick zeigt gespeicherte Zuspiele, sofern verknüpft. Kein Fehlernachweis allein durch zeitliche Nähe.")
                return
            rows=rows_for_sheet(game,which,sheet,player)
            if sheet=="Abschlüsse":
                draw_shots(c,rows,clicked=zone_detail)
            else:
                render_zones(c,groups(rows),clicked=zone_detail)
            summary.set(f"{len(rows)} belegte Einträge · "+(" · ".join(f"{n} {cat}" for cat,n in breakdown(rows)[:3]) or "keine für diese Auswahl"))
            fill([("—",cat,n,None) for cat,n in breakdown(rows)])
            legend.configure(text={
                "Defensive":"Abwehraktionen an ihren Startorten. Laufwege ohne Ball gibt es in einer passenden Aufnahme.",
                "Offensive":"Schüsse, Flanken, Dribblings und gespeicherte Chancenpässe; keine geschätzten Ballbesitzketten.",
                "Standards":"Ausführungsorte; Erstkontakt und direkter Folgeschuss nur soweit belegt.",
                "Abschlüsse":"Schussort und Einzel-xG aus dem Save, sofern vollständig gespeichert.",
                "Ballwechsel":"Belegte Ballgewinne und -verluste. Druck und Folgeaktionen nur aus abgesicherten Aufnahmen.",
                "Ballverluste":"Nur gespeicherte Ballverlust-Ereignisse, nicht alle Fehlpässe als Ballverlust.",
            }[sheet])
            return
        if mode.get()=="Startelf":
            def from_lineup(uid):
                found=[k for k,(_,row) in participants(game,which).items() if row and str(row.get("id"))==str(uid)]
                n=found[0] if len(found)==1 else None
                if n is not None:
                    mode.current(0);pick_node(n)
            render_lineup(c,lineup(),clicked=from_lineup)
            summary.set("Gespeicherte Startelf: Positionen aus der Matchhistorie. Keine getrennten Formationen mit und ohne Ball.")
            panel.select(squadpane)
            legend.configure(text="Startelf · Klick auf einen zugeordneten Spieler öffnet dessen Auswahl")
            return
        if kind=="Passnetz":
            raw=[r for _,r in rows_for(game,which,"Pässe") if r.get("counted") is True]
            chosen=[r for r in raw if player is None or player in (r.get("actor"),r.get("receiver"))]
            if mode.current()==2:
                focus_rows=selected_passes if selected_passes is not None else chosen
                drawable=[r for r in focus_rows if _valid(r.get("start")) and _valid(r.get("end"))]
                if not drawable:
                    pass_report(which,player,markers,historical,"Keine Einzelpässe mit Start- und Zielort für diese Auswahl.")
                    return
                endpoints(c,drawable[:24])
                mark_players(which,player)
                if selected_passes is None:
                    path_detail(name(player) if player is not None else "Mannschaft · Passauswahl",focus_rows)
                message=(f'{min(24,len(drawable))} von {len(focus_rows)} belegten Passversuchen grafisch · '
                         f'{len(drawable)} mit Start und Ende · Doppelklick auf eine Zeile für den Einzelpass · '+badge_hint)
                legend.configure(text=message)
                return
            if mode.current()==1:
                if not chosen:
                    pass_report(which,player,markers,historical,"Keine Einzelpässe für diese Auswahl gespeichert.")
                    return
                render_flows(c,chosen,clicked=path_detail)
                mark_players(which,player)
                message="Bis zu acht meistgenutzte Zonenwege · Richtung von Start- zu Zielzone · "+badge_hint
                summary.set(f'{len(chosen)} gezählte Pässe · auch Fehlpässe, wenn ein Endpunkt belegt ist')
                from analysis_save_maps import zone_flows, zone_name
                links,_=zone_flows(chosen)
                fill([("—",f"{zone_name(a)} → {zone_name(b)}",len(v),v) for (a,b),v in links])
            elif card[0]=="native_pass" and player is None and not raw:
                drawing(c,card,stats=game.get(which))
                summary.set("FM hat das Netz für dieses Spiel geliefert. Für Einzelereignisse Zonenwege oder einen Spieler wählen.")
                fill([])
            else:
                net=network(raw,people())
                if net["total"]:
                    render_network(c,net,player=player,clicked=path_detail,clicked_player=pick_node,maximum=12)
                    summary.set(f'{net["named"]}/{len(net["players"])} Spieler namentlich bestätigt · {net["total"]} angekommene Pässe mit belegtem Empfänger insgesamt')
                    message="Spielerpunkte = Ø gemessene Passorte, keine Startformation · Linienstärke = Anzahl Pässe"
                    fill([("—",name(a)+" → "+name(b),pass_text(net["attempted"].get((a,b),rows)),net["attempted"].get((a,b),rows)) for (a,b),rows in net["links"]
                          if player is None or player in (a,b)])
                elif chosen:
                    render_flows(c,chosen,clicked=path_detail)
                    summary.set("Keine eindeutigen Empfänger im gewählten Ausschnitt; Zonenwege statt Spielernetz.")
                    from analysis_save_maps import zone_flows,zone_name
                    links,_=zone_flows(chosen)
                    fill([("—",f"{zone_name(a)} → {zone_name(b)}",len(v),v) for (a,b),v in links])
                else:
                    pass_report(which,player,markers,historical,
                                "Keine belegten Einzelpässe oder Passverbindungen für diese Auswahl.")
                    return
        else:
            category=mode.get() if mode.current()>0 else None
            if card[0]=="native_heat" and player is None and not category:
                drawing(c,card,stats=game.get(which));summary.set("Geprüfte FM-Ortsverteilung. Für belegte Aktionen einen Spieler oder eine Aktionsart wählen.")
                fill([])
            else:
                groups=action_zones(game,which,category,player)
                render_zones(c,groups,clicked=zone_detail)
                message=("Ballgewinne und -verluste aus dem Save. Drucknähe und Folgeaktionen brauchen eine belegte Aufnahme."
                         if category=="Ballwechsel" else
                         "Aktionsdichte aus gespeicherten Startorten · kein Nachweis der Laufwege oder Aufenthaltsdauer")
                summary.set(f'{sum(len(v) for v in groups.values())} belegte Aktionen · Bereich anklicken')
                from analysis_save_maps import zone_name
                fill([("—",zone_name(key),len(rows),None) for key,rows in sorted(groups.items(),key=lambda kv:-len(kv[1]))])
        legend.configure(text=message)
    def schedule(_=None):
        nonlocal timer
        if timer is not None:w.after_cancel(timer)
        timer=w.after(40,draw)
    def change(_=None):
        nonlocal selected_passes,selected_goal
        selected_passes=None;selected_goal=None
        schedule()
    def change_side(_=None):
        refresh_people()
        change()
    c.bind("<Configure>",schedule)
    scope.bind("<<ComboboxSelected>>",change_side)
    pick.bind("<<ComboboxSelected>>",change)
    if capture:
        for widget in (phase,part):widget.bind("<<ComboboxSelected>>",schedule)
    def select_tab(_=None):
        index=controls.index("current")
        selected=tabspec[index][1]
        if preset=="Ballwechsel" and mode.get()=="Ballwechsel" and selected=="Spielernetz":
            return
        if selected!=mode.get():
            mode.set(selected)
            schedule()
    from tk_lifetime import Lifetime
    life=Lifetime(w)
    life.after(None,lambda:controls.bind("<<NotebookTabChanged>>",select_tab))
    def select_mode(_=None):
        labels=[v for _,v in tabspec]
        if mode.get() in labels:controls.select(labels.index(mode.get()))
        schedule()
    mode.bind("<<ComboboxSelected>>",select_mode)
    listing.bind("<Double-1>",choose_row)
    refresh_people()
    def cancel(event):
        if event.widget is w and timer is not None:w.after_cancel(timer)
    w.bind('<Destroy>',cancel,add='+');schedule()
    return w


def scene_status(game, side):
    data = game.get("retained_events") or {}
    people = game.get("event_players", {}).get(side,{})
    actors = {r["actor"] for group in (data.get("shots"), data.get("passes"),
              data.get("actions"), game.get("retained_crosses"))
              for r in (group or {}).get(side,[]) if r["actor"]!=255}
    linked = sum(str(i) in people for i in actors)
    def state(present, verified):
        return "geprüft" if verified else "vorhanden, ungeprüft" if present else "fehlt"
    return [
        ("Bericht", state(game.get(side), bool(game.get(side) and data))),
        ("Ereignisse", state(data, bool(data))),
        ("Pfade", state(game.get("event_paths"), False)),
        (f"Spieler {linked}/{len(actors)}", state(actors, bool(actors and linked==len(actors)))),
    ]


def shot_time(row):
    if row.get("added"):
        return f'{row["period_end"]}+{row["added"]}′'
    return f'{row["minute"]}′'


def scene_rows(game, side, mode):
    data = game.get("retained_events") or {}
    passes = data.get("passes",{}).get(side,[])
    crosses = game.get("retained_crosses",{}).get(side,[])
    shots = data.get("shots",{}).get(side,[])
    if mode=="Tore":
        rows = [s for s in shots if s["result"]=="Tor"]
    elif mode=="Schüsse":
        rows = shots
    elif mode=="Pässe":
        rows = [p for p in passes if p["counted"]]
    elif mode=="Flanken":
        rows = crosses
    else:
        rows = [p for p in passes+crosses if p["restart"]!="Offenes Spiel"]
    return sorted(rows,key=lambda r:r["clock"])


def open_scenes(d,u,game):
    import time
    from analysis_view import pitch, tree, num
    from analysis_crosses import supply_comparison
    source = "Ereignisarchiv" if game.get("scene_source") else "FM-Save"
    w = tk.Toplevel(d.r,bg=z.BG)
    w.title("Tor-Werkstatt · "+game["opponent"])
    w.geometry(f"{min(1480,max(900,w.winfo_screenwidth()-70))}x{min(920,max(660,w.winfo_screenheight()-90))}")
    w.minsize(890,640)
    w.bind("<Escape>",lambda _:w.destroy())
    theme=ttk.Style(w)
    theme.configure("Scene.Treeview",background=z.SIDE,fieldbackground=z.SIDE,foreground=z.INK,rowheight=34,borderwidth=0)
    theme.configure("Scene.Treeview.Heading",background=z.EDGE,foreground=z.INK)
    theme.map("Scene.Treeview",background=[("selected",z.LIGHT)],foreground=[("selected",z.INK)])
    theme.configure("Scene.TNotebook",background=z.PANEL,borderwidth=0)
    theme.configure("Scene.TNotebook.Tab",background=z.PANEL,foreground=z.MUTED,padding=(11,6))
    theme.map("Scene.TNotebook.Tab",background=[("selected",z.LIGHT)],foreground=[("selected",z.INK)])
    hero=z.border(u.frm(w,z.DEEP),z.EDGE);hero.pack(fill="x",padx=14,pady=(12,7))
    heading=u.frm(hero,z.DEEP);heading.pack(side="left",fill="x",expand=True)
    z.tag(heading,u,"LEO STUDIO  /  SZENENANALYSE").pack(anchor="w")
    u.lbl(heading,"Tor-Werkstatt",22,bg=z.DEEP,bold=True,padx=10).pack(anchor="w")
    u.lbl(heading,f'{game["date"]}  ·  {game["opponent"]}  ·  {source}',9,z.MUTED,bg=z.DEEP,padx=10,pady=5).pack(anchor="w")
    score=u.frm(hero,z.DEEP);score.pack(side="right",padx=15)
    u.lbl(score,f'{num(game.get("gf"),0)}  :  {num(game.get("ga"),0)}',29,z.TEAL,bg=z.DEEP,bold=True).pack()
    u.lbl(score,"EIGENE  /  GEGNER",8,z.MUTED,bg=z.DEEP).pack()
    u.btn(score,"Weitere Karten ↗",lambda:open_big(d,u,game,None,"Heatmap")).pack(pady=(3,5))
    controls = u.frm(w,z.PANEL)
    controls.pack(fill="x",padx=14,pady=(0,5))
    team = ttk.Combobox(controls,state="readonly",values=("Eigene Mannschaft","Gegner"),width=19)
    mode = ttk.Combobox(controls,state="readonly",values=("Tore","Schüsse","Pässe","Flanken","Standards"),width=14)
    for picker in (team,mode):
        picker.current(0)
        picker.pack(side="left",padx=5,pady=5)
    lights = u.frm(controls,z.PANEL)
    lights.pack(side="right",padx=3)
    split = ttk.Panedwindow(w,orient="horizontal")
    split.pack(fill="both",expand=True,padx=14,pady=(0,12))
    left=z.border(u.frm(split,z.SIDE),z.EDGE)
    panel = z.border(u.frm(split,z.PANEL),z.EDGE)
    split.add(left,weight=4)
    split.add(panel,weight=3)
    fieldbar=u.frm(left,z.SIDE);fieldbar.pack(fill="x",padx=5,pady=4)
    z.tag(fieldbar,u,"01  /  SZENENFELD").pack(side="left")
    play=u.btn(fieldbar,"▶  Ablauf abspielen",lambda:play_scene(),True)
    play.pack(side="right",padx=4)
    field = tk.Canvas(left,bg=z.SIDE,highlightthickness=0,width=490)
    field.pack(fill="both",expand=True,padx=10,pady=(0,3))
    u.lbl(left,"Türkis: Kontakt belegt  ·  Gelb gestrichelt: offen  ·  Ablauf zeigt Pfeile, keine Ballflugbahn",
          8,z.MUTED,bg=z.SIDE,padx=8,pady=3).pack(anchor="w")
    z.tag(left,u,"02  /  xG-ZEITLEISTE · MARKER ANKLICKEN").pack(anchor="w")
    chart = tk.Canvas(left,bg=z.PANEL,height=103,highlightthickness=0)
    chart.pack(fill="x",padx=9,pady=(0,8))
    spotlight=z.border(u.frm(panel,z.DEEP),z.EDGE);spotlight.pack(fill="x",padx=9,pady=9)
    z.tag(spotlight,u,"03  /  AKTUELLE SZENE").pack(anchor="w")
    line=u.frm(spotlight,z.DEEP);line.pack(fill="x",padx=9)
    keyminute,keytitle,keyxg=tk.StringVar(),tk.StringVar(),tk.StringVar()
    u.lbl(line,textvariable=keyminute,size=20,color=z.TEAL,bg=z.DEEP,bold=True).pack(side="left")
    u.lbl(line,textvariable=keytitle,size=12,color=z.INK,bg=z.DEEP,bold=True,padx=8,wraplength=275).pack(side="left")
    u.lbl(line,textvariable=keyxg,size=13,color=z.NEUTRAL,bg=z.DEEP,bold=True).pack(side="right")
    detail = tk.StringVar()
    explanation=u.lbl(spotlight,textvariable=detail,size=10,bg=z.DEEP,padx=9,pady=7,wraplength=390)
    explanation.pack(fill="x")
    spotlight.bind("<Configure>",lambda e:explanation.configure(wraplength=max(100,e.width-21)))
    notebook=ttk.Notebook(panel,style="Scene.TNotebook");notebook.pack(fill="both",expand=True,padx=8,pady=(0,8))
    scene_overview=u.frm(notebook,z.PANEL);actions=u.frm(notebook,z.PANEL);assess=u.frm(notebook,z.PANEL)
    notebook.add(scene_overview,text="Szenen");notebook.add(actions,text="Details");notebook.add(assess,text="Zuspielvergleich")
    z.tag(scene_overview,u,"DIE WICHTIGSTEN SZENEN").pack(anchor="w")
    scene_picks=u.frm(scene_overview,z.PANEL);scene_picks.pack(fill="x",padx=9,pady=4)
    z.tag(actions,u,"MINUTE · SPIELER · AKTION · EINZEL-xG").pack(anchor="w")
    listing = tree(actions,u,(("min","Minute"),("name","Spieler"),("kind","Aktion"),("value","xG")),[],height=6)
    comparison = tree(assess,u,(("metric","Zuspiel"),("n","Versuche"),("shots","Direkt"),("value","xG (Anzahl)")),[],height=6)
    for widget in (listing,comparison):
        widget.configure(style="Scene.Treeview")
    u.lbl(assess,"Nur dieselbe Partie und Seite. Standards können auch Flanken sein. Gezählt wird nur ein eindeutig verknüpfter Direktschuss.",size=9,color=z.MUTED,bg=z.PANEL,padx=8,pady=5,wraplength=410).pack(fill="x")
    rows = []
    replay={"time":None,"tick":None,"index":None,"step":1.0}

    def stop_replay():
        if replay["tick"] is not None:
            w.after_cancel(replay["tick"])
        replay.update(time=None,tick=None,index=None,step=1.0)

    def play_scene():
        stop_replay()
        picked=listing.selection()
        if not picked:
            return
        index=int(picked[0])
        row=rows[index]
        n=max(1,len(row.get("supply_ids") or ()))
        if not row.get("supply_ids") and not _valid(row.get("end")):
            return
        replay.update(time=time.monotonic(),index=index,step=0.0)
        def cadence():
            replay["tick"]=None
            if not w.winfo_exists():
                return
            delta=time.monotonic()-replay["time"]
            replay["step"]=min(1.0,delta/(.36*n+.2))
            draw()
            if replay["step"]<1:
                replay["tick"]=w.after(16,cadence)
            else:
                replay["index"]=None
        cadence()

    def change_selection(_=None):
        stop_replay()
        draw()

    def side():
        return "own" if team.current()==0 else "other"

    def person(slot):
        player = game.get("event_players",{}).get(side(),{}).get(str(slot))
        return player["name"] if player else f"Slot {slot+1}" if slot!=255 else "unbekannt"

    def choose(index):
        listing.selection_set(str(index))
        listing.see(str(index))

    def select_shot(event):
        mode.set("Schüsse")
        refresh()
        for i,r in enumerate(rows):
            if r["event"]==event:
                choose(i)
                break

    def timeline(_=None):
        chart.delete("all")
        shots = scene_rows(game,side(),"Schüsse")
        if not shots or any(r.get("xg") is None for r in shots):
            chart.create_text(12,40,anchor="w",text="Kein vollständiger Einzel-xG-Verlauf",fill=z.MUTED)
            return
        total = sum(r["xg"] for r in shots)
        width=chart.winfo_width()
        if width<70:
            return
        chart.create_text(12,13,anchor="w",text=f"{num(total,2)} xG kumuliert   ·   Gold = Tor",fill=z.INK,font=("Segoe UI",9,"bold"))
        last=max(1,max((r["clock"] for r in shots),default=1))
        x,y=15,78
        running=0
        points=[(x,y)]
        marks=[]
        for shot in shots:
            running+=shot["xg"]
            nx=15+(width-33)*shot["clock"]/last
            ny=78-48*running/max(total,.01)
            points.extend(((nx,y),(nx,ny)))
            marks.append((nx,ny,shot))
            x,y=nx,ny
        chart.create_line(15,78,width-18,78,fill=z.EDGE)
        flat=[coord for pair in [(15,78),*points,(x,78)] for coord in pair]
        chart.create_polygon(*flat,fill="#183943",outline="")
        chart.create_line(*(coord for pair in points for coord in pair),fill=z.TEAL,width=2)
        chart.create_text(15,94,anchor="w",text="Anpfiff",fill=z.MUTED,font=("Segoe UI",7))
        chart.create_text(width-18,94,anchor="e",text=f'Letzter Abschluss · {shot_time(shots[-1])}',fill=z.MUTED,font=("Segoe UI",7))
        for nx,ny,shot in marks:
            goal=shot["result"]=="Tor"
            radius=6 if goal else 4
            dot=chart.create_oval(nx-radius,ny-radius,nx+radius,ny+radius,
                fill=z.NEUTRAL if goal else z.TEAL,outline=z.DARK,width=1,activefill=z.INK,tags="shot-point")
            chart.tag_bind(dot,"<Button-1>",lambda _,eid=shot["event"]:select_shot(eid))
    def draw(_=None):
        field.delete("all")
        width,height = field.winfo_width(),field.winfo_height()
        if min(width,height)<70:
            return
        xy,_,_ = pitch(field,width,height,studio=True)
        def place(pt):
            return xy((pt[0]+1)/2,(1-pt[1])/2)
        picked = listing.selection()
        index = int(picked[0]) if picked else -1
        if not 0<=index<len(rows):
            play.configure(state="disabled")
            keyminute.set("–");keytitle.set("Keine Szene");keyxg.set("")
            detail.set("Für diese Ansicht liegt keine belegte Szene vor.")
            return
        r = rows[index]
        supplies = {q["id"]:q for q in scene_rows(game,side(),"Pässe")+scene_rows(game,side(),"Flanken")+scene_rows(game,side(),"Standards")}
        chain = [supplies[i] for i in r.get("supply_ids",[]) if i in supplies]
        for i,q in enumerate(rows):
            if not _valid(q.get("start")):
                continue
            x,y = place(q["start"])
            mark = field.create_oval(x-3,y-3,x+3,y+3,fill=z.MUTED,activefill=z.INK)
            field.tag_bind(mark,"<Button-1>",lambda _,n=i:choose(n))
        path=chain or [r]
        active=replay["index"]==index
        portion=replay["step"] if active else 1.0
        play.configure(state="normal" if any(_valid(q.get("end")) for q in path) else "disabled")
        for i,q in enumerate(path,1):
            fraction=min(1.,max(0.,portion*(len(path)+.33)-(i-1)))
            if fraction<=0 or not (_valid(q.get("start")) and _valid(q.get("end"))):
                continue
            x0,y0=place(q["start"]);x1,y1=place(q["end"])
            x1,y1=x0+(x1-x0)*fraction,y0+(y1-y0)*fraction
            if ((x1-x0)**2+(y1-y0)**2)**.5<3:continue
            confirmed=bool(q.get("contact"))
            color=z.TEAL if confirmed else z.NEUTRAL
            field.create_line(x0,y0,x1,y1,width=8,fill="#12252d",capstyle="round")
            field.create_line(x0,y0,x1,y1,arrow="last",arrowshape=(14,17,6),width=3,capstyle="round",
                              fill=color,dash=() if confirmed else (7,5),tags=("scene-pass-arrow",))
            field.create_oval(x0-8,y0-8,x0+8,y0+8,fill=z.DEEP,outline=color,width=2)
            field.create_text(x0,y0,text=str(i),fill=z.INK,font=("Segoe UI",8,"bold"),tags=("scene-arrow-order",))
        if _valid(r.get("start")) and (not active or portion>=.94):
            x,y=place(r["start"])
            hue=z.OPPONENT if "xg" in r else z.INK
            field.create_oval(x-11,y-11,x+11,y+11,outline=hue,width=2,tags=("scene-active-marker",))
            if "xg" in r:
                field.create_oval(x-4,y-4,x+4,y+4,fill=hue,outline="")
        keyminute.set(shot_time(r))
        keytitle.set(person(r["actor"])+"  ·  "+r.get("result",r.get("restart","")))
        keyxg.set(num(r.get("xg"),3)+" xG" if r.get("xg") is not None else "")
        lines=[]
        if chain:
            lines.append(" → ".join(q["kind"]+" "+person(q["actor"]) for q in chain))
            if r.get("assist_marker"):
                lines.append("Nativer Vorlagenmarker am letzten Zuspiel")
            if "reconciled_supply" in r:
                lines.append("Mit Vorlagenzahl abgeglichen · "+person(r["reconciled_supply"]))
        if "restart" in r:
            contact = r.get("contact")
            lines.append("Kontakt · "+person(contact["actor"]) if contact else "Erster Kontakt offen")
            if contact and contact.get("shot"):
                lines.append("Direkter Abschluss · "+num(contact["shot"]["xg"],3)+" xG")
        detail.set("\n".join(lines) or "Angriff nach oben. Marker zeigt den gespeicherten Aktionsort.")

    def refresh(_=None):
        stop_replay()
        for child in lights.winfo_children():
            child.destroy()
        for label,status in scene_status(game,side()):
            color = {"geprüft":z.TEAL,"fehlt":z.MUTED}.get(status,z.NEUTRAL)
            tag=z.border(u.frm(lights,z.DEEP),z.EDGE);tag.pack(side="left",padx=2)
            compact={"geprüft":"✓","fehlt":"–","vorhanden, ungeprüft":"?"}[status]
            u.lbl(tag,compact+" "+label,8,color,bg=z.DEEP,padx=5,pady=3).pack()
        rows[:] = scene_rows(game,side(),mode.get())
        for child in scene_picks.winfo_children():child.destroy()
        shortlist=[(i,r) for i,r in enumerate(rows) if r.get("result")=="Tor"] or list(enumerate(rows))
        for i,r in shortlist[:6]:
            text=shot_time(r)+"   "+person(r["actor"])+"  ·  "+r.get("result",r.get("outcome","Aktion"))
            if r.get("xg") is not None:text+="  ·  "+num(r["xg"],3)+" xG"
            u.btn(scene_picks,text,lambda i=i:choose(i)).pack(fill="x",pady=2)
        if len(rows)>len(shortlist[:6]):
            u.btn(scene_picks,f"Details öffnen · {len(rows)} Szenen",lambda:notebook.select(actions)).pack(anchor="e",pady=6)
        listing.delete(*listing.get_children())
        for i,r in enumerate(rows):
            listing.insert("","end",iid=str(i),values=(shot_time(r),person(r["actor"]),
                           r.get("result",r.get("outcome")),num(r.get("xg"),3)))
        if rows:
            choose(0)
        comparison.delete(*comparison.get_children())
        if game.get("retained_events"):
            passes = game["retained_events"]["passes"][side()]
            for label,n,count,coverage,xg in supply_comparison(passes,scene_rows(game,side(),"Flanken")):
                comparison.insert("","end",values=(label,n,count,f"{num(xg,3)} ({coverage})"))
        timeline()
        draw()
    for picker in (team,mode):
        picker.bind("<<ComboboxSelected>>",refresh)
    listing.bind("<<TreeviewSelect>>",change_selection)
    w.bind("<Destroy>",lambda e:stop_replay() if e.widget is w else None,add="+")
    field.bind("<Configure>",draw)
    chart.bind("<Configure>",timeline)
    refresh()
    return w

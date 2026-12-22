"""Native, click-to-enlarge football analysis. Saved records only."""

import studio_edition as edition
import queue
import threading
import tkinter as tk
from tkinter import filedialog,simpledialog,ttk

import analysis_data as data
import analysis_record as spatial
import analysis_match_cards as match_cards
import analysis_derived as derived
import analysis_expert as expert
import analysis_defense as defense
import analysis_history as history
import analysis_save_stats as save_stats
import analysis_save_view as save_view
import analysis_advanced as advanced
import analysis_advanced_view as studios
import career_bus as bus
import team_source as teams
import team_view as view

import zipper_theme as z
import data_center_workspace as workspace
import data_center_model as dc_model
DARK=z.PANEL; DEEP=z.BG; LINE=z.LINE; WHITE=z.INK
MINT=z.TEAL; BLUE=z.OPPONENT; AMBER=z.NEUTRAL; MUTED=z.MUTED
OVERVIEW=5
LIVE=6
def num(x,prec=1):
    if x is None:return "—"
    if type(x) is int:return f"{x:,}".replace(",",".")
    return f"{x:.{prec}f}".replace(".",",")

def block(w,text,font=10,*,color=WHITE,bg=DARK,bold=False):
    return tk.Label(w,text=text,font=("Segoe UI",font,"bold" if bold else "normal"),fg=color,bg=bg,
                    anchor="w",justify="left",padx=12,pady=4)

def tree(host,u,cols,rows,*,height=12):
    frame=u.frm(host,u.PANEL);frame.pack(fill="both",expand=True,padx=12,pady=8)
    t=ttk.Treeview(frame,columns=tuple(k for k,_ in cols),show="headings",height=height)
    widths={"value":110,"other":110,"name":210,"metric":285,"side":105,"min":68}
    for k,title in cols:t.heading(k,text=title);t.column(k,width=widths.get(k,102),minwidth=55)
    for row in rows:t.insert("","end",values=row)
    sb=ttk.Scrollbar(frame,orient="vertical",command=t.yview);t.configure(yscrollcommand=sb.set)
    sb.pack(side="right",fill="y");t.pack(side="left",fill="both",expand=True)
    return t

def popup(d,u,title,line):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO Analyse · "+title)
    sw,sh=w.winfo_screenwidth(),w.winfo_screenheight()
    w.geometry(f"{min(1200,sw-50)}x{min(820,sh-85)}")
    w.minsize(630,430);w.bind("<Escape>",lambda _:w.destroy())
    h=tk.Frame(w,bg=DARK);h.pack(fill="x",padx=10,pady=9)
    block(h,title,21,bold=True).pack(fill="x")
    block(h,line,9,color=MUTED).pack(fill="x")
    return w
def capture_view(d,u,c,*,parent=None,path=None,signature=None):
    teams = c['teams']
    home,away = teams['home'],teams['away']
    title = f"FMMatchLens · {home['name']} {home['goals']} : {away['goals']} {away['name']}"
    subtitle=f"{c['date']}  ·  {c['frames']:,} Frames  ·  {c['positions']:,} Positionen  ·  {len(c['events'])} Ereignisse  ·  getrennt vom Save"
    w=parent if parent is not None else popup(d,u,title,subtitle)
    if parent is not None:
        block(w,title,16,bold=True).pack(fill="x")
        block(w,subtitle,9,color=MUTED).pack(fill="x")
    if c.get("own") in ("home", "away"):
        def tracking():
            from analysis_giant_maps import open_tracking
            return open_tracking(d,u,c)
        u.btn(w,"Laufwege auf dem Feld ↗",tracking,True).pack(anchor="e",padx=12,pady=4)
    tabs = ttk.Notebook(w)
    tabs.pack(fill="both",expand=True,padx=10,pady=8)

    def tab(name):
        page = u.frm(tabs)
        tabs.add(page,text=name)
        return page

    def note(page,text):
        u.lbl(page,text,10,padx=10,pady=6,wraplength=930).pack(fill="x")

    def table(page,labels,rows):
        # Archived events may contain thousands of records. Page visible rows only;
        # the summary and API continue to use every validated event.
        controls=u.frm(page);controls.pack(fill="x",padx=12)
        caption=tk.StringVar()
        u.lbl(controls,textvariable=caption,size=9,color=z.MUTED).pack(side="left")
        table_obj=tree(page,u,[(str(i),v) for i,v in enumerate(labels.split('|'))],[])
        off=0;limit=150
        def page_at(delta=0):
            nonlocal off
            last=max(0,(len(rows)-1)//limit)*limit
            off=min(last,max(0,off+delta*limit))
            table_obj.delete(*table_obj.get_children())
            for row in rows[off:off+limit]:table_obj.insert("","end",values=row)
            caption.set(f"{off+1 if rows else 0}–{min(len(rows),off+limit)} / {len(rows)} Datensätze")
        if len(rows)>limit:
            u.btn(controls,"‹",lambda:page_at(-1)).pack(side="right",padx=4)
            u.btn(controls,"›",lambda:page_at(1)).pack(side="right",padx=4)
        page_at()
        return table_obj

    digest=tab("Übersicht")
    z.tag(digest,u,"SPIELBILD  /  WAS DIE AUFNAHME BELEGT").pack(anchor="w",padx=8)
    tiles=u.frm(digest,z.DEEP);tiles.pack(fill="x",padx=11,pady=8)
    values=(("POSITIONSBILDER",c["frames"]),("SPIELERPOSITIONEN",c["positions"]),
            ("SCHÜSSE MIT xG",sum(1<=e["type"]<=5 and e.get("xgDelta") is not None for e in c["events"])),
            ("FLANKEN MIT BALLHÖHE",sum(12<=e["type"]<=17 and e.get("ballZMaxCm") is not None for e in c["events"])))
    for caption,value in values:
        tile=z.border(u.frm(tiles,z.PANEL),z.EDGE);tile.pack(side="left",fill="both",expand=True,padx=4,pady=5)
        z.tag(tile,u,caption).pack(anchor="w")
        u.lbl(tile,num(value),23,z.INK,bg=z.PANEL,bold=True,padx=9,pady=3).pack(anchor="w")
    charts=u.frm(digest,z.PANEL);charts.pack(fill="x",padx=11,pady=8)
    for caption,num_key,total_key in (("SCHÜSSE AUFS TOR","shotsOnTarget","shots"),("PÄSSE ANGEKOMMEN","passesCompleted","passes"),
                                     ("FLANKEN ANGEKOMMEN","crossesCompleted","crosses")):
        tile=z.border(u.frm(charts,z.PANEL),z.EDGE);tile.pack(side="left",fill="both",expand=True,padx=4)
        z.tag(tile,u,caption).pack(anchor="w")
        canvas(tile,lambda c,n=num_key,m=total_key:match_cards.rings(c,home.get("stats",home),away.get("stats",away),n,m,
                                                                        labels=("Heim","Gast")))
    note(digest,"Heim links, Gast rechts. Tracking und einzelne Szenen sind in den Reitern abrufbar. Die Aufnahme bleibt vom Save getrennt.")
    names = {p['uid']:p['name'] or str(p['uid']) for p in c['players'] if p['uid']}
    events = c['events']
    by_sequence = {e['sequence']:e for e in events}
    for caption,accept in [('Schüsse',lambda e:1<=e['type']<=5),
                           ('Flanken',lambda e:12<=e['type']<=17),
                           ('Vorlagenmarker',lambda e:e['assistMarker']),
                           ('Alle Aktionen',lambda e:True)]:
        page = tab(caption)
        note(page,'xG aus eindeutigem Teamzuwachs im Folgetick. Höhe = höchster gemessener Ball-Z-Wert während der Flanke. Direkter Schuss nur bei gleichem Ort, Tick und Empfänger.')
        rows = []
        for e in events:
            if not accept(e):
                continue
            linked = by_sequence.get(e.get('directShotSequence'))
            xg = (linked or e).get('xgDelta')
            rows.append((e['sequence'],e['tick'],teams[e['side']]['name'],names.get(e['uid'],'offen'),
                         'Tor' if e['type']==1 else e['type'],e.get('ballZMaxCm','–'),
                         linked['sequence'] if linked else '–',f'{xg:.3f}' if xg is not None else '–',
                         'Ja' if e['assistMarker'] else '–'))
        table(page,'Sequenz|Tick|Team|Spieler|Typ|Max. cm|Schuss-Nr.|xG|Assistflag',rows)
    page = tab('Tracking')
    note(page,'Ortsraster aus allen Feldpositionen. MB / OB nach erfasstem Teamballbesitz. Außerhalb des Felds liegende Punkte werden separat gezählt.')
    people = [p for p in c['players'] if p['samples'] and p['uid']]
    if people:
        controls = u.frm(page)
        controls.pack(fill='x')
        select = ttk.Combobox(controls,state='readonly',width=40,values=[
            " · ".join([prefix+names[p["uid"]],p.get("position") or "Pos. offen",
                        teams[p["side"]].get("name") or ("Heim" if p["side"]=="home" else "Gast")])
            for p in people for prefix in (f'#{p["shirtNumber"]} ' if p.get("shirtNumber") else "",)])
        phase = ttk.Combobox(controls,state='readonly',values=['Alle','MB','OB','Unbekannt'])
        for box in (select,phase):
            box.pack(side='left',padx=10)
            box.current(0)
        plot = tk.Canvas(page,bg=DEEP,highlightthickness=0)
        plot.pack(fill='both',expand=True,pady=10)

        def draw(*_):
            p = people[select.current()]
            chosen = (None,'MB','OB','unknown')[phase.current()]
            bins = {}
            for kind,x,y,n in p['heat']:
                if not chosen or kind==chosen:
                    bins[x,y] = bins.get((x,y),0)+n
            plot.delete('all')
            peak = max(bins.values(),default=1)
            size = min((plot.winfo_width()-24)/12,(plot.winfo_height()-44)/18)
            if size<=0:
                return
            left = plot.winfo_width()/2-6*size
            for x in range(12):
                for y in range(18):
                    intensity = (bins.get((x,y),0)/peak)**.5
                    color = '#%02x%02x%02x'%(20+int(220*intensity),65+int(148*intensity),71)
                    a,b = left+x*size,32+y*size
                    plot.create_rectangle(a,b,a+size,b+size,fill=color,outline=DEEP)
            plot.create_line(left,32+9*size,left+12*size,32+9*size,fill=WHITE)
            plot.create_text(plot.winfo_width()/2,15,fill=WHITE,
                text=f"{sum(bins.values())} Punkte in Auswahl · {p['outside']} außerhalb insgesamt · native Achsen")
        plot.bind('<Configure>',draw)
        for box in (select,phase):
            box.bind('<<ComboboxSelected>>',draw)
    if people:
        def route_tab(title, defensive=False):
            page=tab(title)
            note(page,'Abgetastete Spur aus tatsächlichen Punkten der abgeschlossenen Aufnahme. Archiveigene Achsen; keine rekonstruierte Flugbahn oder taktische Absicht.')
            controls=u.frm(page,z.PANEL);controls.pack(fill="x",padx=9)
            person=ttk.Combobox(controls,state="readonly",width=33,
                values=[f"{(p.get('name') or p['uid'])} · {p.get('position') or 'Pos. offen'}" for p in people])
            period=ttk.Combobox(controls,state="readonly",width=16,values=("Alle Abschnitte","Abschnitt 1","Abschnitt 2"))
            blocksel=ttk.Combobox(controls,state="readonly",width=22,
                values=("Erster Ausschnitt","Zweiter Ausschnitt","Dritter Ausschnitt","Letzter Ausschnitt"))
            for pick in (person,period,blocksel):
                pick.current(0);pick.pack(side="left",padx=(0,7),pady=4)
            digest=tk.StringVar()
            u.lbl(page,textvariable=digest,size=9,color=z.MUTED,padx=10,pady=4).pack(fill="x")
            def path_plot(canvas):
                canvas.delete("all")
                w,h=canvas.winfo_width(),canvas.winfo_height()
                if min(w,h)<50:return
                player=people[person.current()]
                paths=[r for r in player.get("routes",()) if (not defensive or r[3]=="OB")
                       and (period.current()==0 or r[2]==period.current())]
                first=blocksel.current()*len(paths)//4
                end=(blocksel.current()+1)*len(paths)//4
                if end<=first and first<len(paths):end=first+1
                excerpt=paths[first:end]
                stride=max(1,(len(excerpt)+279)//280)
                shown=excerpt[::stride]
                digest.set(f'{len(shown)} von {len(excerpt)} Segmenten im Ausschnitt · {len(paths)} belegte Segmente insgesamt'
                           +(' · Gegner am Ball' if defensive else ' · Türkis MB / Rosa OB / Grau offen'))
                xy,_,_=pitch(canvas,w,h,studio=True)
                def point(x,y):return xy((x+1)/2,(y+1)/2)
                for a,b,_,pos,x0,y0,x1,y1 in shown:
                    canvas.create_line(*point(x0,y0),*point(x1,y1),width=2,
                                      fill={"MB":z.TEAL,"OB":z.OPPONENT}.get(pos,z.MUTED),
                                      tags=("tracking-segment",))
                if not shown:
                    canvas.create_text(w/2,h/2,text="Keine belegten Tracking-Segmente in dieser Auswahl",fill=z.MUTED)
            graph=canvas(page,path_plot)
            for pick in (person,period,blocksel):pick.bind("<<ComboboxSelected>>",lambda _:path_plot(graph))
        route_tab('Laufwege')
        route_tab('Abwehrwege',True)
    from capture_workspace import shape_view, replay
    shapes=tab("Kompaktheit")
    shape_view(shapes,u,c)
    if path:
        player=tab("Szenen nachspielen")
        started=False
        def start_replay(_=None):
            nonlocal started
            if started or tabs.select()!=str(player):return
            started=True
            replay(player,u,c,path,signature)
        tabs.bind("<<NotebookTabChanged>>",start_replay,add="+")
    page = tab('Spieler & Wechsel')
    note(page,'Kondition und Schärfe als native Rohwerte. Wechselminuten aus dem letzten Frame.')
    table(page,'Name|UID|Team|xA|Kondition|Schärfe|Ein|Aus|Punkte',[
        (p['name'] or 'offen',p['uid'] or '–',p['side'],round(p['xa'],3),p['overallPhysicalCondition'],
         p['matchSharpness'],p['subbedOnMinute'],p['subbedOffMinute'],p['samples']) for p in c['players']])
    page = tab('Taktik')
    note(page,'Gespeicherte Befehle je Beobachtung und Taktikslot. Rollen und Positionen als native Codes. Zwischenwerte bleiben offen.')
    rows = []
    for t in c['tactics']:
        for s in ('home','away'):
            cmd = t[s].get('command') or {}
            for key,label in [('inPossession','MB'),('outOfPossession','OB')]:
                for i,pos in enumerate(cmd.get(key,[])):
                    if pos:
                        rows.append((t['observedTick'],s,t[s].get('status'),label,i,pos['positionMask'],pos['roleDuty']))
    table(page,'Tick|Team|Status|Phase|Slot|Position|Rolle',rows)


def canvas(parent,draw):
    c=tk.Canvas(parent,bg=DEEP,highlightthickness=0,height=115)
    c.pack(fill="both",expand=True,padx=9,pady=(0,7))
    c.bind("<Configure>",lambda _:draw(c))
    return c

def bars(c,entries):
    c.delete("all");w,h=c.winfo_width(),c.winfo_height()
    if w<100 or h<65:return
    visible=entries[:max(1,(h-12)//23)]
    hh=min(52,(h-14)/max(1,len(visible)))
    for j,(name,a,b) in enumerate(visible):
        y=8+j*hh
        c.create_text(8,y+7,text=name,anchor="w",fill=WHITE,font=("Segoe UI",8))
        if a is None and b is None:
            c.create_text(w-8,y+7,text="nicht gelesen",anchor="e",fill=MUTED,font=("Segoe UI",8));continue
        scale=max(0.01,a or 0,b or 0)
        x0=min(120,w*.43);span=max(15,w-x0-65)
        if a is not None:c.create_line(x0,y+3,x0+span*a/scale,y+3,fill=MINT,width=3)
        if b is not None:c.create_line(x0,y+12,x0+span*b/scale,y+12,fill=BLUE,width=3)
        precision=3 if name.startswith("xG je Schuss") else 1
        tail=f"{num(a,precision)} : {num(b,precision)}" if b is not None else num(a,precision)
        c.create_text(w-8,y+7,text=tail,anchor="e",fill=WHITE,font=("Segoe UI",8))

def trend(c,games):
    c.delete("all");w,h=c.winfo_width(),c.winfo_height()
    if w<100 or h<60:return
    rows=list(reversed(games[:30]))
    vals=[((g.get(k) or {}).get("expected_goals")) for g in rows for k in ("own","other")]
    if not any(x is not None for x in vals):
        c.create_text(w/2,h/2,text="Keine gespeicherten xG-Berichte",fill=MUTED);return
    high=max(1,max(x for x in vals if x is not None))
    for ratio in (0,.5,1):
        y=h-18-(h-31)*ratio;c.create_line(20,y,w-12,y,fill=LINE);c.create_text(8,y,anchor="w",fill=MUTED,text=num(high*ratio),font=("Segoe UI",7))
    for i,g in enumerate(rows):
        if i not in (0,len(rows)-1) and (len(rows)>12 or w/max(1,len(rows))<49):continue
        x=25+(w-40)*i/max(1,len(rows)-1)
        day=g.get("date","")
        tick=day[8:10]+"."+day[5:7]+"." if len(day)>=10 else ""
        c.create_text(x,h-7,text=tick,fill=MUTED,font=("Segoe UI",8),
                      anchor="w" if i==0 else "e" if i==len(rows)-1 else "center")
    for key,color in (("own",MINT),("other",BLUE)):
        prior=None
        for i,g in enumerate(rows):
            x=25+(w-40)*i/max(1,len(rows)-1);v=(g.get(key) or {}).get("expected_goals")
            if v is None:prior=None;continue
            y=h-18-(h-31)*v/high
            if prior:c.create_line(*prior,x,y,fill=color,width=2)
            c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline="")
            prior=x,y

def scatter(c,games):
    points=derived.scatter(games)
    c.delete("all");w,h=c.winfo_width(),c.winfo_height()
    if w<100 or h<65:return
    if not points:c.create_text(w/2,h/2,text="Keine Schuss- und xG-Paare",fill=MUTED);return
    xmax=max(x for x,*_ in points);ymax=max(.01,max(p[1] for p in points))
    x0,y0=37,h-24;pw=w-51;ph=h-47
    c.create_line(x0,y0,x0+pw,y0,fill=LINE);c.create_line(x0,y0,x0,y0-ph,fill=LINE)
    c.create_text(x0+pw//2,h-9,text="Schusszahl →",fill=MUTED,font=("Segoe UI",8))
    c.create_text(x0,12,text="xG je Schuss ↑",fill=MUTED,font=("Segoe UI",8),anchor="w")
    c.create_text(x0+pw,y0+2,text=str(xmax),fill=MUTED,font=("Segoe UI",7),anchor="ne")
    for n,r,side,day,opponent in points:
        x=x0+pw*n/xmax;y=y0-ph*r/ymax
        tag=c.create_oval(x-4,y-4,x+4,y+4,fill=MINT if side==0 else BLUE,outline="")
        c.tag_bind(tag,"<Enter>",lambda e,n=n,r=r,d=day,o=opponent:
                   c.create_text(45,28,text=f"{d} · {o} · {n} Schüsse · {num(r,3)} xG/Schuss",
                                 anchor="nw",fill=WHITE,tags="point_info",font=("Segoe UI",8)))
        c.tag_bind(tag,"<Leave>",lambda _:c.delete("point_info"))


def pitch(c,w,h,*,studio=False):
    left=20;top=15;pw=w-40;ph=h-30
    if pw>ph*.70:
        width=ph*.70;left=(w-width)/2;pw=width
    elif ph>pw/.70:
        ph=pw/.70;top=(h-ph)/2
    right=left+pw;bottom=top+ph
    c.create_rectangle(left,top,right,bottom,fill=z.PITCH,outline=z.MARK,width=2)
    if studio:
        for i in range(10):
            if i%2==0:
                c.create_rectangle(left+1,top+i*ph/10,right-1,top+(i+1)*ph/10,fill="#15372f",outline="")
        c.create_rectangle(left,top,right,bottom,outline=z.MARK,width=2)
    c.create_line(left,top+ph/2,right,top+ph/2,fill=z.MARK)
    rr=min(pw,ph)*.13
    c.create_oval(left+pw/2-rr,top+ph/2-rr,left+pw/2+rr,top+ph/2+rr,outline=z.MARK)
    for y,d in ((top,1),(bottom,-1)):
        c.create_rectangle(left+pw*.22,y,left+pw*.78,y+d*ph*.16,outline=z.MARK)
        if studio:
            c.create_rectangle(left+pw*.37,y,left+pw*.63,y+d*ph*.054,outline=z.MARK)
            c.create_rectangle(left+pw*.445,y,left+pw*.555,y-d*ph*.023,outline=z.MARK)
            cx=left+pw/2;cy=y+d*ph*.105
            c.create_oval(cx-2,cy-2,cx+2,cy+2,fill=z.MARK,outline="")
    if studio:
        cx=(left+right)/2;cy=(top+bottom)/2
        c.create_oval(cx-2,cy-2,cx+2,cy+2,fill=z.MARK,outline="")
    return lambda x,y:(left+pw*x,top+ph*y),pw,ph

def drawing(c,r,mode,team,player,phase=None,minute=None):
    c.delete("all");w,h=c.winfo_width(),c.winfo_height()
    if w<80 or h<70:return
    xy,pw,ph=pitch(c,w,h);count=0
    if mode=="Heatmap":
        values=spatial.heat(r,team,player,phase);count=sum(values.values());high=max(values.values(),default=1)
        for (x,y),n in values.items():
            ratio=(n/high)**.5
            color=f"#{int(41+ratio*199):02x}{int(86+ratio*88):02x}{int(65-ratio*37):02x}"
            c.create_rectangle(*xy(x/14,y/20),*xy((x+1)/14,(y+1)/20),fill=color,outline="")
    elif mode=="Laufwege":
        segments=spatial.runs(r,team,player,minute);count=len(segments)
        for a,b in segments[-1800:]:c.create_line(*xy(*a),*xy(*b),fill=AMBER,width=2)
    elif mode=="Passnetz":
        edges=spatial.connections(r,team,player);count=sum(edges.values())
        locations={}
        for e in r["events"]:
            if e["team"]!=team or not e["start"] or e["type"]!=7 or e["standard"]:continue
            x,y=e["start"];a,b,n=locations.get(e["player"],(0,0,0));locations[e["player"]]=(a+x,b+y,n+1)
        pts={p:xy(x/n,y/n) for p,(x,y,n) in locations.items()}
        for (a,b),n in edges.most_common(45):
            if a in pts and b in pts:c.create_line(*pts[a],*pts[b],fill=MINT,width=min(8,1+n/4),arrow="last")
        for p,(x,y) in pts.items():
            c.create_oval(x-4,y-4,x+4,y+4,fill=z.FACE,outline=DEEP)
            if w>430:
                n=r["names"].get((team,p),"").split();c.create_text(x,y+12,text=n[-1][:15] if n else "",fill=WHITE,font=("Segoe UI",7))
    else:
        def keep(e):
            if not (e["team"]==team and e["start"] and (player is None or player in (e["player"],e["receiver"]))):return False
            if mode=="Passwege":return 6<=e["type"]<=17
            if mode=="Schusskarte":return e["type"] in (1,2,3,4,5,49)
            return True
        events=[e for e in r["events"] if keep(e)]
        count=len(events)
        for e in events[-1200:]:
            a=xy(*e["start"]);t=e["type"]
            color=MINT if t in (1,7,12) else BLUE if t in (4,52) else AMBER
            if mode=="Passwege" and e["end"]:
                c.create_line(*a,*xy(*e["end"]),fill=color,width=2 if e["keypass"] else 1,arrow="last")
            else:c.create_oval(a[0]-3,a[1]-3,a[0]+3,a[1]+3,fill=color,outline="")
    caption=(f"{count} Positionsproben" if mode=="Heatmap" else f"{count} kurze verbundene Abschnitte" if mode=="Laufwege"
             else f"{count} Ereignisse / Verbindungen")
    if mode=="Laufwege" and player is None:caption="Für Laufwege einen Spieler auswählen"
    elif not count:caption="Keine gültigen Daten für diesen Ausschnitt"
    c.create_text(8,3,text=caption,anchor="nw",fill=WHITE,font=("Segoe UI",8,"bold"))

def mount(d,u):
    team=None
    status=tk.StringVar()
    src=d.src
    legacy=bool(getattr(d,"analysis_legacy_layout",False))
    session=getattr(d,"analysis_workspace_state",{})
    if not session or session.get("source")!=src:
        session={"source":src,"page":"Übersicht","side":"Eigene Mannschaft","horizontal":True,
                 "zoom":1,"pan":(0,0),"actor":None,"collapsed":False}
        d.analysis_workspace_state=session
    state={"doc":None,"legacy_doc":False,"game":None,"record":None,
           "competition":session.get("competition",""),"lower":session.get("lower",""),
           "upper":session.get("upper",""),"archive_label":None,"venue":session.get("venue","Alle Spielorte"),"fixtures":[]}
    career=own=journal=None
    bar=u.frm(d.body,u.DEEP);bar.pack(fill="x",pady=(0,8))
    from tk_lifetime import Lifetime
    page_life=Lifetime(bar)
    game_head=None
    if not legacy:
        game_head=workspace.frame(d.body,workspace.SIDE)
        game_head.pack(fill="x",before=bar,pady=(0,7))
        title_line=tk.StringVar()
        source_line=tk.StringVar()
        workspace.label(game_head,size=17,fg=workspace.TEXT,bg=workspace.SIDE,bold=True,
                        textvariable=title_line,padx=11,pady=4).pack(fill="x")
        workspace.label(game_head,size=9,fg=workspace.SUB,bg=workspace.SIDE,
                        textvariable=source_line,padx=11,pady=3).pack(fill="x")
    team_caption=tk.StringVar(value="LEO-Spielarchiv")
    u.lbl(bar,textvariable=team_caption,size=13,color=u.FACE,bold=True,padx=10,pady=7).pack(side="left")
    u.lbl(bar,textvariable=status,size=9,color=u.MUTED,padx=8,pady=5,wraplength=255).pack(side="left")
    get=u.btn(bar,"Archiv aktualisieren",lambda:load(),True)
    get.pack(side="right",padx=4)
    if edition.WITH_AI:
        u.btn(bar,"Mit Leo auswerten",lambda:coach()).pack(side="right",padx=4)
    u.btn(bar,"Taktik-Soll/Ist",lambda:tactic_fit()).pack(side="right",padx=4)
    filterbar=u.frm(d.body,u.PANEL);filterbar.pack(fill="x",pady=(0,5))
    mode=ttk.Combobox(filterbar,values=("Spielberichte","Spielersaison","Aufzeichnung","Leo-Kennzahlen","Ballverluste & Druck","Whitepaper"),state="readonly",width=18)
    mode.current(OVERVIEW);mode.pack(side="left",padx=6,pady=5)
    fixture=ttk.Combobox(filterbar,state="readonly",width=36);fixture.pack(side="left",padx=6)
    window=ttk.Combobox(filterbar,values=tuple(history.RANGES),state="readonly",width=16)
    window.set(session.get("window","Letzte 10 mit Berichten"));window.pack(side="left",padx=5)
    u.btn(filterbar,"Filter",lambda:filters()).pack(side="left",padx=3)
    u.btn(filterbar,"Archivstände",lambda:archives()).pack(side="right",padx=4)
    links=u.frm(d.body,u.DEEP);links.pack(fill="x",pady=(0,5))
    z.tag(links,u,"ANALYSESTUDIOS").pack(side="left")
    u.btn(links,"FM-Karten",lambda:open_native("Passnetz"),True).pack(side="left",padx=3,pady=4)
    def open_pass_lab():
        if state["record"] and mode.current() in (2,4):
            return studios.passes(d,u,state["record"],coach)
        g=selected()
        if not g:
            status.set("Passlabor: zuerst ein Spiel auswählen.");return
        from analysis_giant_maps import open_big
        return open_big(d,u,g,native_for_game(g)[0],"Passnetz",preset="Passlabor")
    u.btn(links,"Passlabor",open_pass_lab).pack(side="left",padx=3,pady=4)
    def open_turnovers():
        if state["record"] and mode.current() in (2,4):
            from analysis_turnover_view import open_studio
            return open_studio(d,u,state["record"],journal,coach)
        g=selected()
        if not g:
            status.set("Ballwechsel: zuerst ein Spiel auswählen.");return
        from analysis_giant_maps import open_big
        return open_big(d,u,g,None,"Heatmap",preset="Ballwechsel")
    u.btn(links,"Ballwechsel",open_turnovers).pack(side="left",padx=3)
    u.btn(links,"A/B-Vergleich",lambda:compare_studio()).pack(side="left",padx=3)
    u.btn(links,"Projekt 100",lambda:studios.project(d,u,(state["doc"] or {}).get("season",[]),
                                                    None if state["archive_label"] else journal,coach)).pack(side="left",padx=3)
    u.btn(links,"Datenbasis",lambda:studios.sources(d,u,current_games(),(state["doc"] or {}).get("season",[]),
                                                  state["record"],coach)).pack(side="left",padx=3)
    u.btn(links,"Teamform",lambda:form_studio()).pack(side="left",padx=3)
    u.btn(links,"Leo-Kennzahlen ↗",lambda:derived_detail("Abschluss",current_games())).pack(side="left",padx=3)
    views_button=u.btn(links,"Ansichten",lambda:views(),state="disabled")
    views_button.pack(side="right",padx=6)
    body=u.frm(d.body);body.pack(fill="both",expand=True)
    def native_for_game(game):
        return None,"Nur belegte Einzelaktionen aus dem gemeinsamen Nachspielarchiv."
    def open_native(kind, *, manage=False):
        game=selected()
        if game is None:
            status.set("Zuerst eine Partie im Data Center wählen.");return
        from analysis_giant_maps import open_big
        return open_big(d,u,game,None,kind)
    def tactic_fit(focus=None):
        import analysis_tactic_fit_view as fit_view
        if d.src!=src:return
        g=focus or selected()
        games=[g] if focus else current_games()
        if not games:
            status.set("Taktik-Soll/Ist: zuerst feste Spielberichte laden.");return
        doc=state["doc"] or {}
        loc=(json.loads(meta[0]) if meta else {}).get("loc")
        trial_key=str(loc)+":"+str(own) if loc and own is not None and not state["archive_label"] else None
        caption=(f'{len(games)} gespeicherte Spiele · Stand {doc.get("date","offen")}'+
                 (" · Archiv" if state["archive_label"] else ""))
        packet,_=native_for_game(g)
        return fit_view.open_check(d,u,games,base_games(),g,packet,caption,
                                   lambda study:coach(study,save_only=True),trial_key,doc.get("date"))
    def import_panel():
        from analysis_hub_panel import load as load_panel
        if d.src!=src:
            return
        lang = simpledialog.askstring("FM-Panel importieren", "Sprache des exportierten Panels eingeben: de oder en",
                                      parent=d.r,initialvalue="de")
        if lang is None:
            return
        lang=lang.strip().casefold()
        if lang not in ("de","en"):
            status.set("FM-Panel: bitte de oder en auswählen.")
            return
        path = filedialog.askopenfilename(parent=d.r,filetypes=[("Exportiertes FM-Panel","*.json")])
        if not path or d.src!=src:
            return
        try:
            panel = load_panel(path,lang)
        except (OSError,ValueError,TypeError):
            status.set("Kein lesbares FM-Panel im unterstützten Format.")
            return
        if getattr(d,"api",None):
            d.api.publish_panel(src,panel)
        status.set("FM-Panel geladen · separat, ohne bestätigte Partiezuordnung")
        w=popup(d,u,"Importiertes FM-Panel",panel["captured"]+" · Anzeigebericht, kein Ereignisstrom")
        rows=[(r["name"],num(r["value"]),num(r["league_average"])) for r in panel["stats"]]
        for side,values in panel["teams"].items():
            for kind,group in values.items():
                if isinstance(group,dict):
                    rows.extend((side+" · "+label,num(value),"—") for label,value in group.items())
        if rows:
            tree(w,u,(("metric","Kennzahl"),("value","Anzeige"),("other","Ligamittel")),rows)
        for note in panel["note"]:
            u.lbl(w,note,9,u.MUTED,padx=12,pady=4,wraplength=950).pack(fill="x")

    def audit():
        d0=state["doc"] or {};g=current_games()
        w=popup(d,u,"Abfrageprüfung",str(d0.get("build") or "Build offen")+
                " · Nullwerte zählen; fehlende Werte und fehlgeschlagene Leser nicht.")
        rows=[]
        for name,details in d0.get("coverage",{}).items():
            info=details.get("error") or f'{details.get("warnings",0)} Warnungen'
            if details.get("joined_without_time"):info+=f' · {details["joined_without_time"]} eindeutige Treffer ohne Anstoßzeit'
            if details.get("conflicting"):info+=f' · {details["conflicting"]} Konflikte verworfen'
            rows.append((name,str(details.get("rows","—")),str(details.get("selected_rows","—")),info))
        if not rows:rows.append(("Kein Statistikstand geladen","—","—","Spielstand einlesen"))
        tree(w,u,(("name","Save-Abfrage"),("value","Gelesen gesamt"),("other","Passend / behalten"),("status","Zustand")),rows,height=5)
        rows=[(label,sum((m.get("own") or {}).get(k) is not None for m in g),
               sum((m.get("other") or {}).get(k) is not None for m in g),len(g)) for k,label in data.METRICS.items()]
        tree(w,u,(("metric","Kennzahl"),("value","Eigene belegt"),("other","Gegner belegt"),("min","Spiele")),rows,height=10)
        packet,note=native_for_game(selected())
        u.btn(w,"FM-Panel importieren",import_panel).pack(anchor="e",padx=12,pady=4)
        u.btn(w,"FM-Kartenpaket verwalten",lambda:open_native("Passnetz",manage=True)).pack(anchor="e",padx=12,pady=4)
        u.lbl(w,note or "Passnetz, Heatmap und Ø Positionen werden je Team separat geprüft.",
              9,u.MUTED,padx=12,pady=6,wraplength=950).pack(fill="x")
    def standings():
        tables=(state["doc"] or {}).get("tables",[])
        w=popup(d,u,"Tabellenstand aus FM","Gespeicherte Tabellenzeilen · Reihenfolge wie im Save · Wettbewerb nur soweit bestimmbar.")
        if not tables:
            u.lbl(w,"Für diesen Verein keine passende Tabelle im Save gelesen. Details unter Abfragen.",11,u.MUTED,padx=12).pack(fill="x")
            return
        choice=ttk.Combobox(w,state="readonly",values=[(t["name"] or f'Gruppe / Wettbewerb {t["competition_id"] or "offen"}')+
                              f' · {len(t["rows"])} Mannschaften' for t in tables])
        choice.pack(fill="x",padx=12,pady=5);choice.current(0)
        t=tree(w,u,(("min","Platz"),("name","Verein"),("played","Sp."),("won","S"),("draw","U"),("lost","N"),
                    ("score","Tore"),("value","Punkte")),[])
        for k in ("played","won","draw","lost"):t.column(k,width=56,anchor="e")
        t.tag_configure("own",foreground=z.TEAL)
        def fill(_=None):
            t.delete(*t.get_children())
            for row in tables[choice.current()]["rows"]:
                t.insert("","end",values=(*[num(row.get(k)) if k!="name" else row["name"] for k in
                           ("position","name","played","won","drawn","lost")],
                           f'{num(row.get("goals_for"))}:{num(row.get("goals_against"))}',num(row.get("points"))),
                         tags=("own",) if str(row.get("team_id"))==str(own) else ())
        choice.bind("<<ComboboxSelected>>",fill);fill()
    u.btn(links,"Abfragen",audit).pack(side="left",padx=3)
    u.btn(links,"Tabelle",standings).pack(side="left",padx=3)
    def crosses(game=None):
        from analysis_crosses import studio
        g=game or selected()
        if not g:
            status.set("Flankenstudio: zuerst eine gespeicherte Partie wählen.");return
        studio(d,u,g,lambda study:coach(study,save_only=True))
    u.btn(links,"Flankenstudio",lambda:crosses()).pack(side="left",padx=3)
    def open_analysis_sheets():
        g=selected()
        if not g:return status.set("Analyse-Reiter: zuerst eine Partie auswählen.")
        from analysis_giant_maps import open_big
        return open_big(d,u,g,native_for_game(g)[0],"Heatmap",preset="Offensive")
    insights_bar=u.frm(d.body,u.DEEP);insights_bar.pack(fill="x",pady=(0,5),before=body)
    def fixed_part(kind):
        g=selected()
        if not g:
            status.set("Zuerst eine abgeschlossene Partie im Data Center wählen.");return
        if kind=="Szenen":
            from analysis_giant_maps import open_scenes
            return open_scenes(d,u,g)
        pkt,_=native_for_game(g)
        if kind=="duo":
            from analysis_duos_view import open_studio
            games=current_games()
            if not any(x["key"]==g["key"] for x in games):games=[g,*games]
            open_studio(d,u,g,games,pkt,lambda m:native_for_game(m)[0],lambda study:coach(study,save_only=True))
        elif kind=="overlay":
            from analysis_actor_overlay import open_overlay
            open_overlay(d,u,g,pkt,coach=lambda study:coach(study,save_only=True))
        else:
            from analysis_giant_maps import open_big
            open_big(d,u,g,pkt,kind)
    u.btn(insights_bar,"Analyse-Reiter ↗",open_analysis_sheets).pack(side="left",padx=5,pady=3)
    for caption,k in (("Tore & Karten","Szenen"),("Duos & Szenen","duo"),("Passkarte groß","Passnetz"),
                      ("Heatmap groß","Heatmap"),("Spieler-Overlay","overlay")):
        u.btn(insights_bar,caption,lambda k=k:fixed_part(k)).pack(side="left",padx=5,pady=3)

    def game_line(m):
        return f'{m["date"]} · {m["gf"]}:{m["ga"]} {m["opponent"]}'
    def selected():
        games=state["fixtures"]
        i=fixture.current()
        return games[i] if 0<=i<len(games) else None
    def base_games():
        raw=(state["doc"] or {}).get("games",[])
        return advanced.venue(raw,state["venue"])
    def repopulate():
        prior=selected()
        anchor=getattr(d,"analysis_fixture_pin",None)
        pin=tuple(prior["key"]) if prior else anchor[1] if anchor and anchor[0]==career else None
        mode="Eigener Zeitraum" if window.get()=="Eigener Zeitraum" else "Alle im Save"
        games=history.apply(base_games(),mode,lower=state["lower"],upper=state["upper"],
                            competition=state["competition"])
        state["fixtures"]=games
        fixture.configure(values=[game_line(g) for g in games],state="readonly" if games else "disabled")
        if games:
            first_report=next((i for i,g in enumerate(games) if g.get("own") or g.get("other")),0)
            fixture.current(next((i for i,g in enumerate(games) if pin and tuple(g["key"])==pin),first_report))
        else:fixture.set("Kein Spielbericht in der Auswahl")
    def current_games():
        focus=selected()
        return history.apply(base_games(),window.get(),club_match=focus.get("key") if focus else None,
                             lower=state["lower"],upper=state["upper"],competition=state["competition"])
    def compare_studio():
        games=current_games()
        # The A/B studio uses the selected global timeframe and explicit comparison groups.
        studios.compare(d,u,games,history.earlier(games,base_games()),coach)
    def form_studio():
        games=current_games()
        rows=advanced.summary(games)
        caption=f'{window.get()} · {state["venue"]} · {state["competition"] or "Alle Wettbewerbe"}'
        if state["archive_label"]:caption+=" · Archivstand "+state["archive_label"]
        w=popup(d,u,"Mannschaft · Form und Chancen",caption+" · Formpunkte 3/1/0, keine Ligatabelle")
        tree(w,u,(("metric","Kennzahl"),("value","Eigene"),("min","Belegte Spiele")),
             [(label,v if isinstance(v,str) else num(v,3),f"{n}/{len(games)}") for label,(v,n) in rows.items()])
        if edition.WITH_AI:
            u.btn(w,"Teamform mit Leo",lambda:coach({"Mannschaftsform":{"Auswahl":caption,
                     "Quelle":"Feste Spielberichte", "Kennzahlen":{k:[v,n] for k,(v,n) in rows.items()}}}),True).pack(anchor="e",padx=12,pady=5)

    def choose_window(_=None):
        if window.get()=="Eigener Zeitraum" and not state["lower"]:
            window.set("Letzte 10 Spiele")
            filters(custom=True)
        else:repopulate();show()

    def filters(custom=False):
        w=popup(d,u,"Analysefilter","Wettbewerb und Zeitraum gelten beim Vergleich der gespeicherten Spiele.")
        names=sorted({g["competition"] for g in (state["doc"] or {}).get("games",[]) if g.get("competition")})
        choice=ttk.Combobox(w,values=("Alle Wettbewerbe",*names),state="readonly")
        choice.set(state["competition"] or "Alle Wettbewerbe");choice.pack(fill="x",padx=12,pady=4)
        venues=ttk.Combobox(w,values=advanced.ALL_SIDES,state="readonly")
        venues.set(state["venue"]);venues.pack(fill="x",padx=12,pady=4)
        dates=[]
        for i,k in enumerate(("lower","upper")):
            u.lbl(w,("Vom" if i==0 else "Bis")+" (JJJJ-MM-TT)",9,u.TEAL,padx=12).pack(fill="x")
            field=ttk.Entry(w)
            field.insert(0,state[k]);field.pack(fill="x",padx=12,pady=4);dates.append(field)
        tip=tk.StringVar()
        u.lbl(w,textvariable=tip,size=9,color=u.TEAL,padx=12).pack(fill="x")
        def setfilter():
            lo,hi=(v.get().strip() for v in dates)
            if lo or hi or custom:
                try:history.apply([],"Eigener Zeitraum",lower=lo,upper=hi)
                except ValueError as exc:tip.set(str(exc));return
                window.set("Eigener Zeitraum")
            elif window.get()=="Eigener Zeitraum":window.set("Letzte 10 Spiele")
            state.update(lower=lo,upper=hi,competition="" if choice.get()=="Alle Wettbewerbe" else choice.get(),
                         venue=venues.get())
            w.destroy();repopulate();show()
        u.btn(w,"Filter übernehmen",setfilter,True).pack(anchor="e",padx=12,pady=6)

    def views():
        if not career:
            status.set("Ansichten benötigen einen bestätigten Karrierepuffer.");return
        w=popup(d,u,"Analyse-Ansichten","Speichert Unterseite und Filter für diesen Verein. Matchaufzeichnungen werden nicht automatisch neu geladen.")
        key="data-center-views:"+career
        old=d.db.execute("select value from settings where key=?",(key,)).fetchone()
        entries=json.loads(old[0]) if old else {}
        built={"Cheftrainer":{"mode":OVERVIEW,"window":"Letzte 10 Spiele"},
               "Kennzahlen":{"mode":3,"window":"Letzte 10 Spiele"},
               "Defensive":{"mode":4,"window":"Letzte 5 Spiele"},
               "Spielersaison":{"mode":1,"window":"Alle im Save"}}
        menu=ttk.Combobox(w,values=[*built,*entries],state="readonly")
        menu.pack(fill="x",padx=12,pady=8);menu.current(0)
        tip=tk.StringVar()
        u.lbl(w,textvariable=tip,size=10,color=z.MUTED,padx=12,pady=4).pack(fill="x")
        def store():
            name=simpledialog.askstring("Ansicht speichern","Name der Ansicht:",parent=w)
            if not name or not name.strip() or d.src!=src:return
            name=name.strip()[:48]
            if name in built or name in entries:
                tip.set("Der Name ist bereits vergeben.");return
            if len(entries)>=30:
                tip.set("Maximal 30 eigene Ansichten pro Verein.");return
            entries[name]={"mode":mode.current(),"page":session["page"] if state["use_workbench"] else None,
                           "layer":session.get("layer"),"side":session.get("side"),"period":session.get("period"),
                           "window":window.get(),"venue":state["venue"],
                           "competition":state["competition"],"lower":state["lower"],"upper":state["upper"]}
            with d.db:d.db.execute("insert or replace into settings values(?,?)",(key,json.dumps(entries,ensure_ascii=False)))
            menu.configure(values=[*built,*entries]);menu.set(name);tip.set("Ansicht gespeichert.")
        def use():
            cfg=entries.get(menu.get()) or built.get(menu.get())
            if not cfg or d.src!=src:return
            chosen_page=cfg.get("page")
            state["use_workbench"]=not legacy and chosen_page in dc_model.SECTIONS
            if state["use_workbench"]:
                session.update(page=chosen_page,layer=cfg.get("layer"),side=cfg.get("side") or "Eigene Mannschaft",
                               period=cfg.get("period") or dc_model.PERIODS[0])
            state.pop("capture_view",None)
            mode.current(cfg.get("mode",OVERVIEW));window.set(cfg.get("window","Letzte 10 Spiele"))
            competition=cfg.get("competition","")
            state.update(competition=competition,lower=cfg.get("lower",""),
                         upper=cfg.get("upper",""),venue=cfg.get("venue","Alle Spielorte"))
            repopulate();show();w.destroy()
        u.btn(w,"Aktuelle Ansicht speichern",store).pack(anchor="e",padx=12,pady=4)
        u.btn(w,"Ansicht anwenden",use,True).pack(anchor="e",padx=12,pady=4)
    def archives():
        doc=state.get("doc")
        if not doc:
            status.set("Noch kein bestätigter Karrierepuffer verbunden.");return
        import long_term_archive_view
        return long_term_archive_view.open_archive(d,u,scope=doc["scope"],branch=doc["branch"])

    def cards(title,sub,draw,opening,row,i):
        cell=z.border(tk.Frame(body,bg=DARK));cell.grid(row=row,column=i,sticky="nsew",padx=4,pady=4)
        head=block(cell,title,13,color=z.TEAL,bold=True);head.pack(fill="x")
        label=block(cell,sub,9,color=MUTED);label.pack(fill="x")
        plot=canvas(cell,draw)
        for widget in (cell,head,label,plot):
            widget.bind("<Button-1>",lambda _,fn=opening:fn(),add="+");widget.configure(cursor="hand2")
    def team_detail(title,keys,game):
        w=popup(d,u,title,game_line(game)+" · Gespeicherter FM-Bericht · — = nicht gelesen")
        mine=game.get("own") or {};other=game.get("other") or {}
        values=list(keys.items())
        choice=ttk.Combobox(w,values=[label for k,label in values],state="readonly")
        choice.pack(fill="x",padx=12);choice.current(0)
        def chart(c):
            key,label=values[choice.current()]
            save_view.plot(c,[(label,mine.get(key),other.get(key))],unit="%" if key.endswith("_percent") else "")
        c=canvas(w,chart)
        table=tree(w,u,(("metric","Kennzahl"),("value","Eigene"),("other","Gegner")),
             [(label,num(mine.get(k),3),num(other.get(k),3)) for k,label in values],height=8)
        ids=table.get_children()
        def choose_row(_=None):
            if table.selection():
                choice.current(ids.index(table.selection()[0]));chart(c)
        table.bind("<<TreeviewSelect>>",choose_row)
        choice.bind("<<ComboboxSelected>>",lambda _:(table.selection_set(ids[choice.current()]),chart(c)))
        if title in ("Abschlüsse","Passspiel","Verteidigung"):
            group={"Abschlüsse":"Abschluss","Passspiel":"Aufbau & Flanken"}.get(title,title)
            u.btn(w,"Leo-Kennzahlen zu dieser Partie",lambda:derived_detail(group,[game]),True).pack(anchor="e",padx=12,pady=4)
            if title=="Passspiel":
                u.btn(w,"Flankenstudio öffnen",lambda:crosses(game)).pack(anchor="e",padx=12,pady=4)
    def player_detail(game=None,season=False):
        rows=(state["doc"] or {}).get("season",[]) if season else (game or {}).get("players",[])
        w=popup(d,u,"Spieler · Ligawerte" if season else "Spieler · Einzelspiel",
                ("Nur Liga beim eigenen Team" if season else game_line(game)+" · Gespeicherter Spielerverlauf; * Passfelder nicht vollständig bestätigt."))
        labels=data.SEASON if season else data.PLAYER
        by={str(i):p for i,p in enumerate(sorted(rows,key=lambda a:a.get("minutes") or 0,reverse=True))}
        v=ttk.Combobox(w,values=[f'{i} · {p["name"]}'+(" · Gegner" if p.get("side")=="other" else "") for i,p in by.items()],state="readonly")
        v.pack(fill="x",padx=12,pady=5)
        zone=u.frm(w);zone.pack(fill="both",expand=True)
        def redraw(_=None):
            for child in zone.winfo_children():child.destroy()
            p=by.get(str(v.current()),{})
            rows=[(label,num(p.get(k),2), num((90*ratio if ratio is not None else None),2) if k not in
                   {"minutes","starts","average_rating","rating","rated_appearances","minutes_since_last_goal","entered_at_minute","left_at_minute"} and
                   (ratio:=data.rate(p.get(k),p.get("minutes"))) is not None else "—")
                  for k,label in labels.items()]
            tree(zone,u,(("metric","Kennzahl"),("value","Gesamt"),("other","Pro 90 Min.")),rows)
        v.bind("<<ComboboxSelected>>",redraw)
        if by:v.current(0)
        redraw()
        if season:u.btn(w,"Spieler-Kennzahlen mit Grafik ↗",league_kpis,True).pack(anchor="e",padx=12,pady=4)
    def trend_detail(games):
        w=popup(d,u,"Form und Chancenqualität","Letzte gespeicherte Spiele · Türkis: eigene xG · Rosa: gegnerische xG")
        canvas(w,lambda c:trend(c,games))
        tree(w,u,(("name","Partie"),("value","Eigene xG"),("other","Gegner xG")),
             [(game_line(g),num((g.get("own") or {}).get("expected_goals"),2),num((g.get("other") or {}).get("expected_goals"),2)) for g in games],height=6)
    def derived_detail(title,games):
        stamp=state["archive_label"] or (state["doc"] or {}).get("date")
        caption=f'{len(games)} gespeicherte Spiele · {state["competition"] or "Alle Wettbewerbe"} · {state["venue"]}'
        if stamp:caption+=" · Save-Stand "+stamp
        return save_view.team(d,u,games,title,caption,coach)
    def league_kpis():
        doc=state["doc"] or {}
        return save_view.players(d,u,doc.get("season") or [],doc.get("date") or "Save-Stand offen",coach)
    def expert_window(title,subtitle,findings):
        w=popup(d,u,title,subtitle)
        if not findings:
            u.lbl(w,"Keine starke Auffälligkeit bei der vorhandenen Stichprobe. Leo kann die Datenlücken und mögliche Prüfungen einordnen.",
                  11,padx=12,pady=9,wraplength=790).pack(fill="x")
        for x in findings:
            box=u.frm(w,u.PANEL);box.pack(fill="x",padx=12,pady=5)
            u.lbl(box,x["Befund"],14,u.TEAL,bold=True,padx=9,pady=5).pack(fill="x")
            for key in ("Beleg","Hypothese","Gegenprobe","Grenze"):
                u.lbl(box,key+": "+x[key],9,padx=9,pady=3,wraplength=910).pack(fill="x")
        if edition.WITH_AI:
            u.btn(w,"Mit Leo auswerten",coach,True).pack(anchor="w",padx=12,pady=9)
    def insights(game):
        expert_window("Leo · Befund und Gegenprobe",game_line(game),expert.inspect_match(game))
    def spatial_detail(kind,doc):
        w=popup(d,u,kind,doc["date"]+" · "+doc["home"]+" – "+doc["away"]+" · Statisches Archiv · keine Live-Verbindung")
        controls=u.frm(w);controls.pack(fill="x",padx=9)
        who=ttk.Combobox(controls,values=("Eigene Mannschaft","Gegner"),state="readonly",width=19);who.current(0);who.pack(side="left",padx=3)
        name=ttk.Combobox(controls,state="readonly",width=25);name.pack(side="left",padx=3)
        phase=ttk.Combobox(controls,values=("Alle Phasen","Mit Ball","Ohne Ball"),state="readonly",width=13);phase.current(0)
        if kind=="Heatmap":phase.pack(side="left",padx=3)
        minute=ttk.Combobox(controls,state="readonly",width=13)
        if kind=="Laufwege":minute.pack(side="left",padx=3)
        def which():return doc["own"] if who.current()==0 else ("away" if doc["own"]=="home" else "home")
        ids=[]
        minute_options=[]
        def refresh():
            team=which()
            ids[:]=sorted({p[4] for p in doc["frames"] if p[3]==team}|{e["player"] for e in doc["events"] if e["team"]==team})
            labels=[doc["names"].get((team,i),f"Spieler {i}") for i in ids]
            name.configure(values=["Alle Spieler",*labels]);name.current(0)
            minute_options[:]=sorted({p[1]//240 for p in doc["frames"] if p[3]==team})
            minute.configure(values=["Alle Minuten",*[f"Minute {i}" for i in minute_options]]);minute.current(0)
        refresh()
        def plot(c):
            ix=name.current()-1;minix=minute.current()-1
            drawing(c,doc,kind,which(),ids[ix] if 0<=ix<len(ids) else None,
                    (None,"ip","oop")[max(0,phase.current())],minute_options[minix] if 0<=minix<len(minute_options) else None)
        c=canvas(w,plot)
        who.bind("<<ComboboxSelected>>",lambda _:(refresh(),plot(c)))
        for combo in (name,phase,minute):combo.bind("<<ComboboxSelected>>",lambda _,c=c:plot(c))
        if kind=="Passwege":
            u.btn(w,"Passlabor öffnen",lambda:studios.passes(d,u,doc,coach),True).pack(anchor="e",padx=12,pady=4)
        if kind=="Heatmap":
            u.btn(w,"Mit / ohne Ball vergleichen",lambda:studios.heat(d,u,doc,coach),True).pack(anchor="e",padx=12,pady=4)
            u.btn(w,"Raumaufteilung öffnen",lambda:studios.shape(d,u,doc,coach)).pack(anchor="e",padx=12,pady=4)
        if kind=="Schusskarte":
            u.btn(w,"Schussstudio öffnen",lambda:studios.shots(d,u,doc,coach),True).pack(anchor="e",padx=12,pady=4)
        if kind in ("Passnetz","Ereignisse"):
            if kind=="Passnetz":
                connections=spatial.connections(doc,doc["own"])
                rows=[(doc["names"].get((doc["own"],a),str(a)),doc["names"].get((doc["own"],b),str(b)),n)
                      for (a,b),n in connections.most_common(40)]
                tree(w,u,(("name","Eigener Passgeber"),("other","Empfänger"),("value","Angekommen")),rows,height=5)
            else:
                totals={}
                for e in doc["events"]:
                    tag=spatial.EVENT.get(e["type"],f"Unbekannter Ereigniscode {e['type']}")
                    pair=totals.setdefault(tag,[0,0]);pair[int(e["team"]!=doc["own"])]+=1
                tree(w,u,(("metric","Ereignisart"),("value","Eigene"),("other","Gegner")),
                     [(label,*n) for label,n in sorted(totals.items())],height=5)
    def whitepaper(game, games):
        # The save, a separate recording and text conclusions have visibly distinct labels.
        for i in range(4):body.rowconfigure(i,weight=0,uniform="")
        body.rowconfigure(1,weight=3)
        body.rowconfigure(2,weight=1)
        body.rowconfigure(3,weight=0)
        score=z.border(u.frm(body,z.DEEP))
        score.grid(row=0,column=0,columnspan=3,sticky="nsew",padx=4,pady=(4,6))
        for i,w in enumerate((3,1,1,1)):score.columnconfigure(i,weight=w)
        header=u.frm(score,z.DEEP);header.grid(row=0,column=0,sticky="nsew")
        z.tag(header,u,"01  /  SPIELBERICHT · FM-SAVE").pack(fill="x")
        title=game_line(game) if game else "Kein Spielbericht geladen"
        headline=u.lbl(header,title,16,bold=True,padx=10,pady=4,wraplength=280)
        headline.pack(fill="x")
        header.bind("<Configure>",lambda e:headline.configure(wraplength=max(80,e.width-20)))
        stamp=("Archivstand "+state["archive_label"] if state["archive_label"] else
               (game.get("competition") or "Wettbewerb nicht gelesen") if game else "Feste Werte · Kein Live-Spiel")
        u.lbl(header,stamp,9,u.MUTED,padx=10,pady=4).pack(fill="x")
        home=(game.get("own") or {}) if game else {}
        opp=(game.get("other") or {}) if game else {}
        for i,(name,key,precision) in enumerate((("ERWARTETE TORE","expected_goals",2),
                                                ("ABSCHLÜSSE","shots",0),
                                                ("PROGRESSIVE PÄSSE","progressive_passes",0)),1):
            box=u.frm(score,z.DEEP);box.grid(row=0,column=i,sticky="nsew",padx=(4,0))
            z.tag(box,u,name,accent=u.MUTED).pack(fill="x")
            number=u.frm(box,z.DEEP);number.pack(fill="x",padx=10)
            a,b=(num(q.get(key),precision) for q in (home,opp))
            u.lbl(number,a,21,z.TEAL,bold=True).pack(side="left")
            u.lbl(number," : ",14,u.MUTED).pack(side="left")
            u.lbl(number,b,21,z.OPPONENT,bold=True).pack(side="left")
            if game:
                for widget in (box,number,*number.winfo_children()):
                    widget.configure(cursor="hand2")
                    widget.bind("<Button-1>",lambda _,k=key,g=game:team_detail("Spielbericht",{k:data.METRICS[k]},g))
        trend_panel=z.border(u.frm(body,z.PANEL),z.TEAL)
        trend_panel.grid(row=1,column=0,columnspan=2,sticky="nsew",padx=4,pady=4)
        head=block(trend_panel,"02  /  CHANCENQUALITÄT IM VERLAUF  ↗",13,color=z.TEAL,bold=True)
        head.pack(fill="x")
        sub=block(trend_panel,f"{window.get()} · {state['venue']} · {len(games)} Spiele · Türkis: Eigene / Rosa: Gegner",9,color=MUTED)
        sub.pack(fill="x")
        plot=canvas(trend_panel,lambda c:trend(c,games))
        for widget in (head,sub,plot):
            widget.configure(cursor="hand2")
            widget.bind("<Button-1>",lambda _:trend_detail(games))
        packet,_=native_for_game(game)
        pass_card=match_cards.source(game,packet,"Passnetz")
        heat_card=match_cards.source(game,packet,"Heatmap")
        def map_panel(col,title,kind,projection,accent):
            card=z.border(u.frm(body,z.PANEL));card.grid(row=1,column=col,sticky="nsew",padx=4,pady=4)
            head=block(card,title,11,color=accent,bold=True);head.pack(fill="x")
            u.lbl(card,projection[2],9,z.MUTED,padx=8,pady=3,wraplength=240).pack(fill="x")
            plot=canvas(card,lambda c:match_cards.drawing(c,projection,stats=home))
            for widget in (head,plot):
                widget.bind("<Button-1>",lambda _:open_native(kind));widget.configure(cursor="hand2")
        map_panel(1,"03  /  PASSKARTE  ↗","Passnetz",pass_card,z.BLUE)
        map_panel(2,"04  /  "+("AKTIONSZONEN" if heat_card[0]=="action_density" else "HEATMAP")+"  ↗",
                  "Heatmap",heat_card,z.AI)
        trend_panel.grid_configure(columnspan=1)
        for i,(label,numerator,denominator) in enumerate(match_cards.PAIRS):
            panel=z.border(u.frm(body,z.PANEL));panel.grid(row=2,column=i,sticky="nsew",padx=4,pady=4)
            head=block(panel,label+"  ↗",9,color=z.BLUE,bold=True)
            head.pack(fill="x")
            plot=canvas(panel,lambda c,n=numerator,dn=denominator:match_cards.rings(c,home,opp,n,dn))
            plot.configure(height=76)
            for widget in (head,plot):
                widget.configure(cursor="hand2")
                widget.bind("<Button-1>",lambda _,n=numerator,dn=denominator,title=label:
                    team_detail(title,{key:data.METRICS[key] for key in (n,dn)},game) if game else audit())
        def note(i,title,source,body_text,action,text,accent):
            panel=z.border(u.frm(body,z.PANEL))
            panel.grid(row=3,column=i,sticky="nsew",padx=4,pady=4)
            z.tag(panel,u,title,accent=accent).pack(fill="x")
            u.lbl(panel,source,9,z.MUTED,padx=10).pack(fill="x")
            description=u.lbl(panel,body_text,10,padx=10,pady=6,wraplength=250)
            description.pack(fill="x")
            panel.bind("<Configure>",lambda e:description.configure(wraplength=max(80,e.width-20)))
            u.btn(panel,text,action).pack(anchor="e",padx=8,pady=(1,7))
        note(0,"04  /  STÄRKEN & BELEGE","Gespeicherte Matchberichte",
             data.findings(game)[0] if game else "Spielstand verbinden und feste Spielberichte lesen.",
             (lambda:(mode.current(0),show())) if game else load,"Spielberichte ↗",z.POSITIVE)
        paired=sum(bool(g.get("own")) and bool(g.get("other")) for g in games)
        note(1,"05  /  RISIKEN & DATENBASIS","Vollständigkeit vor Schlussfolgerung",
             f"{paired} von {len(games)} Spielen mit Berichten für beide Seiten. Fehlende Werte bleiben offen.",
             lambda:(mode.current(3),show()),"Kennzahlen ↗",z.WARNING)
        note(2,"06  /  LEO INTELLIGENCE","Befund · Hypothese · Gegenprobe",
             "Was sagen die Zahlen zusammen? Welche Änderung wäre messbar, und was könnte die Daten sonst erklären?",
             (lambda:insights(game)) if game else coach if edition.WITH_AI else lambda:old_mode(3),
             "Leo-Analyse ↗" if edition.WITH_AI else "Analyse ↗",z.AI)

    def activate(page):
        session["page"]=page
        session["layer"]={"Spielanalyse":"Schüsse","Spieler & Verbindungen":"Passnetz","Standards":"Standards",
                          "Gegneranalyse":"Schüsse","Taktikanalyse":"Aufstellung","Übersicht":"Passnetz"}.get(page)
        session["zoom"]=1;session["pan"]=(0,0)
        state["use_workbench"]=True
        state.pop("capture_view",None);state.pop("archive_request",None)
        mode.current(OVERVIEW)
        show()
    state["use_workbench"]=not legacy
    def old_mode(ix):
        state["use_workbench"]=False
        state.pop("capture_view",None);state.pop("archive_request",None)
        mode.current(ix);show()
    def move_fixture(delta):
        if not state["fixtures"]:return
        n=fixture.current()
        i=min(len(state["fixtures"])-1,max(0,n+delta))
        fixture.current(i)
        show()
    def reset():
        state.update(lower="",upper="",competition="",venue="Alle Spielorte")
        session.update(actor=None,side="Eigene Mannschaft",period=dc_model.PERIODS[0],
                       restart="Alle Situationen",zoom=1,pan=(0,0))
        window.set("Letzte 10 mit Berichten")
        repopulate();show()
    actions={
       "Save-Statistiken lesen":lambda:load(),"Separates Archiv öffnen":lambda:record(),
       "Taktik-Soll/Ist":lambda:tactic_fit(),
       "FM-Karten":lambda:open_native("Passnetz"),"Passlabor":open_pass_lab,"Ballwechsel":open_turnovers,
       "A/B-Vergleich":compare_studio,"Projekt 100":lambda:studios.project(d,u,(state["doc"] or {}).get("season",[]),
                                                                    None if state["archive_label"] else journal,coach),
       "Datenbasis":lambda:studios.sources(d,u,current_games(),(state["doc"] or {}).get("season",[]),state["record"],coach),
       "Teamform":form_studio,"Leo-Kennzahlen ↗":lambda:derived_detail("Abschluss",current_games()),
       "Ansichten":views,"Abfragen":audit,"Tabelle":standings,"Flankenstudio":crosses,
       "Tore & Karten":lambda:fixed_part("Szenen"),"Duos & Szenen":lambda:fixed_part("duo"),
       "Passkarte groß":lambda:fixed_part("Passnetz"),"Heatmap groß":lambda:fixed_part("Heatmap"),
       "Spieler-Overlay":lambda:fixed_part("overlay"),
       "Spielersaison":lambda:old_mode(1),"Spielberichte":lambda:old_mode(0),
       "Aufzeichnungen":lambda:old_mode(2),"Serien-Kennzahlen":lambda:old_mode(3),
       "Aufzeichnungsdiagnose":lambda:old_mode(4)
    }
    nav_widgets={}
    if not legacy:
        # Keep the older implementation as a dedicated fallback, not a second toolbar.
        for old in (bar,links,insights_bar):old.pack_forget()
        for widget in filterbar.winfo_children():
            if widget not in (fixture,window):widget.pack_forget()
        fixture.pack_forget();window.pack_forget()
        tabs=workspace.frame(d.body,workspace.SIDE);tabs.pack(fill="x",before=filterbar,pady=(0,5))
        def toggle_tabs():
            session["collapsed"]=not session["collapsed"]
            for name,b in nav_widgets.items():
                if session["collapsed"] and name!="Übersicht":b.pack_forget()
                else:b.pack(side="left",padx=(1,0),pady=3)
            navmenu.configure(text="Bereiche" if session["collapsed"] else "Ein-/ausklappen")
        workspace.btn(tabs,"≡",toggle_tabs).pack(side="left",padx=2)
        navmenu=workspace.menu(tabs,"Bereiche",[(name,lambda name=name:activate(name)) for name in dc_model.SECTIONS])
        navmenu.pack(side="right",padx=4)
        for name in dc_model.SECTIONS:
            b=workspace.btn(tabs,name,lambda name=name:activate(name));nav_widgets[name]=b
            if not session["collapsed"] or name=="Übersicht":b.pack(side="left",padx=(1,0),pady=3)
        workspace.btn(filterbar,"‹",lambda:move_fixture(-1)).pack(side="left",padx=(4,0))
        fixture.pack(side="left",padx=4,pady=4)
        workspace.btn(filterbar,"›",lambda:move_fixture(1)).pack(side="left")
        window.pack(side="left",padx=7)
        workspace.btn(filterbar,"Weitere Filter",filters).pack(side="left",padx=2)
        workspace.btn(filterbar,"Zurücksetzen",reset).pack(side="left",padx=2)
        if edition.WITH_AI:
            workspace.btn(filterbar,"Mit Leo",lambda:coach(save_only=state["use_workbench"])).pack(side="right",padx=4)
        workspace.menu(filterbar,"Daten & Archive",[
            ("Archiv aktualisieren",lambda:load()),("Archivstände",archives),
            ("Abfragen & Quellen",audit),("Ansichten",views),
        ]).pack(side="right",padx=2)
        workspace.menu(filterbar,"Weitere Werkzeuge",[
            (n,actions[n]) for n in ("Spielberichte","Spielersaison","Aufzeichnungen","Serien-Kennzahlen","Aufzeichnungsdiagnose",
                                    "Taktik-Soll/Ist","Datenbasis","Tabelle","Projekt 100","Analyse-Reiter ↗") if n in actions
        ]+[("Zur Übersicht",lambda:activate("Übersicht"))]).pack(side="right",padx=2)
        workspace.label(game_head,size=8,fg=workspace.SUB,bg=workspace.SIDE,
                        textvariable=status,padx=11,pady=3,wraplength=1050).pack(fill="x")
    d.analysis_commands=actions
    def show(_=None):
        for v in body.winfo_children():v.destroy()
        doc=state["doc"] or {};g=selected()
        if not legacy:
            a,b=workspace.header_lines(g,team.get("club") if team else None)
            if not state["use_workbench"] and state["record"] is not None and mode.current() in (2,4):
                r=state["record"];a=f"{r['home']}  –  {r['away']}";b=r["date"]+" · Separate Aufzeichnung"
            elif state.get("capture_view"):
                cc=state["capture_view"][0];hh,aa=cc["teams"]["home"],cc["teams"]["away"]
                a=f'{hh["name"]}   {hh["goals"]} : {aa["goals"]}   {aa["name"]}'
                b=cc["date"]+" · FMMatchLens-Aufnahme · getrennt vom Save"
            elif mode.current()==LIVE:a="Live-Spieltag";b="Separater Datenstrom · nicht der ausgewählte Save"
            if state["archive_label"]:b+=" · Archivstand "+state["archive_label"]
            title_line.set(a);source_line.set(b)
            for name,w in nav_widgets.items():
                active=state["use_workbench"] and name==session["page"]
                w.configure(bg=workspace.RAISED if active else workspace.SIDE,
                            fg=workspace.OWN if active else workspace.TEXT)
        session.update(window=window.get(),competition=state["competition"],lower=state["lower"],upper=state["upper"],venue=state["venue"])
        if g is not None:d.analysis_fixture_pin=(career,tuple(g["key"]))
        separate_record = state["record"] is not None and mode.current() in (2,4)
        fixture.configure(state="readonly" if state["fixtures"] and mode.current()!=LIVE and not separate_record and not state.get("capture_view") else "disabled")
        if state.get("capture_view"):
            pane=u.frm(body);pane.grid(row=0,column=0,columnspan=3,rowspan=3,sticky="nsew")
            top=u.frm(pane,u.DEEP);top.pack(fill="x")
            u.btn(top,"Zurück zum Save",lambda:activate("Übersicht")).pack(side="right",padx=5,pady=4)
            cc,fp,stamp=state["capture_view"]
            capture_view(d,u,cc,parent=pane,path=fp,signature=stamp)
            return
        for i in range(3):body.columnconfigure(i,weight=1,uniform="dashboard")
        for i in range(2):body.rowconfigure(i,weight=1,uniform="dashboard")
        for i in (2,3):body.rowconfigure(i,weight=0,uniform="")
        if state["use_workbench"]:
            if g is not None:
                key=tuple(g["key"])
                if session.get("fixture")!=key:
                    session.update(fixture=key,actor=None,zoom=1,pan=(0,0))
            workspace.render(body,None,g,current_games(),base_games(),team,session,actions,show,
                             open_native,coach,season=doc.get("season") or [])
            return
        if mode.current()==LIVE:
            mode.current(0)
            status.set("3D-Spieltag ist im Normalmenü-Modus gesperrt.")
            return
        if False:  # Archived live UI deliberately unreachable.
            from analysis_live_view import open_live
            def live_coach(evidence):
                if not edition.WITH_AI:return
                import leo_ai
                leo_ai.open_chat(d,u,lambda:evidence,guidance=expert.review_contract())
            open_live(d,u,team.get("game_id") if team else None,live_coach,parent=body,back=lambda:activate("Übersicht") if not legacy else (mode.current(OVERVIEW),show()))
            return
        if mode.current()==OVERVIEW:
            whitepaper(g,current_games());return
        if mode.current()==2:
            r=state["record"]
            if not r:
                if g:
                    p,_=native_for_game(g)
                    for i,(label,kind) in enumerate((("Passkarte","Passnetz"),("Heatmap / Aktionszonen","Heatmap"))):
                        card=match_cards.source(g,p,kind)
                        cards(label,card[2],lambda c,card=card:match_cards.drawing(c,card,g.get("own")),
                              lambda k=kind:open_native(k),0,i)
                    cards("Tor-Werkstatt",game_line(g),lambda c:c.create_text(
                          9,10,anchor="nw",fill=WHITE,text="Gespeicherte Schüsse, Zuspiele und Standards."),
                          lambda:fixed_part("Szenen"),0,2)
                    return
                u.lbl(body,"Keine abgeschlossene Partie im Data Center ausgewählt.",
                      13,padx=14,pady=12).grid(row=0,column=0,columnspan=3,sticky="nw");return
            for i,kind in enumerate(("Heatmap","Passwege","Passnetz","Laufwege","Schusskarte","Ereignisse")):
                cards(kind,r["date"]+" · Aufzeichnung",lambda c,k=kind:drawing(c,r,k,r["own"],None),
                      lambda k=kind:spatial_detail(k,r),i//3,i%3)
        elif mode.current()==4:
            doc=state["record"]
            if not doc:
                u.lbl(body,"Für Startzonen und Passwege braucht Leo eine fertige Match-Aufzeichnung.\nAus dem Save allein kennt er keine Orte einzelner Ballverluste.",
                      13,padx=14,pady=12).grid(row=0,column=0,columnspan=3,sticky="nw");return
            rows=defense.build(doc,doc["own"]);profile=defense.profile(rows)
            hot=defense.per_zone(rows)
            def zonemap(c):
                c.delete("all");w,h=c.winfo_width(),c.winfo_height()
                if min(w,h)<50:return
                xy,pw,ph=pitch(c,w,h)
                for (x,y),(n,f) in hot.items():
                    r=f/n
                    fill=f"#{int(49+160*r):02x}{int(83+48*(1-r)):02x}45"
                    c.create_rectangle(*xy(x/3,y/3),*xy((x+1)/3,(y+1)/3),fill=fill,outline="#748f79")
                    c.create_text(*xy((x+.5)/3,(y+.5)/3),text=f"{f}/{n}",fill=WHITE,font=("Segoe UI",10,"bold"))
            cards("Fehlpässe nach Startzone","Zähler: Fehlpässe · Nenner: alle gelesenen Pässe",zonemap,lambda:defense_view(doc,rows),0,0)
            cards("Drucknähe und Fehlpässe","≤3 m bei gutem Positionsbild · sonst unbekannt",lambda c:bars(c,
                  [(k,v["fehlpässe"],v["versuche"]) for k,v in profile.items()]),lambda:defense_view(doc,rows),0,1)
            cards("Wo setzt Leo an?","Keine Schuldzuweisung ohne Vergleich",lambda c:c.create_text(
                 12,12,anchor="nw",width=max(100,c.winfo_width()-26),fill=WHITE,font=("Segoe UI",10),
                 text=(defense.explain(rows) or [{"Beleg":"Noch zu wenige vergleichbare Pässe für einen belastbaren Befund."}])[0]["Beleg"]),
                 lambda:defense_view(doc,rows),0,2)
            cards("Passwege","Gemessene Strecke · keine geplante Route",lambda c:drawing(c,doc,"Passwege",doc["own"],None),
                  lambda:spatial_detail("Passwege",doc),1,0)
            cards("Gegnerische Verbindungen","Angekommene offene Pässe",lambda c:drawing(c,doc,"Passnetz","away" if doc["own"]=="home" else "home",None),
                  lambda:spatial_detail("Passnetz",doc),1,1)
            cards("Leo-Coach" if edition.WITH_AI else "Passdiagnose","Fehlpass, Druck und Passweg zusammen prüfen",lambda c:c.create_text(
                  12,12,anchor="nw",width=max(100,c.winfo_width()-26),fill=WHITE,font=("Segoe UI",10),
                  text="Ein abgebrochener Passweg zeigt nicht automatisch, wohin der Spieler den Ball eigentlich spielen wollte."),lambda:defense_view(doc,rows),1,2)
        elif mode.current()==3:
            games=current_games()
            if not games:
                u.lbl(body,"Für eigene Kennzahlen zuerst feste Spielberichte laden.",13,padx=14,pady=12).grid(row=0,column=0,columnspan=3,sticky="nw");return
            for i,(label,models) in enumerate(save_stats.TEAM.items()):
                rows=[save_stats.report(games,metric) for metric in models]
                preview=[(leg,row["eigene"]["gemeinsame"]["wert"],row["gegner"]["gemeinsame"]["wert"])
                         for leg,row in zip((("xG je Schuss","Aufs Tor %","Distanz %"),
                                              ("Progressiv","Letztes Drittel","Fehlpassrate"),
                                              ("Gegner-xG / Sch.","Tacklings %","Luftduelle %"))[i],rows)]
                cards(label,"Aus Save-Berichten berechnet · Grafik und Belege ↗",
                      lambda c,p=preview:bars(c,p),lambda label=label:derived_detail(label,games),0,i)
            def open_scatter():
                w=popup(d,u,"Schüsse sind nicht gleich Chancen","Türkis: eigene · Rosa: Gegner · Jeder Punkt ist ein Spiel mit Save-Werten")
                canvas(w,lambda c:scatter(c,games))
                values=[(f"{day} · {opponent}","Eigene" if side==0 else "Gegner",shots,num(ratio,3))
                        for shots,ratio,side,day,opponent in derived.scatter(games)]
                tree(w,u,(("name","Partie"),("side","Seite"),("min","Schüsse"),("value","xG je Schuss")),values,height=7)
            cards("Schüsse × Chancenqualität","Jeder Punkt ist ein Spiel · Farbvergleich",lambda c:scatter(c,games),open_scatter,1,0)
            cards("Chancen im Verlauf","Gespeicherte xG beider Seiten",lambda c:trend(c,games),lambda:trend_detail(games),1,1)
            previous=history.earlier(games,base_games())
            findings=expert.inspect_series(games)+expert.baseline_compare(games,previous)
            cards("Leos Prüffälle","Befund, Hypothese, Gegenprobe",lambda c:c.create_text(
                12,12,anchor="nw",width=max(100,c.winfo_width()-26),fill=WHITE,font=("Segoe UI",10),
                text=findings[0]["Befund"] if findings else "Noch keine wiederholte Auffälligkeit in den gemeinsam belegten Spielen."),
                lambda:expert_window("Leos Prüffälle","Bis zu zwölf jüngste Spielberichte · jeweils gleicher Vergleichssatz",findings),1,2)
        elif mode.current()==1:
            players=doc.get("season") or []
            if not players:
                u.lbl(body,"Keine gespeicherten Liga-Spielerwerte geladen.",13,padx=14,pady=12).grid(row=0,column=0,columnspan=3,sticky="nw");return
            for i,(label,k) in enumerate((("Tore","goals"),("Vorlagen","assists"),("Schlüsselpässe","key_passes"),
                                          ("Progressive Pässe","progressive_passes"),("Druckaktionen","pressures_attempted"),("Minuten","minutes"))):
                shown=sorted((p for p in players if p.get(k) is not None),key=lambda p:p[k],reverse=True)[:5]
                cards(label,f"{len(shown)} von {len(players)} · Spielerdetails und Leo-Kennzahlen ↗",
                      lambda c,entries=tuple((p["name"][:16],p[k],None) for p in shown):bars(c,entries),
                      lambda:player_detail(season=True),i//3,i%3)
        elif g is None:
            u.lbl(body,"Spielstand verbinden und gespeicherte Statistiken lesen.\nLive bleibt ein eigenes Modul.",
                  13,padx=14,pady=12).grid(row=0,column=0,columnspan=3,sticky="nw")
        else:
            ownstat=g.get("own") or {};rival=g.get("other") or {}
            for i,(group,keys) in enumerate(data.GROUPS.items()):
                cards(group,"Türkis: eigene · Rosa: Gegner",lambda c,keys=keys:bars(c,
                      [(kname,ownstat.get(k),rival.get(k)) for k,kname in keys.items()]),
                      lambda group=group,keys=keys,m=g:team_detail(group,keys,m),0,i)
            games=current_games()
            coverage=sum(bool(a["own"]) and bool(a["other"]) for a in games)
            cards("xG-Verlauf",f"{coverage}/{len(games)} gespeicherte Paarberichte",lambda c:trend(c,games),lambda:trend_detail(games),1,0)
            ps=sorted(g["players"],key=lambda p:p.get("minutes") or 0,reverse=True)[:5]
            cards("Spielerbeteiligung",f"{len(g['players'])} eindeutige gespeicherte Zuordnungen",
                  lambda c:bars(c,[(p["name"][:16],p["minutes"] if p["side"]=="own" else None,
                                    p["minutes"] if p["side"]=="other" else None) for p in ps]),
                  lambda m=g:player_detail(m),1,1)
            cards("Leos Befund","Statistiken zusammen lesen, nicht isoliert",lambda c:c.create_text(
                  12,12,anchor="nw",width=max(100,c.winfo_width()-26),fill=WHITE,font=("Segoe UI",10),
                  text=data.findings(g)[0]),lambda m=g:insights(m),1,2)
    def load():
        import classic_match_source41
        report=queue.Queue();status.set("Lese das gemeinsame Nachspielarchiv …")
        get.configure(state="disabled");root=d.root
        def worker():
            try:report.put((classic_match_source41.projection(root,cancel=page_life.cancelled.is_set),None))
            except Exception as exc:report.put((None,type(exc).__name__))
        def poll():
            nonlocal career, own, team
            try:doc,err=report.get_nowait()
            except queue.Empty:page_life.after(110,poll);return
            if d.src!=src:return
            get.configure(state="normal")
            if err:
                state["doc"]=None
                own=career=team=None
                views_button.configure(state="disabled")
                team_caption.set("LEO-Spielarchiv")
                status.set("Nachspielarchiv nicht verfügbar: "+err)
                repopulate();show()
                return
            if doc is None:return
            if career and career!=doc["scope"]:
                d.analysis_fixture_pin=None
                state["fixtures"]=[]
            state["doc"]=doc;state["archive_label"]=doc.get("archive_day") or doc["date"]
            career=doc["scope"];own=doc["team_id"]
            team={"game_id":own,"club":f"Verein {own}"}
            team_caption.set(f"LEO-Spielarchiv · Team {own}")
            views_button.configure(state="normal")
            gap=f' · {len(doc["coverage"])} nicht lesbar' if doc["coverage"] else ""
            status.set(f'{len(doc["games"])} archivierte Partien · bestätigter Save {doc["date"]}'+gap)
            repopulate();show()
        threading.Thread(target=worker,daemon=True,name="LEO Nachspielarchiv").start();page_life.after(110,poll)
    def record():
        return archives()

    def defense_view(doc,rows):
        w=popup(d,u,"Ballverluste · Passdiagnose",
                "Aufgezeichnete offene Pässe · Zeitnahe Positionen · Drucknähe und Laufspur sind keine Kausalbeweise")
        tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=12,pady=8)
        cases=u.frm(tabs);tabs.add(cases,text="Zonen & Belege")
        events=u.frm(tabs);tabs.add(events,text="Einzelpässe")
        zone_data=defense.per_zone(rows)
        if zone_data:
            tree(cases,u,(("metric","Startzone"),("value","Fehlpässe"),("other","Versuche"),("min","Anteil")),
                 [(defense.zone_name(k),f,n,num(100*f/n)+" %") for k,(n,f) in sorted(zone_data.items(),key=lambda x:x[1][1],reverse=True)],height=6)
        for finding in defense.explain(rows):
            u.lbl(cases,f'{finding["Zone"]}: {finding["Beleg"]}',10,u.TEAL,bold=True,padx=10,pady=5).pack(fill="x")
            u.lbl(cases,finding["Gegenprobe"]+" "+finding["Grenze"],9,padx=10,pady=3,wraplength=900).pack(fill="x")
        events_data=[]
        for r in rows:
            if r["type"]==7:continue
            who=doc["names"].get((r["team"],r["player"]),str(r["player"]))
            pressure="Gegner nah" if r["near"] is True else "Kein Gegner ≤3 m" if r["near"] is False else "Nicht gemessen"
            lane="Gegner nahe Spur" if r["lane"] is True else "Kein Gegner nahe Spur" if r["lane"] is False else "Spur offen"
            events_data.append((r["minute"] or "—",who,defense.zone_name(r["zone"]),spatial.EVENT.get(r["type"],"Fehlpass"),
                                pressure,lane,num(r["length_m"],1)))
        tree(events,u,(("min","Minute"),("name","Passgeber"),("zone","Startzone"),("type","Ereignis"),
                       ("pressure","Drucknähe"),("lane","Passspur"),("length","Distanz (m)")),events_data)
        if edition.WITH_AI:
            u.btn(w,"Mit Leo auswerten",coach,True).pack(anchor="e",padx=12,pady=5)
    def save_kpis(games):
        report={}
        for models in save_stats.TEAM.values():
            for m in models:
                r=save_stats.report(games,m)
                a,b=(r[side]["gemeinsame"] for side in ("eigene","gegner"))
                if not r["gepaart"]:
                    a,b=(r[side]["alle verfügbare"] for side in ("eigene","gegner"))
                if a["wert"] is not None or b["wert"] is not None:
                    report[m.name]={"Einheit":m.unit,"Formel":m.formula,"Eigene":a,"Gegner":b,
                                    "Gemeinsam belegt":r["gepaart"],"Ausgewählt":r["ausgewählt"]}
        return report
    def coach(selected_study=None,*,save_only=False):
        if not edition.WITH_AI:return
        import leo_ai,coach_studio
        def facts():
            payload={}
            if d.src==src:
                if state.get("capture_view"):
                    c=state["capture_view"][0]
                    facts={"Quelle":"Separate kontrollierte FMMatchLens-Aufnahme","Datum":c["date"],
                           "Frames":c["frames"],"Positionen":c["positions"],"Ereignisse":len(c["events"]),
                           "Mannschaften":{side:{k:t.get(k) for k in ("name","goals","xg")} for side,t in c["teams"].items()},
                           "Kompaktheit":[{k:v for k,v in x.items() if k!="occupancy"} for x in c.get("shape",[])]}
                    return {"Archiv-Matchanalyse":facts,"Grenze":"Keine Vermischung mit Save-Bericht oder Live."}
                if g:=selected():
                    payload["Festes Spiel aus dem Save"]={k:g[k] for k in ("date","opponent","own","other")}
                    payload["Befund"]=expert.inspect_match(g) or data.findings(g)
                    payload["Berechnete Save-Kennzahlen für diese Partie"]=save_kpis([g])
                if mode.current()==3 and state["doc"]:
                    games=current_games();older=history.earlier(games,base_games())
                    payload={"Ausgewerteter Zeitraum":{"Auswahl":window.get(),"Spielort":state["venue"],
                                                       "Wettbewerb":state["competition"] or "Alle",
                                                       "Spiele":len(games),"Archivstand":state["archive_label"]},
                             "Leos geprüfte Befunde":expert.inspect_series(games)+expert.baseline_compare(games,older),
                             "Leo-Kennzahlen mit gemeinsamer Stichprobe":derived.each(games),
                             "Berechnete Save-Kennzahlen zur Auswahl":save_kpis(games)}
                if not save_only and (r:=state["record"]) and mode.current() in (2,4):
                    payload={"Getrennte feste Aufnahme":{"Datum":r["date"],"Paarung":[r["home"],r["away"]],
                        "Positionsbilder":r["frame_ticks"],
                        "Top-Verbindungen":derived.pair_notes(r,spatial.connections,r["own"])},
                        "Leos geprüfte Befunde":expert.inspect_recording(r,spatial.connections)}
                    if mode.current()==4:
                        rows=defense.build(r,r["own"])
                        payload["Abgleich Druck und Passweg"]={"Vorsicht":"Nähe und Spur sind keine Ursache und kein xPass-Modell.",
                            "Druckgruppen":defense.profile(rows),"Befunde":defense.explain(rows),
                            "Startzonen":{defense.zone_name(k):{"Versuche":n,"Fehlpässe":f} for k,(n,f) in defense.per_zone(rows).items()}}
            if state["archive_label"] and mode.current() in (0,1,3,OVERVIEW):
                payload={"Analyse aus separatem Archivstand":state["archive_label"],
                         "Zeitgrenze":"Nicht als aktueller FM-Stand oder aktuelles Spiel behandeln.",**payload}
            if selected_study and d.src==src:
                payload={**selected_study,**payload}
            elif selected_study:
                payload={"Status":"Der Spielstand hat gewechselt. Alter Filterinhalt wird nicht zugemischt."}
            snapshot=None
            if save_only:
                snapshot=(None,None) if state["archive_label"] else coach_studio.data(d,save_only=True)
            return coach_studio.chat_data(d,module="Spielanalyse",extra=payload,_snapshot=snapshot)
        leo_ai.open_chat(d,u,facts,prompts=(
            ("Warum ist das so?", "Analysiere den ausgewählten Zeitraum. Nenne Befund, Beleg, alternative Erklärung und Gegenprobe."),
            ("Was übersehe ich?", "Welche taktisch wichtige Auffälligkeit versteckt sich in dieser Ansicht?"),
            ("Was ändern?", "Welche konkrete Änderung würdest du als Erstes testen, und anhand welcher Messgröße prüfen?")),
            guidance=expert.review_contract())
    status.set("Warte auf das Nachspielarchiv.")
    mode.bind("<<ComboboxSelected>>",lambda _:old_mode(mode.current()));fixture.bind("<<ComboboxSelected>>",show)
    window.bind("<<ComboboxSelected>>",choose_window)
    repopulate();show()
    page_life.after(20,load)

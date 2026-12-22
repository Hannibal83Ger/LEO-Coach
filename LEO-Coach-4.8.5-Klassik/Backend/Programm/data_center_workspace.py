"""Embedded trainer workspace. Canvas is a view of already filtered fixed evidence."""

import studio_edition as edition
import tkinter as tk
from tkinter import ttk
from collections import Counter
import math
import analysis_expert as expert
import analysis_save_maps as maps
import analysis_match_cards as cards
import data_center_model as m
import player_focus31 as focus
import zipper_theme as z
from fm_map_hover import get as hover

BG="#090F19"; SIDE="#0D1522"; PANEL="#121E2E"; RAISED="#19283A"; LINE="#26384B"
TEXT="#F1F5F9"; SUB="#94A3B8"; OWN="#20D5C4"; OPP="#F47D8C"; WARN="#F5B942"; LEO="#A78BFA"
def frame(p,color=PANEL):return tk.Frame(p,bg=color)
def label(p,txt="",size=10,fg=TEXT,bg=PANEL,bold=False,**kw):
    return tk.Label(p,text=txt,fg=fg,bg=bg,anchor="w",justify="left",
                    font=("Segoe UI",size,"bold" if bold else "normal"),**kw)
def text(p,rows):
    for line in rows:
        l=label(p,line,9,SUB,padx=10,pady=4,wraplength=390)
        l.pack(fill="x")
def btn(p,txt,fn,selected=False):
    return tk.Button(p,text=txt,command=fn,bg=RAISED if selected else SIDE,
                     fg=OWN if selected else TEXT,activebackground=LINE,activeforeground=TEXT,
                     padx=9,pady=5,relief="flat",bd=0,highlightthickness=0,cursor="hand2",font=("Segoe UI",9))
def select(p,vals,current,callback,width=20):
    w=ttk.Combobox(p,values=vals,state="readonly",width=width)
    w.set(current if current in vals else vals[0]);w.pack(side="left",padx=(0,7),pady=4)
    w.bind("<<ComboboxSelected>>",lambda _:callback(w.get()))
    return w
def menu(p,title,entries):
    b=tk.Menubutton(p,text=title,bg=SIDE,fg=TEXT,padx=8,pady=6,bd=0,
                   activebackground=LINE,activeforeground=TEXT,font=("Segoe UI",9),indicatoron=True,cursor="hand2")
    x=tk.Menu(b,tearoff=False,bg=RAISED,fg=TEXT,activebackground=LINE,activeforeground=TEXT)
    for n,action in entries:
        x.add_command(label=n,command=action)
    b.configure(menu=x)
    return b

def card(parent,title,value,detail=""):
    p=frame(parent,RAISED)
    label(p,title,9,SUB,RAISED,padx=10,pady=3).pack(fill="x")
    label(p,value,19,TEXT,RAISED,True,padx=10,pady=3).pack(fill="x")
    if detail:label(p,detail,8,SUB,RAISED,padx=10,pady=4).pack(fill="x")
    return p

def score_tile(parent, title, own_value, other_value, activate):
    """Two distinct values; the shared axis/labels live in the header strip."""
    panel=frame(parent,RAISED)
    panel.configure(highlightthickness=1,highlightbackground=LINE)
    label(panel,title,9,SUB,RAISED,True,padx=8,pady=3).pack(fill="x")
    score=frame(panel,RAISED);score.pack(fill="x",padx=7,pady=(0,5))
    for value,color in ((own_value,OWN),(other_value,OPP)):
        label(score,value,15,color,RAISED,True,padx=3).pack(side="left",expand=True)
    for widget in (panel,*panel.winfo_children(),*score.winfo_children()):
        widget.configure(cursor="hand2")
        widget.bind("<Button-1>",lambda _:activate())
    return panel


def canvas(parent,height=320):
    cv=tk.Canvas(parent,bg=SIDE,highlightthickness=0,height=height)
    cv.pack(fill="both",expand=True)
    return cv

# Team report totals and rates share the same single-match evidence in every view.
REPORT_GROUPS = {
    "xG": ("Abschluss", "expected_goals", 2),
    "Schüsse": ("Abschluss", "shots", 0),
    "Passanteil (FM)": ("Passspiel", "possession_percent", 1),
    "Pässe": ("Passspiel", "passes_attempted", 0),
    "Großchancen": ("Abschluss", "clear_cut_chances", 0),
}
REPORT_RATES = {
    "Abschluss": (("Schüsse aufs Tor", "shots_on_target", "shots"),),
    "Passspiel": (("Passquote", "passes_completed", "passes_attempted"),
                  ("Flankenquote", "crosses_completed", "crosses_attempted")),
    "Verteidigung": (("Tacklingquote", "tackles_completed", "tackles_attempted"),
                    ("Kopfballduellquote", "headers_won", "aerial_challenges_attempted")),
}
def report_values(game, group):
    from analysis_data import GROUPS
    own, other = (game.get(k) or {} for k in ("own", "other"))
    for name, n, d in REPORT_RATES[group]:
        pair = tuple(cards.share(row, n, d) for row in (own, other))
        if any(pair):
            yield name, "%", tuple((100*x[0]/x[1] if x else None) for x in pair), pair
    for key, name in GROUPS[group].items():
        pair = own.get(key), other.get(key)
        if any(v is not None for v in pair):
            yield (name, "%" if key.endswith("_percent") else " km" if key.endswith("_km") else "",
                   pair, (None, None))


def report_graph(parent, game, group, title=None):
    """Show missing data explicitly; compare only two sides of the pinned match."""
    from analysis_view import num
    lines = list(report_values(game, group))
    pane = frame(parent, SIDE)
    pane.pack(fill="both", expand=True)
    header=frame(pane,RAISED);header.pack(fill="x",padx=5,pady=(5,2))
    label(header,"BELEGTE TEAMWERTE  /  FM-SAVE",8,OWN,RAISED,True,padx=9,pady=4).pack(fill="x")
    label(header,title or group,15,TEXT,RAISED,True,padx=9).pack(fill="x",pady=(0,4))
    label(pane,"Türkis: Eigenes Team   ·   Rosa: Gegner   ·   —: nicht im Bericht",9,SUB,SIDE,padx=10,pady=3).pack(fill="x")
    c = canvas(pane, 250)
    scroll = ttk.Scrollbar(pane, orient="vertical", command=c.yview)
    c.pack_forget(); scroll.pack(side="right", fill="y"); c.pack(side="left", fill="both", expand=True)
    c.configure(yscrollcommand=scroll.set)
    def draw(_=None):
        c.delete("all")
        w = c.winfo_width()
        if w < 100: return
        if not lines:
            c.create_text(12, 24, text="Keine belegten Werte für diese Partie.", fill=SUB, anchor="w", width=w-24)
            return
        bar_start, bar_end = 12, max(35, w - 134)
        for i, (name, unit, pair, counts) in enumerate(lines):
            y = 8 + i*63
            c.create_rectangle(5, y, w-5, y+59, fill=PANEL, outline="")
            c.create_text(12, y+9, text=name, fill=TEXT, anchor="w", font=("Segoe UI", 9, "bold"))
            scale = 100 if unit == "%" else max((v for v in pair if v is not None), default=0) or 1
            for j, (v, count, col) in enumerate(zip(pair, counts, (OWN, OPP))):
                yy = y+27+j*17
                c.create_rectangle(bar_start, yy-3, bar_end, yy+3, fill=LINE, outline="")
                if v is not None:
                    c.create_rectangle(bar_start, yy-3, bar_start+(bar_end-bar_start)*v/scale, yy+3, fill=col, outline="")
                fact = f"{num(v, 1 if unit == '%' else 2)}{unit}" if v is not None else "—"
                if count:
                    fact = f"{count[0]:g}/{count[1]:g} · {fact}"
                c.create_text(w-12, yy, text=fact, fill=col, anchor="e", tags="report-fact")
        c.configure(scrollregion=(0, 0, w, len(lines)*63+12))
    c.bind("<Configure>", draw)
    return c


def report_popup(parent, game, own, group):
    pop = tk.Toplevel(parent, bg=BG)
    pop.title("LEO / Spielbericht / "+group)
    pop.geometry("740x640")
    pop.minsize(385, 345)
    title, source = header_lines(game, own)
    label(pop, title, 13, OWN, BG, True, padx=12, pady=9).pack(fill="x")
    label(pop, source, 9, SUB, BG, padx=12, pady=4).pack(fill="x")
    btn(pop, "Schließen (Esc)", pop.destroy).pack(side="bottom", anchor="e", padx=12, pady=6)
    report_graph(pop, game, group)
    pop.bind("<Escape>", lambda _: pop.destroy())
    return pop


class Board:
    def __init__(self,parent,owner,game,session,layer,sides,actor,span,restart,inspect,player,full):
        self.cv=canvas(parent)
        self.game,self.owner,self.session=game,owner,session
        self.layer,self.sides,self.actor=layer,sides,actor
        self.rows=m.selection(game,layer,sides,actor,span,restart,pass_role=session.get("pass_role","out"))
        self.span,self.restart=span,restart
        self.inspect,self.player=inspect,player
        self.zone=None
        self.drag=None
        self.tip=hover(self.cv)
        self.cv.bind("<Configure>",lambda _:self.schedule())
        self.cv.bind("<MouseWheel>",self.wheel)
        for click,step in (("<Button-4>",1),("<Button-5>",-1)):
            self.cv.bind(click,lambda _,s=step:self.zoom(s))
        self.cv.bind("<ButtonPress-3>",lambda e:setattr(self,"drag",(e.x,e.y,*self.session["pan"])))
        self.cv.bind("<B3-Motion>",self.move)
        self.cv.bind("<ButtonRelease-3>",lambda _:setattr(self,"drag",None))
        self.cv.bind("<F11>",lambda _:full());self.cv.focus_set()
        self.cv.bind("<Destroy>",self.close,add="+")
        self.pending=None
        self.net={}
        if layer=="Passnetz":
            for side in sides:
                found=[r for s,_,r in self.rows if s==side]
                people=(game.get("event_players") or {}).get(side,{})
                self.net[side]=maps.network(found,people)
        self.zone_rows=m.rows_by_zone(self.rows,"both" if len(sides)>1 else None)
        self.schedule()

    def schedule(self):
        if self.pending is None:self.pending=self.cv.after_idle(self.paint)
    def close(self,_):
        if self.pending is not None:
            self.cv.after_cancel(self.pending);self.pending=None
    def move(self,e):
        if self.drag is None:return
        x,y,a,b=self.drag
        self.session["pan"]=(a+e.x-x,b+e.y-y);self.schedule()
    def wheel(self,e):self.zoom(1 if e.delta>0 else -1)
    def zoom(self,step):
        self.session["zoom"]=max(1,min(3,self.session["zoom"]+(.22 if step>0 else -.22)))
        if self.session["zoom"]<=1:self.session["pan"]=(0,0)
        self.schedule()
    def pitch(self,w,h):
        c=self.cv
        hor=self.session["horizontal"]
        ratio=1.48 if hor else .675
        pw=min(w-30,(h-30)*ratio);ph=pw/ratio
        scale=self.session["zoom"]
        a,b=self.session["pan"]
        a=max(-pw*scale*.72,min(pw*scale*.72,a));b=max(-ph*scale*.72,min(ph*scale*.72,b))
        ox,oy=w/2+a,h/2+b
        pw*=scale;ph*=scale
        def xy(x,y):
            if hor:x,y=y,-x
            return ox+pw*x/2,oy-ph*y/2
        def line(a,b,**kw):return c.create_line(*xy(*a),*xy(*b),**kw)
        def rect(a,b,**kw):
            x0,y0=xy(*a);x1,y1=xy(*b)
            return c.create_rectangle(min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1),**kw)
        rect((-1,-1),(1,1),fill="#0b302d",outline="#588987",width=1)
        for j in range(0,10,2):
            rect((-1,-1+j*.2),(1,-.8+j*.2),fill="#103936",outline="")
        rect((-1,-1),(1,1),outline="#588987",width=1)
        line((-1,0),(1,0),fill="#668d87")
        x,y=xy(0,0);r=min(pw,ph)*.125
        c.create_oval(x-r,y-r,x+r,y+r,outline="#668d87")
        for a,b in ((1,1),(-1,-1)):
            rect((-.59,a),(.59,a-.32*b),outline="#668d87")
            rect((-.28,a),(.28,a-.107*b),outline="#668d87")
            rect((-.105,a),(.105,a+.05*b),outline="#86b2a7")
        return xy,rect

    def choose(self,title,rows,zone=None):
        self.zone=zone
        self.inspect(title,rows)
        self.schedule()

    def paint(self):
        self.pending=None
        c=self.cv;w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<90:return
        c.delete("all");hints={}
        self.tip.set("")
        if self.layer=="Aufstellung":
            side=self.sides[0]
            people=[p for p in self.game.get("players",()) if p.get("side")==side]
            maps.render_lineup(c,people,lambda uid:self.player(side,uid,uid_is_slot=False))
            return
        xy,rect=self.pitch(w,h)
        def point(side,pt):
            x,y=m.normalize_side(pt,side) if len(self.sides)>1 else pt
            return xy(x,y)
        def bind(obj,hint,fn=None):
            hints[obj]=hint
            if fn:c.tag_bind(obj,"<Button-1>",fn)
        def color(side):return OWN if side=="own" else OPP
        def name(side,r):
            ids=(self.game.get("event_players") or {}).get(side,{})
            return maps.label(ids,r.get("actor")) if maps.slot(r.get("actor")) else "Spieler offen"
        if self.layer in ("Aktionszonen","Offensive","Defensive","Ballverluste","Ballgewinne","Standards","Gefahrenzonen"):
            hi=max((len(v) for v in self.zone_rows.values()),default=1)
            for (x,y),rows in self.zone_rows.items():
                intensity=(len(rows)/hi)**.5
                co=f"#{int(25+65*intensity):02x}{int(54+104*intensity):02x}{int(56+77*intensity):02x}"
                box=rect((-1+x*2/3,1-y*2/3),(-1+(x+1)*2/3,1-(y+1)*2/3),fill=co,
                         stipple="gray50",outline=WARN if self.zone==(x,y) else "#709d95",width=2 if self.zone==(x,y) else 1)
                namez=maps.zone_name((x,y))
                counts=Counter(s for s,_,_ in rows)
                summary=f"{counts['own']} : {counts['other']}" if len(self.sides)>1 else str(len(rows))
                if self.layer=="Gefahrenzonen":
                    loss=sum(k=="Ballverlust" for _,k,_ in rows)
                    shots=len(rows)-loss
                    summary=f"{loss} V · {shots} S"
                    namez+=f" · {loss} Ballverluste, {shots} Schüsse"
                txt=c.create_text(*xy(-1+(x+.5)*2/3,1-(y+.5)*2/3),text=summary,fill=TEXT,font=("Segoe UI",12,"bold"))
                for item in (box,txt):
                    bind(item,namez+" · "+str(len(rows))+" belegte Aktionen",
                         lambda _,k=(x,y),n=namez,r=rows:self.choose(n,r,k))
        elif self.layer=="Passnetz":
            for side,net in self.net.items():
                chosen=net["links"][:10 if len(self.sides)==1 else 6]
                if not chosen and self.rows:
                    flows,_=maps.zone_flows([r for s,_,r in self.rows if s==side])
                    for (aa,bb),group in flows[:5]:
                        def center(z):return (-1+(z[0]+.5)*2/3,1-(z[1]+.5)*2/3)
                        x0,y0=point(side,center(aa));x1,y1=point(side,center(bb))
                        k=c.create_line(x0,y0,x1,y1,fill=color(side),width=2+3*len(group)/len(flows[0][1]),arrow="last",
                                        arrowshape=(9,11,4),tags=("workspace-zone-flow",))
                        line=f"{maps.zone_name(aa)} → {maps.zone_name(bb)}\n{maps.pass_text(group)} · Zonenweg, kein benannter Empfänger"
                        bind(k,line,lambda _,r=group,s=side,n=line:self.choose(n,[(s,"Pässe",a) for a in r]))
                for (a,b),rows in reversed(chosen):
                    p,q=net["players"][a],net["players"][b]
                    x0,y0=point(side,p["xy"]);x1,y1=point(side,q["xy"])
                    dx,dy=x1-x0,y1-y0
                    distance=math.hypot(dx,dy)
                    if distance<14:continue
                    ux,uy=dx/distance,dy/distance
                    mid=((x0+x1)/2-uy*10,(y0+y1)/2+ux*10)
                    attempts=net["attempted"].get((a,b),rows)
                    n=f"{p['name']} → {q['name']}\n{maps.pass_text(attempts)}\nNur Versuche mit belegtem Empfänger."
                    curve=c.create_line(x0+9*ux,y0+9*uy,*mid,x1-9*ux,y1-9*uy,smooth=True,arrow="last",
                              arrowshape=(8,10,4),width=1.5+4*len(rows)/len(chosen[0][1]),fill=color(side),
                              activefill=TEXT,tags=("workspace-pass-link",))
                    bind(curve,n,lambda _,r=attempts,s=side,n=n:self.choose(n,[(s,"Pässe",p) for p in r]))
                for a,p in net["players"].items():
                    x,y=point(side,p["xy"])
                    marker=c.create_oval(x-8,y-8,x+8,y+8,fill=SIDE,outline=color(side),width=2,tags=("workspace-player",))
                    text=c.create_text(x,y,text=p["shirt"] or "",fill=TEXT,font=("Segoe UI",8))
                    label_id=c.create_text(x+10,y,anchor="w",text=p["name"].split()[-1],fill=TEXT,font=("Segoe UI",8))
                    detail=p["name"]+" · "+(p["position"] or "Position offen")+"\n"+maps.pass_text(net["outgoing"].get(a,[]))+" ausgehend · Ø Passorte"
                    for k in (marker,text,label_id):
                        bind(k,detail,lambda _,s=side,a=a:self.player(s,a))
        else:
            listrows=[(s,k,r) for s,k,r in self.rows if m.valid_point(r.get("start"))]
            # Limit only the visual overlay. All selected events and KPIs remain available.
            if self.layer in ("Passwege","Flanken") and len(listrows)>120:
                if self.actor is not None:
                    listrows=listrows[:120]
                else:
                    stride=(len(listrows)+119)//120
                    listrows=listrows[::stride]
            for side,kind,row in listrows:
                x,y=point(side,row["start"])
                co=color(side)
                if self.layer in ("Passwege","Flanken") and m.valid_point(row.get("end")):
                    x1,y1=point(side,row["end"])
                    k=c.create_line(x,y,x1,y1,arrow="last",arrowshape=(7,9,3),width=1.5 if row.get("completed") else 1,
                      fill=co,dash=() if row.get("completed") else (3,3),activefill=TEXT,tags=("workspace-route",))
                else:
                    r=5+7*math.sqrt(min(1,row.get("xg") or 0))
                    k=c.create_oval(x-r,y-r,x+r,y+r,fill=co if row.get("result")=="Tor" else SIDE,outline=co,
                                    width=2,activefill=co,tags=("workspace-event",))
                n=f"{row.get('minute','—')}′ · {name(side,row)} · {row.get('result') or row.get('outcome') or kind}"
                if kind=="Pässe":n+="\n"+maps.pass_text([row])
                bind(k,n,lambda _,s=side,t=kind,r=row,n=n:self.choose(n,[(s,t,r)]))
            if len(listrows)<len(self.rows) and self.layer in ("Passwege","Flanken"):
                c.create_text(w-10,15,text=f"{len(listrows)} / {len(self.rows)} grafisch",anchor="e",fill=SUB,font=("Segoe UI",8))
        if not self.rows:
            c.create_text(w/2,h/2,text="Keine belegten Ereignisse für diese Auswahl.",fill=TEXT,font=("Segoe UI",11),
                          width=max(80,w-30))
        self.tip.set("Feld: "+self.layer+" · Klick für Details",hints)

def header_lines(game,name):
    a,x,y,b=m.scores(game,name)
    long=f"{a}    {x} : {y}    {b}" if game else a
    if not game:return long,"FM-Save · noch keine feste Partie ausgewählt"
    return long,"  ·  ".join((game.get("date") or "Datum offen",game.get("competition") or "Wettbewerb offen",
                       "Heimspiel" if game.get("own_side")=="home" else "Auswärts",
                       m.source_report(game)["status"]))

def _section_header(p,title,subtitle=""):
    label(p,title,16,TEXT,PANEL,True,padx=10,pady=4).pack(fill="x")
    if subtitle:label(p,subtitle,9,SUB,padx=10,pady=3).pack(fill="x")

def _action_bar(p,actions,captions):
    if not captions:return
    q=frame(p,SIDE);q.pack(fill="x",pady=(0,8))
    for title in captions:
        if title in actions:btn(q,title,actions[title]).pack(side="left",padx=(4,0),pady=4)

def render(parent,nav,game,games,allgames,team,session,actions,repeat,open_native,coach,season=()):
    """New main-window workbench; existing detailed tools remain available via named actions."""
    from analysis_view import num,trend
    from analysis_advanced import summary
    body=frame(parent,BG);body.grid(row=0,column=0,columnspan=3,rowspan=4,sticky="nsew")
    body.columnconfigure(0,weight=5,minsize=430);body.columnconfigure(1,weight=2,minsize=260);body.rowconfigure(2,weight=1)
    game=game or None
    own=(team or {}).get("club") or "Eigene Mannschaft"
    info=m.source_report(game)
    page=session.get("page") or "Übersicht"
    if page=="Saison & Entwicklung":
        a=frame(body);a.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        _section_header(a,"Saison & Entwicklung",f"{len(games)} gespeicherte Spiele in der Auswahl")
        chart=frame(body);chart.grid(row=2,column=0,sticky="nsew",padx=(0,8))
        _section_header(chart,"Chancenqualität im Verlauf","Eigene xG / gegnerische xG · fehlende Berichte werden nicht interpoliert")
        cv=canvas(chart);cv.bind("<Configure>",lambda _:trend(cv,games))
        pane=frame(body);pane.grid(row=2,column=1,sticky="nsew")
        _section_header(pane,"Vergleich zur Auswahl")
        for key,(value,n) in list(summary(games).items())[:8]:
            label(pane,f"{key}: {value if isinstance(value,str) else num(value,2)}  ·  {n}/{len(games)}",9,padx=10,pady=4).pack(fill="x")
        _action_bar(a,actions,("A/B-Vergleich","Spielersaison","Leo-Kennzahlen ↗","Teamform","Tabelle","Projekt 100"))
        return
    if not game:
        p=frame(body);p.grid(row=0,column=0,columnspan=2,sticky="ew")
        _section_header(p,"Noch keine feste Partie","Lade die Daten aus einem abgeschlossenen Spiel. Live und Aufnahmen bleiben getrennt.")
        _action_bar(p,actions,("Save-Statistiken lesen","Separates Archiv öffnen","Abfragen"))
        return
    if page=="Nachspiel-Labor":
        import post_match_view
        panel=frame(body,BG);panel.grid(row=2,column=0,columnspan=2,sticky="nsew")
        post_match_view.render(panel,game,own,session.setdefault("post_match_lab",{}))
        return
    if page=="LEO-Analyst":
        p=frame(body);p.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        _section_header(p,"LEO-Analyst","Beobachtung, Beleg, alternative Erklärung und Gegenprobe")
        q=frame(body);q.grid(row=2,column=0,sticky="nsew",padx=(0,8))
        findings=expert.inspect_match(game)
        for f in findings[:3]:
            label(q,f["Befund"],12,LEO,bold=True,padx=10,pady=4,wraplength=550).pack(fill="x")
            text(q,[f["Beleg"],f["Gegenprobe"],f["Grenze"]])
        if not findings:text(q,["Keine belastbare Auffälligkeit bei der vorhandenen Stichprobe."])
        p2=frame(body);p2.grid(row=2,column=1,sticky="nsew")
        _section_header(p2,"Datengrundlage")
        text(p2,[f"Teamberichte: {info['reports']}/2",f"Ereignisse: {info['events']}",
                 f"Schüsse mit Einzel-xG: {info['xg']}/{info['shots']}","Nur die gewählte Partie. Kein Live-Datenmix."])
        if edition.WITH_AI:
            btn(p2,"Mit Leo auswerten",lambda:coach({"Workspace":{"Ansicht":page,"Quelle":"FM-Save"}},save_only=True)).pack(anchor="w",padx=10,pady=8)
        return
    if page=="Übersicht":
        tilebar=frame(body,BG);tilebar.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        heading=frame(tilebar,SIDE);heading.pack(fill="x",pady=(0,5))
        label(heading,"PARTIE  /  TEAMVERGLEICH",8,OWN,SIDE,True,padx=8,pady=4).pack(side="left")
        label(heading,"Eigenes Team",8,OWN,SIDE,True,padx=6).pack(side="left")
        label(heading,"Gegner",8,OPP,SIDE,True,padx=6).pack(side="left")
        label(heading,"Kennzahl anklicken ↗",8,SUB,SIDE,padx=8).pack(side="right")
        tiles=frame(tilebar,BG);tiles.pack(fill="x")
        for i,(label0,(group,key,precision)) in enumerate(REPORT_GROUPS.items()):
            tiles.columnconfigure(i,weight=1,uniform="overview-stat")
            a,b=(num((game.get(k) or {}).get(key),precision) for k in ("own","other"))
            tile=score_tile(tiles,label0,a,b,lambda g=group:report_popup(parent,game,own,g))
            tile.grid(row=0,column=i,sticky="nsew",padx=(0,5))
    if page=="Gegneranalyse":
        layer=session.get("layer","Schüsse")
        sides=("other",)
    elif page=="Standards":
        layer=session.get("layer","Standards")
        sides=("own","other") if session.get("side")=="Beide" else ("other",) if session.get("side")=="Gegner" else ("own",)
    else:
        layer=session.get("layer","Passnetz" if page in ("Übersicht","Spieler & Verbindungen") else "Schüsse")
        sides=("own","other") if session.get("side")=="Beide" else ("other",) if session.get("side")=="Gegner" else ("own",)
    if page=="Übersicht" and not session.get("overview_layer_chosen"):
        # Keep the overview useful on fixtures with totals but no retained passes.
        passes=m.selection(game,"Passnetz",sides)
        if not any(m.valid_point(row.get("start")) and m.valid_point(row.get("end")) for _,_,row in passes):
            shots=m.selection(game,"Schüsse",sides)
            layer="Schüsse" if any(m.valid_point(row.get("start")) for _,_,row in shots) else "Spielbericht"
    if layer=="Aufstellung":sides=sides[:1]
    player_records={(side,key):record for side in sides for key,record in maps.participants(game,side).items()}
    people={key:record[0] for key,record in player_records.items()}
    current=session.get("actor")
    if current not in people:current=None
    if current is not None and layer=="Spielbericht":layer="Passwege"
    available={
       "Standards":("Standards","Flanken","Tore & Gegentore"),
       "Spieler & Verbindungen":("Passnetz","Passwege","Aktionszonen","Schüsse","Flanken","Tore & Gegentore","Ballverluste","Aufstellung"),
       "Taktikanalyse":("Aufstellung","Aktionszonen","Passnetz","Offensive","Defensive","Ballverluste"),
       "Übersicht":("Spielbericht",*m.LAYERS),
    }.get(page,m.LAYERS)
    if layer not in available:layer=available[0]
    toolbar=frame(body,SIDE);toolbar.grid(row=1,column=0,columnspan=2,sticky="ew",pady=(0,8))
    def change(k,v):
        session[k]=v
        if k=="layer" and page=="Übersicht":session["overview_layer_chosen"]=True
        repeat()
    select(toolbar,available,layer,lambda v:change("layer",v),17)
    if page!="Gegneranalyse" and layer!="Aufstellung":
        select(toolbar,m.SIDES,session.get("side","Eigene Mannschaft"),lambda v:change("side",v),18)
    elif layer=="Aufstellung" and page!="Gegneranalyse":
        select(toolbar,m.SIDES[:2],session.get("side","Eigene Mannschaft"),lambda v:change("side",v),18)
    split=frame(body,BG);split.grid(row=2,column=0,columnspan=2,sticky="nsew")
    split.columnconfigure(1,weight=5,minsize=360);split.columnconfigure(2,weight=2,minsize=208);split.rowconfigure(0,weight=1)
    def actor_select(key):
        session["actor"]=key
        if key is not None and layer in ("Aufstellung","Spielbericht"):
            session.update(layer="Passwege",overview_layer_chosen=True)
        repeat()
    rail=focus.mount(split,people,player_records,current,actor_select,labels=m.side_labels(game,own),
                     bg=SIDE,panel=PANEL,text=TEXT,muted=SUB,accent=OWN)
    rail.grid(row=0,column=0,sticky="nsew",padx=(0,8))
    if layer=="Spielbericht":
        group=session.get("overview_group","Passspiel")
        select(toolbar,tuple(REPORT_RATES),group,lambda v:change("overview_group",v),17)
        report=frame(split)
        report.grid(row=0,column=1,columnspan=2,sticky="nsew")
        report_graph(report,game,group,"Spielbericht · "+group)
        bar=frame(body,SIDE);bar.grid(row=3,column=0,columnspan=2,sticky="ew",pady=(8,0))
        btn(bar,"Grafik groß ↗",lambda:report_popup(parent,game,own,group)).pack(side="left",padx=4)
        label(bar,"Teamwerte aus dem Save. Einzelwege nur bei gespeicherten Ereignissen.",9,SUB,SIDE,padx=10).pack(side="left")
        return
    if current and layer in ("Passnetz","Passwege"):
        names={"Gespielte Pässe":"out","Erhaltene Pässe":"in","Beide Richtungen":"both"}
        match=next((k for k,v in names.items() if v==session.get("pass_role","out")),"Gespielte Pässe")
        select(toolbar,tuple(names),match,lambda x:change("pass_role",names[x]),16)
    span=None
    if layer!="Aufstellung":
        def time(v):
            session["period"]=v
            if v==m.PERIODS[-1]:
                from tkinter import simpledialog
                prior=session.get("span",(1,90))
                lo=simpledialog.askinteger("Anzeigezeit","Von Minute:",parent=parent,initialvalue=prior[0],minvalue=1,maxvalue=130)
                if lo is None:session["period"]=m.PERIODS[0];return repeat()
                hi=simpledialog.askinteger("Anzeigezeit","Bis Minute:",parent=parent,initialvalue=max(lo,prior[1]),minvalue=lo,maxvalue=130)
                if hi is None:session["period"]=m.PERIODS[0]
                else:session["span"]=(lo,hi)
            repeat()
        period=session.get("period",m.PERIODS[0])
        select(toolbar,m.PERIODS,period,time,17)
        span={m.PERIODS[1]:(1,45),m.PERIODS[2]:(46,130),m.PERIODS[3]:session.get("span",(1,90))}.get(period)
    restart=None
    if layer in ("Passnetz","Passwege","Flanken"):
        restart=session.get("restart","Alle Situationen")
        if page=="Standards":restart="Standards"
        else:select(toolbar,m.RESTARTS,restart,lambda v:change("restart",v),15)
    p=frame(split);p.grid(row=0,column=1,sticky="nsew",padx=(0,8))
    tools=frame(p,SIDE);tools.pack(fill="x")
    if current:
        tabs=frame(p,SIDE);tabs.pack(fill="x")
        label(tabs,people[current],10,OWN,SIDE,True,padx=8,pady=5).pack(side="left")
        for title,target in (("Pässe","Passwege"),("Tore","Tore & Gegentore"),("Flanken","Flanken"),
                             ("Schüsse","Schüsse"),("Ballverluste","Ballverluste")):
            if target in available:
                btn(tabs,title,lambda v=target:change("layer",v),layer==target).pack(side="left",padx=1,pady=3)
    pane=frame(split);pane.grid(row=0,column=2,sticky="nsew")
    inspect_title=tk.StringVar()
    label(pane,size=13,fg=TEXT,bold=True,textvariable=inspect_title,padx=10,pady=6,wraplength=340).pack(fill="x")
    contents=ttk.Notebook(pane);contents.pack(fill="both",expand=True,padx=8,pady=(0,5))
    summary_box=frame(contents);contents.add(summary_box,text="Befund")
    detail=frame(contents);contents.add(detail,text="Szenen")
    if page=="Übersicht" and not current:
        facts_tab=frame(contents);contents.insert(0,facts_tab,text="Fakten")
        report_graph(facts_tab,game,"Passspiel","Passspiel im Teamvergleich")
        contents.select(facts_tab)
        reporttab=frame(contents);contents.add(reporttab,text="Quoten")
        a,b=game.get("own") or {},game.get("other") or {}
        for title,n,d in cards.PAIRS:
            label(reporttab,title,9,OWN,bold=True,padx=10,pady=3).pack(fill="x")
            c=canvas(reporttab,75)
            c.bind("<Configure>",lambda _,c=c,n=n,d=d:cards.rings(c,a,b,n,d))
    evidence=frame(contents);contents.add(evidence,text="Quellen")
    text(evidence,[f"Teamberichte: {info['reports']}/2",f"Save-Ereignisse: {info['events']}",
                   f"Schüsse mit Einzel-xG: {info['xg']}/{info['shots']}",
                   f"Benannte Spieler in Ereignissen: {info['identified']}",
                   f"Eigene gespeicherte Starter: {info['starts']}/11",
                   "Laufwege und Tracking bleiben in ihrer separaten Aufnahme."])
    text_box=tk.Text(summary_box,bg=PANEL,fg=TEXT,width=30,height=12,font=("Segoe UI",10),borderwidth=0,highlightthickness=0,wrap="word",padx=9,pady=7)
    text_box.pack(fill="both",expand=True)
    view=ttk.Treeview(detail,show="headings",columns=("time","name","event"),height=7)
    for k,n,l in (("time","Min.",48),("name","Spieler",110),("event","Aktion",94)):
        view.heading(k,text=n);view.column(k,width=l,minwidth=38)
    sc=ttk.Scrollbar(detail,orient="vertical",command=view.yview);view.configure(yscrollcommand=sc.set)
    sc.pack(side="right",fill="y");view.pack(side="left",fill="both",expand=True)
    picked=[]
    def note(string):
        text_box.configure(state="normal");text_box.delete("1.0","end");text_box.insert("1.0",string);text_box.configure(state="disabled")
    def who(s,a):return maps.label((game.get("event_players") or {}).get(s,{}),a) if maps.slot(a) else "Spieler offen"
    def event_text(s,k,r):
        return r.get("result") or r.get("outcome") or r.get("type") or k
    limit=200
    def list_rows(rows):
        picked[:]=rows
        view.delete(*view.get_children())
        for i,(side,k,row) in enumerate(rows[:limit]):
            view.insert("","end",iid=str(i),values=(f"{row.get('minute','—')}′",who(side,row.get("actor")),event_text(side,k,row)))
        if len(rows)>limit:view.insert("","end",values=("","Weitere",f"{len(rows)-limit}"))
    def inspect(title,rows):
        inspect_title.set(title)
        list_rows(rows)
        if len(rows)==1:
            side,k,r=rows[0]
            direct=m.scene(game,side,r) if k in {"Schüsse","Tor","Gehalten","Daneben","Geblockt"} or r.get("event") is not None else None
            notes=[event_text(side,k,r),who(side,r.get("actor"))+f" · {r.get('minute','—')}′"]
            if k=="Pässe":notes.append(maps.pass_text([r]))
            if r.get("receiver") is not None:notes.append("Empfänger: "+who(side,r["receiver"]))
            for key,cap in (("xg","Einzel-xG"),("body","Körperteil"),("restart","Situation"),("height","Höhe"),("depth","Flankentiefe")):
                if r.get(key) is not None:notes.append(cap+": "+(num(r[key],3) if key=="xg" else str(r[key])))
            if direct:
                if direct["assist"]:notes.append("Über Spielbericht abgeglichener letzter Pass: "+who(side,direct["assist"]["actor"]))
                if direct["chain"]:notes.append("Gespeicherte Kette: "+" → ".join(who(side,q.get("actor")) for q in direct["chain"]+[r]))
                if direct["direct"]:notes.append("Verknüpftes Zuspiel: "+str(direct["direct"].get("kind","Pass")))
                notes.append("Ursprung durch einen bestimmten Ballverlust: nicht automatisch belegt.")
            note("\n\n".join(notes))
        else:
            c=Counter(event_text(s,k,r) for s,k,r in rows)
            pass_rows=[r for _,k,r in rows if k=="Pässe"]
            rollup=maps.pass_text(pass_rows)+"\n\n" if pass_rows else ""
            note(rollup+f"{len(rows)} belegte Ereignisse.\n\n"+"\n".join(f"{n}: {v}" for n,v in c.most_common(9)))
        contents.select(summary_box)
    def event_selected(_):
        selected=view.selection()
        if selected and selected[0].isdigit():
            side,k,r=picked[int(selected[0])]
            inspect(event_text(side,k,r),[(side,k,r)])
    # Double click or Return to avoid recursive selection updates.
    view.bind("<Double-1>",event_selected);view.bind("<Return>",event_selected)

    def player(side,slot,uid_is_slot=True):
        if not uid_is_slot:
            matched=[k for k,item in player_records.items() if k[0]==side and item[1]
                     and str(item[1].get("id"))==str(slot)]
            if len(matched)!=1:
                inspect_title.set("Spieler nicht zum Ereignis verknüpft")
                note("Eine Startposition ist gespeichert, aber keine eindeutige Ereignis-ID.");return
            _,slot=matched[0]
        if (side,slot) not in people:return
        session["actor"]=(side,slot)
        if layer=="Aufstellung":session["layer"]="Aktionszonen"
        repeat()
    def full():
        pop=tk.Toplevel(parent,bg=BG)
        pop.title("LEO / "+layer+" / "+game["opponent"])
        pop.attributes("-fullscreen",True)
        top=frame(pop,SIDE);top.pack(fill="x")
        label(top,layer+"   ·   "+game["opponent"],14,TEXT,SIDE,True,padx=12,pady=8).pack(side="left")
        btn(top,"Schließen (Esc)",pop.destroy).pack(side="right",padx=8)
        note0=tk.StringVar(value="Szene oder Verbindung anklicken")
        detailpane=frame(pop);detailpane.pack(side="right",fill="y",padx=10,pady=5)
        label(detailpane,size=12,fg=TEXT,textvariable=note0,padx=10,pady=8,wraplength=310).pack(fill="x")
        facts=tk.Text(detailpane,width=35,height=10,bg=PANEL,fg=TEXT,wrap="word",padx=10,pady=8,
                      borderwidth=0,highlightthickness=0,font=("Segoe UI",10),state="disabled")
        facts.pack(fill="both",expand=True)
        pane2=frame(pop,SIDE);pane2.pack(fill="both",expand=True,padx=10,pady=5)
        projection=dict(session,pan=(0,0))
        def full_details(title,rows):
            note0.set(title.split("\n",1)[0])
            if pane.winfo_exists():
                inspect(title,rows)
                content=text_box.get("1.0","end-1c")
            else:
                passes=[r for _,k,r in rows if k=="Pässe"]
                content=(maps.pass_text(passes)+"\n\n" if passes else "")+f"{len(rows)} belegte Ereignisse."
            facts.configure(state="normal");facts.delete("1.0","end");facts.insert("1.0",content);facts.configure(state="disabled")
        replay=Board(pane2,own,game,projection,layer,sides,current,span,restart,full_details,
                     lambda s,a,uid_is_slot=True:note0.set(who(s,a) if uid_is_slot else "Gespeicherte Matchposition"),pop.destroy)
        start_note=[]
        for side in sides:
            side_rows=[r for s,k,r in replay.rows if s==side and k=="Pässe"]
            if side_rows:
                start_note.append(m.side_labels(game,own)[side]+": "+maps.pass_text(side_rows))
        start_note.append(f"{len(replay.rows)} belegte Ereignisse. Eine Szene oder Verbindung anklicken.")
        facts.configure(state="normal");facts.insert("1.0","\n\n".join(start_note));facts.configure(state="disabled")
        btn(top,"+",lambda:replay.zoom(1)).pack(side="right",padx=3)
        btn(top,"−",lambda:replay.zoom(-1)).pack(side="right",padx=3)
        pop.bind("<Escape>",lambda _:pop.destroy())
    board=Board(p,own,game,session,layer,sides,current,span,restart,inspect,player,full)
    btn(tools,"Vollansicht ↗",full).pack(side="right",padx=4)
    if layer!="Aufstellung":
        btn(tools,"Ansicht drehen",lambda:change("horizontal",not session["horizontal"])).pack(side="right",padx=4)
        btn(tools,"+",lambda:board.zoom(1)).pack(side="right")
        btn(tools,"−",lambda:board.zoom(-1)).pack(side="right")
    label(tools,layer,11,OWN,SIDE,True,padx=8).pack(side="left")
    if span:label(tools,f"Anzeige-Min. {span[0]}–{span[1]}",8,SUB,SIDE).pack(side="left")
    inspect_title.set(people[current] if current else "Was ist belegt?")
    lines=[f"{len(board.rows)} ausgewählte Ereignisse · {info['events']} im Save für diese Partie."]
    if layer=="Aufstellung":lines=["Gespeicherte Matchpositionen. Keine berechnete MB-/OB-Aufstellung."]
    if layer=="Passnetz":
        lines.append("Knoten zeigen Ø Passorte, keine Aufstellung. Dicke Pfeile = mehr angekommene Pässe.")
        for side in sides:
            data=m.pass_stats(board.rows,side)
            lines.append(m.side_labels(game,own)[side]+": "+", ".join(f"{v} {n}" for n,v in data.items()))
    if layer=="Aktionszonen":lines.append("Dichte gespeicherter Aktionen. Keine Aufenthalts-Heatmap.")
    if layer=="Gefahrenzonen":lines.append("V = Ballverluste, S = Schüsse. Dargestellt sind Ereignisorte, keine modellierte Raumkontrolle oder Ursache.")
    if len(sides)>1:lines.append("Ein gemeinsames Feld: eigenes Team greift nach rechts/oben an. Gegenseite wird gespiegelt.")
    if layer in ("Flanken","Standards"):
        lines.append("Flankenhöhe nur aus gültiger separater Aufnahme. Keine Schätzung aus Endpunkten.")
        from collections import Counter as counts
        side_data=counts(r.get("flank") for _,_,r in board.rows if r.get("flank"))
        if side_data:lines.append("Startseite: "+", ".join(f"{n} {k}" for k,n in side_data.most_common()))
        contacts=sum(bool(r.get("contact")) for _,_,r in board.rows)
        if contacts:lines.append(f"{contacts} eindeutige erste Kontakte in dieser Auswahl.")

    if layer in ("Ballverluste","Defensive"):lines.append("Zeitnähe ist keine Ursache. Ein Gegentor wird keinem Spieler ohne Verknüpfung zugerechnet.")
    if layer!="Aufstellung":
        halves,warning=m.compare_windows(game,layer,sides,current,restart,pass_role=session.get("pass_role","out"))
        lines.append(f"Min. 1–45: {halves[0]} / ab Min. 46: {halves[1]}. "+warning)
    if page=="Taktikanalyse":
        lines.append("Soll-/Ist-Details öffnen. Ohne verifiziertes Tracking keine gemessene Linienhöhe.")
    if page=="Gegneranalyse":
        rival=[x for x in allgames if x.get("opponent_id")==game.get("opponent_id") and x.get("opponent_id") is not None]
        lines.append(f"{len(rival)} direkte Partien in diesem Save. Das ist keine vollständige Gegnerform gegen andere Vereine.")
    if current and layer!="Aufstellung":
        actual=player_records[current][1]
        if isinstance(current[1],tuple):
            lines.append("Spieler aus dem Matchbericht. Keine eindeutige Verknüpfung zu einzelnen Ereignissen oder Passwegen.")
        if summary:=maps.report_pass_text(actual):lines.append(summary)
        if actual:
            evidence=[f"{label0}: {num(actual.get(key),2)}" for key,label0 in
                      (("minutes","Minuten"),("goals","Tore"),("assists","Vorlagen"),("expected_goals","xG"))
                      if actual.get(key) is not None]
            lines.append(f"{people[current]} · "+(actual.get("match_position") or "Position offen")+
                         (" · "+", ".join(evidence) if evidence else ""))
    if page=="Übersicht" and not current and (findings:=expert.inspect_match(game)):
        lines.append(findings[0]["Befund"]+"\n"+findings[0]["Beleg"])
    note("\n\n".join(lines))
    if board.rows:list_rows(board.rows)
    if layer=="Tore & Gegentore" and board.rows:
        s,k,r=board.rows[0]
        inspect(f"{r.get('minute','—')}′ · {who(s,r.get('actor'))}",[(s,k,r)])
        list_rows(board.rows)
    btn(pane,"Gefilterte Szenen" if current else "Alle Ereignisse",lambda:(inspect_title.set("Ausgewählte Szenen"),list_rows(board.rows),contents.select(detail))).pack(anchor="e",padx=8,pady=4)
    if page in ("Spielanalyse","Übersicht"):options=("Tore & Karten","Passlabor","Ballwechsel","Flankenstudio")
    elif page=="Taktikanalyse":options=("Taktik-Soll/Ist","A/B-Vergleich","Ballwechsel")
    elif page=="Spieler & Verbindungen":options=("Duos & Szenen","Spieler-Overlay","Spielersaison")
    elif page=="Standards":options=("Tore & Karten","Flankenstudio")
    else:options=("Teamform","Tabelle")
    bbar=frame(body,SIDE);bbar.grid(row=3,column=0,columnspan=2,sticky="ew",pady=(8,0))
    menu(bbar,"Details",[(x,actions[x]) for x in options if x in actions]).pack(side="left",padx=4)
    if page in ("Übersicht","Spielanalyse") and layer!="Tore & Gegentore":
        btn(bbar,"Tor-Werkstatt",lambda:change("layer","Tore & Gegentore")).pack(side="left",padx=4)
    if layer=="Aktionszonen":btn(bbar,"FM-Heatmap separat ↗",lambda:open_native("Heatmap")).pack(side="left",padx=4)
    elif layer=="Passnetz":btn(bbar,"FM-Karte separat ↗",lambda:open_native("Passnetz")).pack(side="left",padx=4)
    if edition.WITH_AI:
        btn(bbar,"Auswahl mit Leo",lambda:coach({"Workspace":{"Ansicht":page,"Karte":layer,"Mannschaft":sides,
                 "Spieler":people.get(current),"Minutenfilter":span,"Situationen":restart,
                 "Ereignisse":len(board.rows),"Quelle":"FM-Save · Analyseansicht"}},save_only=True)).pack(side="right",padx=5)


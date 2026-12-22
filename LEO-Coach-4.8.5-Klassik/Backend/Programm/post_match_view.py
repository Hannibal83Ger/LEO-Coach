"""Native 21:9 post-match lab, mounted inside Studio's existing Data Center."""
import tkinter as tk
from tkinter import ttk
from collections import Counter
import math
import post_match_model as m
BG="#08111D"; CARD="#111E2E"; MAP="#0D231F"; EDGE="#294154"; DIM="#A3B5C9"; WHITE="#EDF6FF"
TEAL="#4BF7D6"; PINK="#FF819D"; LIME="#C3F66F"; ORANGE="#FFC36F"; VIOLET="#B7A1FF"
COL={"own":TEAL,"other":PINK}
def box(parent,bg=CARD):return tk.Frame(parent,bg=bg,highlightthickness=0)
def txt(parent,value,size=10,color=WHITE,bg=CARD,bold=False,**kw):
    return tk.Label(parent,text=value,bg=bg,fg=color,font=("Segoe UI",size,"bold" if bold else "normal"),anchor="w",justify="left",**kw)
def button(parent,caption,fn,active=False):
    return tk.Button(parent,text=caption,command=fn,bg=TEAL if active else "#1D3045",fg=BG if active else WHITE,activebackground=EDGE,activeforeground=WHITE,
                     padx=9,pady=5,relief="flat",bd=0,highlightthickness=0,cursor="hand2",font=("Segoe UI",9,"bold"))
def format_n(n):
    if not m.number(n):return "–"
    return f"{n:,.0f}".replace(","," ") if int(n)==n else f"{n:.2f}".replace(".",",")
def tint(low,high,u):
    a=bytes.fromhex(low[1:]);b=bytes.fromhex(high[1:]);return "#"+"".join(f"{round(x+(y-x)*max(0,min(1,u))):02x}" for x,y in zip(a,b))
class Lab:
    def __init__(self,parent,game,team,session,expanded=False):
        self.parent,self.game,self.team,self.state,self.expanded=parent,game,team,session,expanded
        self.body=box(parent,BG);self.body.pack(fill="both",expand=True)
        self.body.columnconfigure(0,weight=5,minsize=360);self.body.columnconfigure(1,weight=3,minsize=305);self.body.rowconfigure(2,weight=1)
        title=box(self.body);title.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        txt(title,"  LEO  /  DATA CENTER  /  NACH DEM ABPFIFF",9,TEAL,bold=True,pady=3).pack(fill="x")
        txt(title,f"  {team}  {game['gf']} : {game['ga']}  {game['opponent']}",19,bold=True,pady=2).pack(side="left",fill="x",expand=True)
        source="LEO-Ereignisarchiv" if game.get("scene_source") else "FM-Spielstand"
        txt(title,game["date"]+"  •  "+source,9,DIM,padx=12).pack(side="right")
        if not expanded:button(title,"↗ Großansicht",self.open).pack(side="right",padx=6,pady=5)
        self.controls=box(self.body);self.controls.grid(row=1,column=0,columnspan=2,sticky="ew",pady=(0,8))
        self.map=tk.Canvas(self.body,bg=MAP,highlightthickness=1,highlightbackground=EDGE)
        self.map.grid(row=2,column=0,sticky="nsew",padx=(0,8))
        self.map.bind("<Configure>",lambda _:self.redraw())
        self.sidebar=box(self.body);self.sidebar.grid(row=2,column=1,sticky="nsew")
        self.sidebar.columnconfigure(0,weight=1);self.sidebar.rowconfigure(2,weight=1)
        self.report=tk.Canvas(self.sidebar,bg=CARD,height=160,highlightthickness=0)
        self.report.grid(row=0,column=0,sticky="ew");self.report.bind("<Configure>",lambda _:self.draw_report())
        self.xg=tk.Canvas(self.sidebar,bg=CARD,height=130,highlightthickness=0)
        self.xg.grid(row=1,column=0,sticky="ew");self.xg.bind("<Configure>",lambda _:self.draw_xg())
        self.relations=box(self.sidebar);self.relations.grid(row=2,column=0,sticky="nsew")
        self.fact=tk.StringVar(master=parent)
        tk.Label(self.body,textvariable=self.fact,anchor="w",justify="left",bg=CARD,fg=WHITE,padx=9,pady=5,font=("Segoe UI",9)).grid(row=3,column=0,columnspan=2,sticky="ew",pady=(7,0))
        self.phase=self.state.get("phase","Allgemein");self.view=self.state.get("view","Aktionsdichte")
        self.side=self.state.get("side","Eigenes Team")
        self.period=self.state.get("period","90+ Minuten");self.detail="Alle";self.actor=None
        if self.phase not in m.GROUPS:self.phase="Allgemein"
        if self.view not in m.VIEWS[self.phase]:self.view=m.VIEWS[self.phase][0]
        self.make_controls()
    def open(self):
        top=tk.Toplevel(self.parent,bg=BG);top.title("LEO / Nachspiel-Labor");top.geometry("1480x920");top.minsize(800,650)
        top.bind("<Escape>",lambda _:top.destroy())
        Lab(top,self.game,self.team,dict(self.state),True)
    def set(self,key,val):
        setattr(self,key,val)
        if key in ("phase","view","side","period"):self.state[key]=val
        if key in ("phase","view"):self.detail="Alle"
        if key=="phase":self.view=m.VIEWS[val][0];self.state["view"]=self.view
        if key=="side":self.actor=None
        self.make_controls()
    def combo(self,p,items,value,key,width):
        c=ttk.Combobox(p,values=items,state="readonly",width=width)
        c.set(value if value in items else items[0]);c.pack(side="left",padx=(0,6),pady=4)
        c.bind("<<ComboboxSelected>>",lambda _:self.set(key,c.get()))
    def make_controls(self):
        for child in self.controls.winfo_children():child.destroy()
        top=box(self.controls);top.pack(fill="x",padx=8)
        bottom=box(self.controls);bottom.pack(fill="x",padx=8)
        for key in m.GROUPS:button(top,key,lambda k=key:self.set("phase",k),key==self.phase).pack(side="left",padx=(0,5),pady=3)
        self.combo(top,m.VIEWS[self.phase],self.view,"view",24)
        self.combo(bottom,("Eigenes Team","Gegner","Beide"),self.side,"side",23)
        self.combo(bottom,("90+ Minuten","Minute 1–45","Ab Minute 46"),self.period,"period",15)
        opts=("Alle",)
        if self.view in ("Passwege","Flanken","Standards"):opts+=("Angekommen","Nicht angekommen","Schlüsselpass","Chancenmarker","Progressiv (LEO)")
        if "Schüsse" in self.view or self.view=="Gegnerische Abschlüsse":opts+=("Tore",)
        if len(opts)>1:self.combo(bottom,opts,self.detail,"detail",17)
        side_scope=self.sides()
        actors={}
        for side in side_scope:
            fields={r.get("actor") for k in ("passes","crosses","shots","actions") for r in m.rows(self.game,side,k)}
            for slot in sorted(x for x in fields if type(x) is int):
                actors[f"{m.name(self.game,side,slot)}  [{side}, {slot}]"]=(side,slot)
        self.actor_labels=actors
        if self.actor not in actors.values():self.actor=None
        if actors:
            p=ttk.Combobox(bottom,values=("Alle Spieler",*actors),state="readonly",width=27)
            p.set(next((k for k,v in actors.items() if v==self.actor),"Alle Spieler"));p.pack(side="left",padx=(0,6))
            p.bind("<<ComboboxSelected>>",lambda _:self.set("actor",actors.get(p.get())))
        self.refresh()
    def sides(self):
        if self.view=="Gegnerische Abschlüsse":return ("other",)
        return ("own","other") if self.side=="Beide" else ("other",) if self.side=="Gegner" else ("own",)
    def refresh(self):
        p={"Minute 1–45":(1,45),"Ab Minute 46":(46,130)}.get(self.period,(1,130))
        self.pairs=m.projection(self.game,self.view,self.sides(),self.phase,self.detail,p,self.actor)
        hits=len(self.pairs)
        self.fact.set(f"{self.view}  •  {hits} belegte Einträge  •  Karte anklicken für Szenendetails" if hits else f"{self.view}: keine belegten Ereignisse für diese Auswahl.")
        self.redraw();self.draw_report();self.draw_xg();self.draw_relations()
    def redraw(self):
        if not hasattr(self,"pairs"):return
        c=self.map;w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<120:return
        c.delete("all")
        ph=min(h-63,(w-54)*105/68);pw=ph*68/105;x0=(w-pw)/2;y0=34
        def xy(p):
            x,y=p
            return x0+(1+max(-1,min(1,x)))*pw/2,y0+(1-max(-1,min(1,y)))*ph/2
        c.create_rectangle(x0,y0,x0+pw,y0+ph,fill=MAP,outline="#648E82",width=2)
        for ix in range(1,10):
            a=xy((ix/5-1,-1));b=xy((ix/5-1,1));c.create_line(*a,*b,fill="#18382F")
        for iy in range(1,10):
            a=xy((-1,iy/5-1));b=xy((1,iy/5-1));c.create_line(*a,*b,fill="#18382F")
        if self.view=="Aktionsdichte":
            cells=m.density(self.pairs);peak=max(cells.values(),default=1)
            for (s,x,y),n in cells.items():
                a=xy((x/8-1,y/11-1));b=xy(((x+1)/8-1,(y+1)/11-1))
                if len(self.sides())==2:
                    middle=(a[0]+b[0])/2
                    a=(middle,a[1]) if s=="other" else a;b=(middle,b[1]) if s=="own" else b
                color=tint(MAP,COL[s],.18+.82*(n/peak)**.55)
                it=c.create_rectangle(a[0],b[1],b[0],a[1],fill=color,outline="")
                c.tag_bind(it,"<Button-1>",lambda _,s=s,n=n:self.fact.set(f"{self.team if s=='own' else self.game['opponent']} · Rasterzelle: {n} Ereignis-Startpunkte"))
            low="Startpunktdichte, keine Laufweg-Heatmap · bei zwei Teams: Zelle links eigenes Team, rechts Gegner"
        else:
            low="Linien zeigen Start → Ziel, nicht den exakten Ballflug."
        c.create_line(*xy((-1,0)),*xy((1,0)),fill="#76A99A")
        for sign in (-1,1):
            c.create_rectangle(*xy((-.595,sign*.686)),*xy((.595,sign)),outline="#76A99A")
            c.create_rectangle(*xy((-.269,sign*.895)),*xy((.269,sign)),outline="#76A99A")
        a=xy((0,0));rr=pw*.133
        c.create_oval(a[0]-rr,a[1]-rr,a[0]+rr,a[1]+rr,outline="#76A99A")
        if self.view!="Aktionsdichte":
            if self.view=="Passverbindungen":
                pairs=[x for x in self.pairs if x[2].get("completed") is True and x[2].get("receiver") is not None and m.point(x[2].get("end"))]
                ranks=m.connections(pairs)
                top={k for k,v in ranks.most_common(9)}
                bundles={}
                for s,k,r,_ in pairs:
                    key=(s,r.get("actor"),r.get("receiver"))
                    if key in top:bundles.setdefault(key,[]).append(r)
                for (s,a,b),batch in bundles.items():
                    def mean(field):return tuple(sum(r[field][i] for r in batch)/len(batch) for i in range(2))
                    start,end=mean("start"),mean("end")
                    c.create_line(*xy(start),*xy(end),arrow="last",fill=tint(MAP,COL[s],.93),width=min(7,1+len(batch)/4))
                    mx,my=xy(((start[0]+end[0])/2,(start[1]+end[1])/2))
                    c.create_text(mx,my,text=str(len(batch)),fill=WHITE,font=("Segoe UI",9,"bold"))
                low="Gemittelte Start- und Zielorte je Duo, keine Spieler-Durchschnittspositionen."
            else:
                order=sorted(self.pairs,key=lambda a:bool(a[2].get("key_pass") or a[2].get("result")=="Tor"))
                dense=len(order)>120
                for s,k,r,shot in order:
                    x,y=xy(r["start"])
                    color=ORANGE if r.get("key_pass") or r.get("result")=="Tor" else VIOLET if r.get("chance_marked") else COL[s]
                    if k in ("passes","crosses"):
                        if not m.point(r.get("end")):continue
                        color=tint(MAP,color,.40 if dense and color==COL[s] else .93)
                        it=c.create_line(x,y,*xy(r["end"]),fill=color,width=2 if r.get("key_pass") or shot else 1,arrow="last",arrowshape=(6,8,2),
                                         dash=(4,3) if r.get("completed") is False else ())
                        if shot and m.point(shot.get("start")):
                            xx,yy=xy(shot["start"]);c.create_oval(xx-4,yy-4,xx+4,yy+4,outline=ORANGE,width=2)
                    else:
                        xg=r.get("xg");rad=4+(8*math.sqrt(xg) if k=="shots" and m.number(xg) and xg>=0 else 0)
                        it=c.create_oval(x-rad,y-rad,x+rad,y+rad,outline=color,fill=color if r.get("on_target") is True or k=="actions" else MAP,width=2)
                    c.tag_bind(it,"<Button-1>",lambda _,s=s,k=k,r=r,t=shot:self.inspect(s,k,r,t))
        c.create_text(w/2,15,text="↑  EIGENE ANGRIFFSRICHTUNG JE TEAM  /  AUS DEM SAVE",fill=TEAL,font=("Segoe UI",9,"bold"))
        c.create_text(w/2,h-15,text=low,fill=DIM,font=("Segoe UI",9),width=w-12)
        if not self.pairs:c.create_text(w/2,h/2,text="KEINE BELEGTEN KOORDINATEN",fill=WHITE,font=("Segoe UI",11,"bold"))
    def inspect(self,s,k,r,t):
        actors=m.name(self.game,s,r.get("actor"))
        if r.get("receiver") is not None:actors+=" → "+m.name(self.game,s,r["receiver"])
        extra=["Schlüsselpass" if r.get("key_pass") else "", "Chancenmarker" if r.get("chance_marked") else "",
               "Fortschritt (LEO)" if k=="passes" and m.progression(r) else ""]
        if t:extra.append("verknüpfter Schuss "+str(t.get("result"))+" • xG "+format_n(t.get("xg")))
        self.fact.set("  ·  ".join(str(x) for x in (self.team if s=="own" else self.game["opponent"],f"{r.get('minute')}′:{r.get('second',0):02}",actors,r.get("type") or r.get("result") or r.get("outcome"),r.get("restart"),*extra) if x))
    def draw_report(self):
        c=self.report;w=c.winfo_width()
        if w<100:return
        c.delete("all")
        c.create_text(10,12,text="TEAMVERGLEICH  /  GANZE PARTIE",anchor="w",fill=TEAL,font=("Segoe UI",9,"bold"))
        c.create_text(w-10,12,text="Eigenes Team  /  Gegner",anchor="e",fill=DIM,font=("Segoe UI",8))
        fields={
          "Allgemein":(("xG","expected_goals"),("Pässe angekommen","passes_completed"),("Ballbesitz %","possession_percent")),
          "Offensiv":(("Schüsse","shots"),("xG","expected_goals"),("Flanken angekommen","crosses_completed")),
          "Defensiv":(("Tacklings gewonnen","tackles_completed"),("Luftduelle gewonnen","headers_won"),("Fouls","fouls_made"))
        }[self.phase]
        for j,(label,key) in enumerate(fields):
            a,b=((self.game.get(s) or {}).get(key) for s in m.SIDES);top=max([1]+[x for x in (a,b) if m.number(x)])
            y=34+j*40;c.create_text(10,y,text=label,fill=WHITE,anchor="w",font=("Segoe UI",9))
            for k,(side,x) in enumerate(zip(m.SIDES,(a,b))):
                yy=y+11+k*9;c.create_rectangle(10,yy,w-55,yy+5,fill=EDGE,outline="")
                if m.number(x):c.create_rectangle(10,yy,10+(w-65)*max(0,x)/top,yy+5,fill=COL[side],outline="")
                c.create_text(w-10,yy+2,text=format_n(x),fill=COL[side],anchor="e",font=("Segoe UI",8))
    def draw_xg(self):
        c=self.xg;w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<85:return
        c.delete("all")
        c.create_text(10,12,text="EINZEL-xG  /  GANZE PARTIE",fill=TEAL,anchor="w",font=("Segoe UI",9,"bold"))
        sides=[m.cumulative(self.game,s) for s in m.SIDES];x=32;y=h-29
        top=max([.3]+[rows[-1][1] for rows,_,_ in sides if rows])
        maxt=max([90]+[rows[-1][0] for rows,_,_ in sides if rows])
        for frac in (0,.5,1):
            yy=y-frac*(h-57);c.create_line(x,yy,w-15,yy,fill=EDGE)
        for side,(rows,num,allnum) in zip(m.SIDES,sides):
            if rows:
                points=[x,y]
                for minute,value in rows:
                    xx=x+minute/maxt*(w-47);yy=y-value/top*(h-57)
                    points.extend((xx,points[-1],xx,yy))
                points.extend((w-15,points[-1]));c.create_line(*points,fill=COL[side],width=2)
            else:continue
        if not any(n for _,n,_ in sides):c.create_text(w/2,h/2,text="Keine belegten Einzel-xG",fill=DIM)
        c.create_text(10,h-10,text="Einzel-xG vorhanden: "+" / ".join(f"{n} von {tot} Schüssen" for _,n,tot in sides),fill=DIM,anchor="w",font=("Segoe UI",8))
    def draw_relations(self):
        p=self.relations
        for child in p.winfo_children():child.destroy()
        wrap=max(265,p.winfo_width()-20)
        txt(p,"  ZUSAMMENHÄNGE  /  BELEGTE KETTEN",9,TEAL,bold=True,pady=5).pack(fill="x")
        flows=m.connections(self.pairs) if self.view in ("Passwege","Passverbindungen") else m.connections(m.projection(self.game,"Passverbindungen",self.sides(),self.phase,"Alle",actor=self.actor))
        for (s,x,y),n in flows.most_common(3):
            txt(p,f"{m.name(self.game,s,x)} → {m.name(self.game,s,y)}  ·  {n} Pässe",9,COL[s],padx=9,wraplength=wrap).pack(fill="x")
        if not flows:txt(p,"Keine belastbaren Passduos in dieser Auswahl.",9,DIM,padx=9,wraplength=wrap).pack(fill="x")
        pairs=[(s,k,r,t) for s in self.sides() for k,r,t in m.chains(self.game,s) if self.actor is None or self.actor==(s,r.get("actor"))]
        pairs.sort(key=lambda t:(t[3].get("xg") or 0),reverse=True)
        txt(p,f"  Zuspiel → Abschluss: {len(pairs)} belegte Verknüpfungen",9,ORANGE,bold=True,pady=5).pack(fill="x")
        for s,k,r,t in pairs[:3]:
            txt(p,f"{r['minute']}′  {m.name(self.game,s,r.get('actor'))} → {m.name(self.game,s,t.get('actor'))} | {t.get('result','?')} · {format_n(t.get('xg'))} xG",9,WHITE,padx=9,wraplength=wrap).pack(fill="x")
        if pairs:button(p,"Ketten auf der Karte öffnen",lambda:self.jump("Schussentstehung")).pack(anchor="w",padx=8,pady=4)
        saved=self.game.get("event_paths") or {}
        if saved:
            txt(p,f"{len(saved)} rohe Positionspfade separat vorhanden. Keine Spieler-Heatmap ohne gesicherte Zuordnung und Skalierung.",8,DIM,padx=9,wraplength=wrap,pady=4).pack(fill="x")
    def jump(self,view):
        self.phase="Offensiv";self.state["phase"]=self.phase
        self.set("view",view)
def render(parent,game,team,state):
    return Lab(parent,game,team,state)


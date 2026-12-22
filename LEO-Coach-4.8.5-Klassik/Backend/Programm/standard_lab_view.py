"""FM-inspired standards board with locally generated routines."""
import tkinter as tk
from tkinter import ttk,filedialog
from pathlib import Path
import json,re
import zipper_theme as z
import standard_lab as model
import standards_fm27 as fm
import classic_data41 as shared
def profile_candidates(d,include_substitutes=False):
    import gem_intelligence
    ctx=shared.context(d)
    src=getattr(d,"committed_src",None)
    if not ctx or not src:return []
    doc,_,_,_=ctx
    picks=doc["stored_selection"]["starters"]
    if include_substitutes:picks=picks+doc["stored_selection"].get("substitutes",[])
    if not picks:return []
    result=[]
    for p in picks:
        name=p.get("player_name")
        uid=p.get("player_uid")
        if not name or type(uid) is not int or uid<=0:continue
        if p.get("team_id")!=doc["team"]["team_id"] or p.get("club_uid")!=doc["team"]["club_uid"]:continue
        matches=d.db.execute("select n,name,position,raw from players where src=? and tag=? limit 2",
                             (src,str(uid))).fetchall()
        if len(matches)!=1:continue
        row=matches[0]
        if type(row["n"]) is not int or row["n"]<=0:continue
        fields={re.sub(r"[^a-z0-9]","",k.lower()):v for k,v in gem_intelligence.adjusted_attributes(row["raw"]).items() if isinstance(k,str)}
        pos=(row["position"] or "").upper()
        result.append(dict(uid=uid,name=name,keeper=pos in {"TW","GK","TORWART"},attributes=fields))
    return result if len({x["uid"] for x in result})==len(result) else []
def mount(d,u):return Board(d,u)
class Board:
    def __init__(self,d,u):
        self.d,self.u=d,u
        self.scope=shared.standards_scope(d)
        self.module_tabs=ttk.Notebook(d.body);self.module_tabs.pack(fill="both",expand=True)
        self.wrap=u.frm(self.module_tabs,z.PANEL);self.module_tabs.add(self.wrap,text="Standards")
        self.penalty_frame=u.frm(self.module_tabs,z.PANEL);self.module_tabs.add(self.penalty_frame,text="Elfmeter")
        self.penalty=None
        def tab_changed(_):
            if self.module_tabs.select()==str(self.penalty_frame) and self.penalty is None:
                from penalty_tab27 import Tab
                from penalty_tab27 import archived_profiles
                profiles=profile_candidates(d,include_substitutes=True)
                date=None
                if not any(x["attributes"].get("penaltytaking") and x["attributes"].get("composure") for x in profiles):
                    profiles,date=archived_profiles(d.root)
                from training_center import scope
                ctx=shared.context(d,allow_unindexed=True)
                penalty_scope=scope(ctx[2],ctx[3]) if ctx and ctx[3] else None
                self.penalty=Tab(self.penalty_frame,d,u,penalty_scope,profiles,date)
        self.module_tabs.bind("<<NotebookTabChanged>>",tab_changed)
        self.wrap.columnconfigure(0,weight=4,minsize=440);self.wrap.columnconfigure(1,weight=2,minsize=280);self.wrap.rowconfigure(2,weight=1)
        title=u.frm(self.wrap,z.DEEP);title.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        u.lbl(title,"STANDARDS  /  FM27",size=10,color=z.ACC,bold=True,padx=12,pady=4).pack(fill="x")
        u.lbl(title,"Standard-Werkstatt",size=23,bold=True,padx=12,pady=4).pack(fill="x")
        bar=u.frm(self.wrap,z.PANEL);bar.grid(row=1,column=0,columnspan=2,sticky="ew",padx=8,pady=5)
        self.t=tk.StringVar(master=bar,value="Ecke");self.m=tk.StringVar(master=bar,value="Angriff")
        self.s=tk.StringVar(master=bar,value="Links");self.p=tk.StringVar(master=bar,value="Kurzer Pfosten")
        self.sc=tk.StringVar(master=bar,value="Eckball")
        for variable,items,width in ((self.t,tuple(k for k in fm.TYPES if k!="Elfmeter"),10),(self.sc,("Eckball",),17),(self.m,model.MODES,9),(self.s,model.SIDES,6)):
            cb=ttk.Combobox(bar,textvariable=variable,values=items,state="readonly",width=width)
            cb.pack(side="left",padx=3);cb.bind("<<ComboboxSelected>>",lambda _:self.selection())
            if variable is self.sc:self.sc_box=cb
        self.variants=ttk.Combobox(bar,textvariable=self.p,state="readonly",width=20);self.variants.pack(side="left",padx=3)
        self.variants.bind("<<ComboboxSelected>>",lambda _:self.build(False))
        u.btn(bar,"Vorschlag bauen",lambda:self.build(True),True).pack(side="left",padx=5)
        u.btn(bar,"Speichern",self.save).pack(side="left")
        u.btn(bar,"JSON-Entwurf",self.export).pack(side="left",padx=4)
        self.pitch=tk.Canvas(self.wrap,bg=z.PITCH,highlightthickness=1,highlightbackground=z.LINE)
        self.pitch.grid(row=2,column=0,sticky="nsew",padx=8,pady=5)
        self.pitch.bind("<Configure>",lambda _:self.draw())
        p=u.frm(self.wrap,z.DEEP);p.grid(row=2,column=1,sticky="nsew",padx=(0,8),pady=5)
        tabs=ttk.Notebook(p);tabs.pack(fill="both",expand=True)
        self.details=u.frm(tabs,z.DEEP);tabs.add(self.details,text="Routine")
        saved=u.frm(tabs,z.DEEP);tabs.add(saved,text="Im Save")
        self._show_save(saved)
        self.hint=tk.StringVar(master=self.wrap)
        u.lbl(self.wrap,textvariable=self.hint,size=9,color=z.MUTED,padx=10,pady=5,wraplength=1050).grid(row=3,column=0,columnspan=2,sticky="ew")
        self.plan=None;self.drag=None
        self.selection()
    def _show_save(self,host):
        from source_plan341 import accepted
        try:
            doc=accepted(self.d.root)
            count,named=fm.save_catalog(doc)
            stamp=doc.get("source",{})
        except (OSError,ValueError,TypeError,KeyError):
            count,named,stamp=0,[],{}
        self.u.lbl(host,f"{len(named)} benannte Routinen / {count} Slots",size=14,bold=True,padx=10,pady=8).pack(fill="x")
        self.u.lbl(host,f"Save: {stamp.get('game_date','offen')} · {stamp.get('build','Build offen')}",size=9,padx=10).pack(fill="x")
        for slot,name in named:
            self.u.lbl(host,f"{slot}: {name}",size=9,padx=10,pady=3,wraplength=390).pack(fill="x")
        self.u.lbl(host,"Namen und Slots sind belegt; Aufgaben, Schützen, Häufigkeit und aktive Varianten nicht. Diese Liste überschreibt keinen Entwurf.",size=9,padx=10,pady=7,wraplength=355).pack(fill="x")
    def selection(self):
        kind=self.t.get()
        scs=fm.SCENARIOS[kind];self.sc_box.configure(values=scs)
        if self.sc.get() not in scs:self.sc.set(scs[0])
        sc,mode,side=self.sc.get(),self.m.get(),self.s.get()
        parts=fm.variants(kind,sc,mode)
        self.variants.configure(values=parts)
        saved=model.load(self.d.db,self.scope,fm.storage_kind(kind,sc),mode,side)
        saved=[p for p in saved if p.get("scenario",sc)==sc and p.get("name") in parts and (
            p.get("scenario") is not None or sc not in ("Tief","Eigenes Drittel","Mitteldrittel"))]
        if saved:
            self.p.set(saved[0]["name"])
            self.plan=fm.merge_saved(fm.draft(kind,sc,mode,side,self.p.get()),saved[0]);self.display()
        else:
            if self.p.get() not in parts:self.p.set(parts[0])
            self.build(False)
    def build(self,use_roster):
        players=profile_candidates(self.d) if use_roster else []
        fresh=fm.draft(self.t.get(),self.sc.get(),self.m.get(),self.s.get(),self.p.get(),players)
        old=self.plan
        if use_roster and old and all(fresh.get(k)==old.get(k) for k in ("kind_ui","scenario","mode","side","name")):
            fresh["settings"].update(old["settings"]);fresh["priority"]=old["priority"][:]
            for a,b in zip(fresh["positions"],old["positions"]):
                for key in ("x","y","instruction"):
                    if key in b:a[key]=b[key]
                if b.get("manual") and b.get("player_uid"):
                    for q in fresh["positions"]:
                        if q is not a and q.get("player_uid")==b["player_uid"]:
                            q.update(player=None,player_uid=None,evidence=[])
                    a.update(player=b["player"],player_uid=b["player_uid"],evidence=[],manual=True)
        self.plan=fresh
        filled=sum(r["player_uid"] is not None for r in self.plan["positions"])
        self.display()
        if use_roster:
            trial="⚑ Test · " if "trial" in self.plan else ""
            self.hint.set(trial+(f"{filled} Aufgaben mit belegten FM27-Attributen besetzt." if filled else
                          "Keine eindeutig zugeordneten Startelfprofile. Aufgaben bleiben ohne erfundene Namen."))
    def display(self):
        u=self.u;p=self.details
        for child in p.winfo_children():child.destroy()
        trial=self.plan.get("trial")
        u.lbl(p,("⚑ Test · " if trial else "")+self.plan["name"],16,bold=True,padx=10,pady=5,wraplength=370).pack(fill="x")
        if trial:
            u.lbl(p,f"{trial['author']} · {trial['build']} · nicht auf Fortuna bestätigt",size=9,color=z.TEAL,padx=10,wraplength=370).pack(fill="x")
        u.lbl(p,self.plan["goal"],size=9,color=z.INK,padx=10,pady=4,wraplength=370).pack(fill="x")
        kind,sc,mode=self.t.get(),self.sc.get(),self.m.get()
        for key,(label,values) in fm.controls(kind,sc,mode).items():
            line=u.frm(p,z.DEEP);line.pack(fill="x",padx=9,pady=1)
            u.lbl(line,label,size=9,color=z.INK).pack(side="left")
            value=tk.StringVar(master=line,value=self.plan["settings"][key])
            c=ttk.Combobox(line,values=values,textvariable=value,state="readonly",width=25);c.pack(side="right")
            def change(_,k=key,v=value):
                self.plan["settings"][k]=v.get()
                if k=="throw":
                    mapping={"Langer Einwurf":"Langer Einwurf","In den Strafraum kombinieren":"Sicher ins Spiel"}
                    new=mapping.get(v.get(),v.get())
                    if new in fm.variants(kind,sc,mode) and new!=self.p.get():
                        self.p.set(new);self.build(False);return
                    self.draw()
            c.bind("<<ComboboxSelected>>",change)
        rev=self.plan["priority"]
        if rev and fm.editable_tasks(kind,sc,mode,self.plan["settings"]):
            line=u.frm(p,z.DEEP);line.pack(fill="x",padx=9,pady=3)
            u.lbl(line,"Aufgabenpriorität",size=9,color=z.INK).pack(side="left")
            order=ttk.Combobox(line,values=rev,state="readonly",width=24);order.current(0);order.pack(side="right")
            def promote():
                v=order.get()
                if v in rev:rev.remove(v);rev.insert(0,v);self.display()
            u.btn(line,"Nach vorn",promote).pack(side="right",padx=3)
        self.task_edit=u.frm(p,z.DEEP);self.task_edit.pack(fill="x",padx=9,pady=4)
        self.note=tk.StringVar(master=p,value="")
        u.lbl(p,textvariable=self.note,size=9,color=z.MUTED,padx=10,pady=4,wraplength=365).pack(fill="x")
        self.hint.set(("⚑ Test · " if trial else "")+"Lokaler Entwurf. Keine native FM-Datei. "+self.plan["criteria"])
        if self.plan["screen_status"]=="leo_sketch_only":
            self.hint.set("LEO-Taktikskizze, keine nachgewiesene editierbare FM27-Abwehrroutine für dieses Szenario.")
        self.draw()
    def field(self):
        w,h=self.pitch.winfo_width(),self.pitch.winfo_height()
        if w<100 or h<120:return None
        return 17,26,w-34,h-51
    def draw(self):
        g=self.field()
        if not self.plan or not g:return
        x,y,w,h=g;c=self.pitch;c.delete("all")
        def xy(xx,yy):return x+xx*w,y+yy*h
        color=z.POSITIVE if self.m.get()=="Angriff" else z.BLUE
        c.create_rectangle(x,y,x+w,y+h,outline=z.MARK,width=2)
        for a,b,d,e in ((.21,0,.79,.42),(.38,0,.62,.15),(.435,-.032,.565,0)):
            c.create_rectangle(*xy(a,max(-.03,b)),*xy(d,e),outline=z.MARK)
        c.create_text(w/2+x,h+y+13,text=f"{self.t.get()}  /  {self.m.get()}  /  {self.s.get()}  •  {'Angriff zum Tor oben' if self.m.get()=='Angriff' else 'Eigenes Tor oben'}",fill=z.INK,font=("Segoe UI",10,"bold"))
        editable=fm.editable_tasks(self.t.get(),self.sc.get(),self.m.get(),self.plan["settings"])
        if self.t.get()=="Einwurf" and self.m.get()=="Angriff" and not editable:
            c.create_text(w/2+x,h/2+y,text="Teamanweisung · keine individuellen Aufgaben",fill=z.INK,font=("Segoe UI",13,"bold"))
            return
        for j,r in enumerate(self.plan["positions"]):
            px,py=xy(r["x"],r["y"]);tag=f"task{j}"
            c.create_oval(px-11,py-11,px+11,py+11,fill=z.SIDE,outline=color,width=2,tags=(tag,))
            c.create_text(px,py,text=str(j+1),fill=color,font=("Segoe UI",8,"bold"),tags=(tag,))
            caption=r["player"] or r["role"]
            off=-7 if r["x"]>.70 else 7
            c.create_text(px+off,py+22,text=caption,anchor="ne" if off<0 else "nw",fill=z.FACE,font=("Segoe UI",9),width=130,tags=(tag,))
            c.tag_bind(tag,"<ButtonPress-1>",lambda e,k=j:self.begin(e,k))
        c.bind("<B1-Motion>",self.move)
        c.bind("<ButtonRelease-1>",lambda _:setattr(self,"drag",None))
    def begin(self,e,index):
        self.drag=(index,e.x,e.y)
        p=self.plan["positions"][index]
        self.note.set(p["role"]+"  •  "+(p["player"] or "Spieler nicht zugeordnet")+"\n"+(" | ".join(p["evidence"]) if p["evidence"] else "Keine FM27-Spielerwerte für diese Aufgabe bestätigt."))
        for child in self.task_edit.winfo_children():child.destroy()
        choices=fm.task_options(self.plan,p)
        if choices:
            drop=ttk.Combobox(self.task_edit,values=("Nicht festgelegt",)+choices,state="readonly",width=34)
            drop.set(p.get("instruction","Nicht festgelegt"));drop.pack(fill="x")
            def change(_):
                if drop.current()==0:p.pop("instruction",None)
                else:p["instruction"]=drop.get()
            drop.bind("<<ComboboxSelected>>",change)
        if p["profile"] in ("delivery","free","throw","score"):
            # A local named choice is not a native FM rank or a verified foot fit.
            players=profile_candidates(self.d); names={f"{x['name']} · {x['uid']}":x for x in players if not x.get("keeper")}
            vv=["Automatisch / offen"]+list(names)
            combo=ttk.Combobox(self.task_edit,values=vv,state="readonly",width=33)
            combo.set(f"{p['player']} · {p['player_uid']}" if p.get("player_uid") else vv[0]);combo.pack(fill="x")
            def taker(_):
                x=names.get(combo.get())
                if x and any(q is not p and q.get("player_uid")==x["uid"] for q in self.plan["positions"]):
                    self.note.set("Spieler ist bereits vergeben. Erst andere Aufgabe umstellen.");return
                p["player"],p["player_uid"]=(x["name"],x["uid"]) if x else (None,None)
                p["evidence"]=[];p["manual"]=bool(x);self.draw()
            combo.bind("<<ComboboxSelected>>",taker)
    def move(self,e):
        if not self.drag:return
        x,y,w,h=self.field()
        j,sx,sy=self.drag
        if abs(e.x-sx)+abs(e.y-sy)<7:return
        p=self.plan["positions"][j]
        p.update(x=round(max(.025,min(.975,(e.x-x)/w)),3),y=round(max(.04,min(.94,(e.y-y)/h)),3))
        self.draw()
    def save(self):
        if self.plan:
            model.save(self.d.db,self.scope,self.plan);self.hint.set(f"Lokaler Entwurf gespeichert: {self.plan['type']} / {self.plan['side']}. Nichts in FM geändert.")
    def export(self):
        file=filedialog.asksaveasfilename(parent=self.d.r,title="LEO-Standard-Entwurf exportieren",
              defaultextension=".json",filetypes=[("LEO JSON","*.json")])
        if file:
            Path(file).write_text(json.dumps(self.plan,ensure_ascii=False,indent=2),encoding="utf8")
            self.hint.set("LEO-JSON, keine native FMF-Datei. Nichts in FM geändert.")


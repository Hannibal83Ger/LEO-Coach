"""Native offline training planner. Calendar editing stays in LEO."""
import tkinter as tk
from tkinter import ttk, simpledialog, filedialog
from datetime import date,timedelta
from collections import Counter
from pathlib import Path
import json,queue,threading
import zipper_theme as z
import training_center as m
import classic_data41 as shared
TRAIN_URL="https://www.footballmanager.com/fm27/features/fm27-training-and-tactical-effectiveness"
CATEGORY_COLOR={"TacticalUnderstanding":z.BLUE,"MatchPreparation":z.ATTACK,"FootballingDevelopment":z.POSITIVE,
                "PhysicalRecovery":z.TEAL,"ExtraCurricular":z.NEUTRAL,"Fixed":z.WARNING}
FLOW={
 "TacticalUnderstanding":("Die Einheit zielt auf taktische Vertrautheit, nicht auf garantierte dauerhafte Attributzuwächse.",
                        "Bei einer Rollen- oder Systemänderung gezielt einsetzen; im FM-Menü Vertrautheit und Spielplan prüfen."),
 "MatchPreparation":("Vorbereitung auf die nächste Partie. Nicht mit dauerhaftem Attributwachstum verwechseln.",
                     "Nach Gegnerprofil und verfügbarem Zeitfenster auswählen; später mit passenden Spielsituationen abgleichen."),
 "FootballingDevelopment":("Arbeit an der auf der Karte sichtbaren technischen oder spielerischen Aufgabe.",
                           "Nach Positionsgruppe und Entwicklungsziel wählen. Betroffene Attribute nur soweit im FM27-Menü nachgewiesen."),
 "PhysicalRecovery":("Belastung und Erholung im Wochenverlauf organisieren.",
                      "Bei engem Spielkalender oder erhöhter Ermüdung die aktuell sichtbaren FM-Belastungswerte priorisieren."),
 "ExtraCurricular":("Arbeit abseits der eigentlichen taktischen oder körperlichen Einheit.",
                     "Nach Teamzustand und Terminlage einplanen; keine Wirkung auf Werte ohne einen passenden Beleg.")
}
def mount(d,u):return Planner(d,u)
class Planner:
    def __init__(self,d,u,parent=None,fixed=None):
        self.d,self.u=d,u
        self.fixed=fixed
        self.root=u.frm(parent if parent is not None else d.body,z.PANEL);self.root.pack(fill="both",expand=True)
        self.root.grid_columnconfigure(1,weight=1);self.root.grid_rowconfigure(2,weight=1)
        self.db=d.db;self.path=getattr(d,"track",None);self.src_tag=getattr(d,"src",None)
        self.scope=shared.training_scope(d,(fixed or {}).get("team_id"))
        self.jobs=queue.Queue();self.pending=None;self.pager=None;self.drag=None;self.selected=set();self.clip=None;self.library_rows=[]
        self.saved=fixed or m.empty();self.menu=m.empty("fm_menu")
        if fixed is None:self.read_cached()
        self.plan=m.Plan(self.saved,self.read_draft())
        self.week=m.monday(self.anchor())
        self.source_note=tk.StringVar(master=self.root);self.weektext=tk.StringVar(master=self.root);self.hint=tk.StringVar(master=self.root)
        def label(parent,text="",**kw):return u.lbl(parent,text,**kw)
        band=u.frm(self.root,z.DEEP);band.grid(row=0,column=0,columnspan=3,sticky="ew",pady=(0,8))
        label(band,"TRAINING CENTER  /  LEO 3.0",size=10,color=z.ACC,bold=True,padx=10,pady=4).pack(fill="x")
        label(band,textvariable=self.source_note,size=10,color=z.FACE,padx=10,pady=5).pack(side="left",fill="x",expand=True)
        if fixed is None:
            u.btn(band,"FM-Daten prüfen",lambda:self.refresh(force=True),True).pack(side="right",padx=4)
            def teams():
                import training_teams_view
                training_teams_view.open_hub(d,u)
            u.btn(band,"Teams & Vorschläge",teams,True).pack(side="right",padx=4)
            from role_synergy41 import popup_for_snapshot
            u.btn(band,"Rollen-Training",lambda:popup_for_snapshot(d,u,"training"),False).pack(side="right",padx=4)
        u.btn(band,"Entwurf speichern",self.save).pack(side="right",padx=4)
        bar=u.frm(self.root,z.PANEL);bar.grid(row=1,column=0,columnspan=3,sticky="ew",padx=8,pady=5)
        for text,fn in (("◀ Woche",lambda:self.step(-1)),("Woche des Spielstands",self.today),("Woche ▶",lambda:self.step(1)),
                        ("↶ Rückgängig",self.undo),("↷ Wiederholen",self.redo),("Woche als Vorlage",self.template),
                        ("Planvergleich",self.compare),("JSON-Entwurf",self.export)):
            u.btn(bar,text,fn).pack(side="left",padx=(0,5))
        label(bar,textvariable=self.weektext,size=11,bold=True,padx=8).pack(side="right")
        left=u.frm(self.root,z.DEEP,width=255);left.grid(row=2,column=0,sticky="nsew",padx=(8,6));left.pack_propagate(False)
        label(left,"TRAININGSBIBLIOTHEK",size=10,color=z.TEAL,bold=True,padx=8,pady=6).pack(fill="x")
        self.search=tk.StringVar(master=self.root);ttk.Entry(left,textvariable=self.search).pack(fill="x",padx=8)
        self.cat=tk.StringVar(master=self.root,value="Alle Kategorien")
        cb=ttk.Combobox(left,textvariable=self.cat,values=("Alle Kategorien",*m.CATEGORIES.values()),state="readonly")
        cb.pack(fill="x",padx=8,pady=5);cb.bind("<<ComboboxSelected>>",lambda _:self.fill_library())
        libarea=u.frm(left,z.DEEP);libarea.pack(fill="both",expand=True,padx=8,pady=3)
        self.library=tk.Listbox(libarea,bg=z.PANEL,fg=z.INK,selectbackground=z.LIGHT,selectforeground=z.INK,bd=0,highlightthickness=0,activestyle="none",font=("Segoe UI",10))
        sc=ttk.Scrollbar(libarea,orient="vertical",command=self.library.yview);sc.pack(side="right",fill="y");self.library.configure(yscrollcommand=sc.set);self.library.pack(fill="both",expand=True)
        self.search.trace_add("write",lambda *_:self.fill_library())
        self.library.bind("<<ListboxSelect>>",self.choose_unit)
        self.library.bind("<ButtonPress-1>",self.libpress,add="+")
        self.library.bind("<B1-Motion>",self.motion);self.library.bind("<ButtonRelease-1>",self.release,add="+")
        label(left,"VORLAGEN  •  ziehen oder doppelklicken",size=8,color=z.TEAL,padx=8,pady=5).pack(fill="x")
        self.templates=tk.Listbox(left,height=4,bg=z.PANEL,fg=z.INK,selectbackground=z.LIGHT,bd=0,highlightthickness=0)
        self.templates.pack(fill="x",padx=8,pady=(0,7))
        self.templates.bind("<ButtonPress-1>",self.tplpress,add="+");self.templates.bind("<B1-Motion>",self.motion);self.templates.bind("<ButtonRelease-1>",self.release,add="+")
        self.templates.bind("<Double-1>",lambda e:self.tplapply(self.templates.nearest(e.y)))
        center=u.frm(self.root,z.PANEL);center.grid(row=2,column=1,sticky="nsew",padx=(0,6))
        self.calendar=tk.Canvas(center,bg=z.BG,highlightthickness=0,takefocus=True);self.calendar.pack(fill="both",expand=True)
        self.calendar.bind("<Configure>",lambda _:self.draw())
        self.calendar.bind("<ButtonPress-1>",self.press);self.calendar.bind("<B1-Motion>",self.motion);self.calendar.bind("<ButtonRelease-1>",self.release)
        self.calendar.bind("<Motion>",self.hover);self.calendar.bind("<Button-3>",self.menu_press)
        self.calendar.bind("<Delete>",lambda _:self.delete());self.calendar.bind("<Control-z>",lambda _:self.undo());self.calendar.bind("<Control-y>",lambda _:self.redo())
        right=u.frm(self.root,z.DEEP,width=285);right.grid(row=2,column=2,sticky="nsew",padx=(0,8));right.pack_propagate(False)
        self.title=tk.StringVar(master=self.root);self.body=tk.StringVar(master=self.root)
        label(right,"EINHEIT  /  ERKLÄRUNG",size=9,color=z.TEAL,bold=True,padx=10,pady=7).pack(fill="x")
        label(right,textvariable=self.title,size=15,color=z.FACE,bold=True,padx=10,wraplength=265).pack(fill="x")
        label(right,textvariable=self.body,size=10,color=z.MUTED,padx=10,pady=8,wraplength=259).pack(fill="x")
        label(self.root,textvariable=self.hint,size=9,color=z.MUTED,padx=8,pady=4,wraplength=1100).grid(row=3,column=0,columnspan=3,sticky="ew")
        self.feed_templates();self.fill_library();self.details(None);self.update_labels()
        self.root.bind("<Destroy>",self.destroy,add="+")
        if fixed is None:
            self.update_after=self.root.after(500,self.watch)
            if self.path:self.refresh()
    def read_cached(self):
        old=m.recent(self.db,self.scope,"fm_save")
        if old:self.saved=old[0]
    def read_draft(self):
        vals=m.recent(self.db,self.scope,"draft")
        return vals[0]["slots"] if vals else ()
    def anchor(self):
        for v in (self.saved.get("date"),(getattr(self.d,"cover",None) or {}).get("date")):
            try:return m.strict_date(v)
            except (TypeError,ValueError):pass
        return date.today()
    def today(self):self.week=m.monday(self.anchor());self.selected.clear();self.draw()
    def update_labels(self):
        s=self.saved
        self.source_note.set(f"{s.get('club') or 'LEO-Entwurf'}  •  Save {s.get('date') or 'nicht verifiziert'}  •  {s['note']}")
        self.hint.set("Ziehen zum Verschieben oder Tauschen · Strg+Ziehen kopiert · Umschalt+Klick wählt mehrere Slots · Rechtsklick für Kopien.")
    def refresh(self,force=False):
        if self.pending is not None:return
        ctx=shared.context(self.d)
        if ctx is None:self.source_note.set("Kein bestätigter FM27-Save-Puffer. Lokale Entwürfe bleiben verfügbar.");return
        path=self.path
        club=ctx[0]["team"]["club_uid"]
        from save_source import sig
        try: stamp=tuple(sig(path))
        except OSError:self.source_note.set("Spielstand momentan nicht erreichbar.");return
        if not force and tuple(self.saved.get("source_stamp") or ())==stamp:return
        self.pending=object();token=self.pending;self.source_note.set("Lese gespeicherten FM27-Kalender und Spieltermine …")
        def job():
            try:
                data=m.read_saved(path,expected_club=club)
                if stamp!=sig(path):raise ValueError("FM-Save wurde während des Lesens geändert")
                data["source_stamp"]=list(stamp)
                self.jobs.put((token,path,data,None))
            except Exception as e:self.jobs.put((token,path,None,str(e)[:150]))
        threading.Thread(target=job,daemon=True,name="LEO FM27 training calendar").start()
    def watch(self):
        changed=getattr(self.d,"track",None)!=self.path or getattr(self.d,"src",None)!=self.src_tag
        if changed:
            if self.plan.draft:m.store(self.db,self.scope,"draft",{"slots":self.plan.dump(),"base":self.saved.get("date")})
            self.path=getattr(self.d,"track",None);self.src_tag=getattr(self.d,"src",None)
            self.scope=shared.training_scope(self.d);self.pending=None;self.saved=m.empty();self.read_cached()
            self.plan=m.Plan(self.saved,self.read_draft());self.feed_templates();self.today();self.refresh()
        while True:
            try:t,path,data,error=self.jobs.get_nowait()
            except queue.Empty:break
            if t!=self.pending or path!=self.path:continue
            self.pending=None
            if error:self.source_note.set("Kalender nicht übernommen: "+error);continue
            draft=self.plan.dump()
            self.saved=data;m.store(self.db,self.scope,"fm_save",data)
            self.plan=m.Plan(data,draft);self.update_labels();self.today()
        self.update_after=self.root.after(650,self.watch)
    def destroy(self,event):
        if event.widget!=self.root:return
        for t in (getattr(self,"update_after",None),self.pager):
            if t:
                try:self.root.after_cancel(t)
                except tk.TclError:pass
    def fill_library(self):
        q=self.search.get().strip().casefold();group=self.cat.get()
        self.library_rows=[c for c,r in m.LIB.items() if c not in m.LOCKS and
            (group=="Alle Kategorien" or m.CATEGORIES.get(r["category"])==group)
            and q in (m.label(c)+" "+r["name"]+" "+str(c)).casefold()]
        self.library.delete(0,"end")
        for code in self.library_rows:self.library.insert("end",m.label(code))
    def details(self,c,slot=None):
        self.title.set(m.label(c))
        if c is None:
            self.body.set("Keine Einheit bestätigt. Zieh aus der Bibliothek in einen freien Entwurfsslot." if slot is None else
                          "Dieser Kalenderslot ist nicht aus FM belegt. Ein lokaler Entwurf ändert das Original nicht.")
            return
        r=m.LIB.get(c)
        if not r:self.body.set("Rohcode beibehalten, nicht übersetzt oder als auswählbare Einheit behandelt.");return
        general,guidance=FLOW.get(r["category"],("Originärer Kalendereintrag.", "Dieser Slot ist schreibgeschützt."))
        self.body.set(f"{m.CATEGORIES.get(r['category'],'FM27')}  •  Code {c}\n\nOriginalbezeichnung: {r['name']}\n\n{r.get('leo_use') or general}\n\n{guidance}\n\nHerkunft: FM27-Katalog. Deutscher Titel ist eine LEO-Arbeitsübersetzung. Konkrete Gewichtungen und Belastung sind hier nicht nachgewiesen.")
    def choose_unit(self,_=None):
        sel=self.library.curselection()
        if sel:self.details(self.library_rows[sel[0]])
    def fill_grid(self):
        c=self.calendar;w,h=c.winfo_width(),c.winfo_height()
        if w<140 or h<145:return None
        return (w-22)/7,max(38,min(119,(h-148)/4))
    def draw(self):
        c=self.calendar;g=self.fill_grid()
        self.weektext.set(self.week.strftime("%d.%m.%Y")+" – "+(self.week+timedelta(days=6)).strftime("%d.%m.%Y"))
        if not g:return
        c.delete("all");cw,ch=g
        for col in range(7):
            day=self.week+timedelta(days=col);x=11+col*cw;cl=day.isoformat()
            c.create_text(x+cw/2,18,text=("Mo","Di","Mi","Do","Fr","Sa","So")[col]+" "+day.strftime("%d.%m."),fill=z.FACE,font=("Segoe UI",10,"bold"))
            c.create_text(x+cw/2,39,text="Spieltag (Save)" if cl in self.plan.locks else "",fill=z.WARNING,font=("Segoe UI",8))
            for i in range(3):
                k=m.slot(day,i);v=self.plan.get(k);y=54+i*ch;r=m.LIB.get(v,{})
                color=CATEGORY_COLOR.get(r.get("category"),z.EDGE)
                valid=self.plan.available(k);given=k in self.plan.draft
                c.create_rectangle(x+2,y+2,x+cw-3,y+ch-3,fill=z.DEEP if valid else z.EDGE,
                                   outline=z.ACC if k in self.selected else z.LINE,width=2 if k in self.selected else 1)
                c.create_rectangle(x+2,y+2,x+6,y+ch-3,fill=color,outline="")
                tag="ENTWURF" if given else "SAVE" if v is not None else "OFFEN"
                c.create_text(x+9,y+13,anchor="w",text=f"{i+1:02}  {tag}",fill=z.ACC if given else z.MUTED,font=("Segoe UI",8,"bold"))
                c.create_text(x+9,y+24,anchor="nw",text="Entwurf leer" if given and v is None else m.label(v),
                              fill=z.INK, width=max(25,cw-16),font=("Segoe UI",9))
        y=63+3*ch
        week=Counter(m.LIB.get(self.plan.get(m.slot(self.week+timedelta(days=d),i)),{}).get("category")
                     for d in range(7) for i in range(3))
        c.create_text(13,y,text="WOCHENMIX · gezählte verfügbare Einheiten, keine Belastungsschätzung",anchor="w",fill=z.TEAL,font=("Segoe UI",9,"bold"))
        start=14
        for k,n in week.items():
            color=CATEGORY_COLOR.get(k,z.EDGE);width=(c.winfo_width()-28)*n/21
            c.create_rectangle(start,y+15,start+width,y+28,fill=color,outline="")
            if width>32:c.create_text(start+width/2,y+21,text=str(n),fill=z.DARK,font=("Segoe UI",8,"bold"))
            start+=width
        c.create_text(13,y+45,text="Belastungsverlauf: aus dem aktuellen FM-Menü noch nicht belegt.",anchor="w",fill=z.MUTED,font=("Segoe UI",8))
    def point(self,e):
        size=self.fill_grid()
        if not size:return None
        x=e.x_root-self.calendar.winfo_rootx();y=e.y_root-self.calendar.winfo_rooty()
        cw,ch=size;col=int((x-11)//cw);row=int((y-54)//ch)
        if 0<=col<7 and 0<=row<3:return m.slot(self.week+timedelta(days=col),row)
        return None
    def press(self,e):
        self.calendar.focus_set();k=self.point(e)
        if not k:return
        if e.state&0x0001:
            if k in self.selected:self.selected.remove(k)
            else:self.selected.add(k)
            self.drag=None;self.draw();return
        if k not in self.selected:self.selected={k}
        self.details(self.plan.get(k),k);self.draw()
        self.drag=("sessions",tuple(self.selected),e.x_root,e.y_root,bool(e.state&4))
    def libpress(self,e):
        n=self.library.nearest(e.y)
        if self.library_rows and 0<=n<len(self.library_rows):self.drag=("library",self.library_rows[n],e.x_root,e.y_root,False)
    def tplpress(self,e):
        n=self.templates.nearest(e.y)
        if self.list_templates and 0<=n<len(self.list_templates):self.drag=("template",self.list_templates[n]["values"],e.x_root,e.y_root,False)
    def motion(self,e):
        if not self.drag or abs(e.x_root-self.drag[2])+abs(e.y_root-self.drag[3])<6:return
        c=self.calendar;k=self.point(e)
        self.pointer=(e.x_root,e.y_root)
        c.delete("drag")
        w=c.winfo_width();rx=e.x_root-c.winfo_rootx();ry=e.y_root-c.winfo_rooty()
        if 0<=rx<=w and 35<ry<c.winfo_height() and (rx<27 or rx>w-27):
            if not self.pager:self.pager=self.root.after(620,lambda:self.drag_page(-1 if rx<27 else 1))
        elif self.pager:self.root.after_cancel(self.pager);self.pager=None
        if k:
            cw,ch=self.fill_grid();ix=(m.strict_date(k[0])-self.week).days;x=11+ix*cw;y=54+k[1]*ch
            ok=self.plan.available(k)
            c.create_rectangle(x+2,y+2,x+cw-3,y+ch-3,outline=z.TEAL if ok else z.WARNING,width=3,tags="drag")
            self.hint.set(f"Ziel: {k[0]} · Slot {k[1]+1}" + (" – gesperrt" if not ok else ""))
    def drag_page(self,side):
        self.pager=None
        if not self.drag:return
        self.step(side,retain=True)
        self.pager=self.root.after(720,lambda:self.drag_page(side))
    def release(self,e):
        if not self.drag:return
        a=self.drag;self.drag=None
        if self.pager:self.root.after_cancel(self.pager);self.pager=None
        self.calendar.delete("drag")
        if abs(e.x_root-a[2])+abs(e.y_root-a[3])<6:return
        k=self.point(e)
        if k is None:return
        if a[0]=="sessions":self.act(lambda:self.plan.move(a[1],k,copy=bool(e.state&4) or a[4]))
        elif a[0]=="library":self.act(lambda:self.plan.commit({k:a[1]}))
        elif a[0]=="template":
            day=m.monday(m.strict_date(k[0]));self.act(lambda:self.plan.apply_block(m.slot(day,0),a[1]))
    def hover(self,e):
        if self.drag:return
        k=self.point(e)
        if k:self.hint.set(f"{k[0]} · Slot {k[1]+1} · {m.label(self.plan.get(k))}"+(" · gesperrt" if not self.plan.available(k) else ""))
    def step(self,delta,retain=False):
        self.week+=timedelta(days=7*delta)
        if not retain:self.selected.clear()
        self.draw()
    def act(self,fn):
        try:fn();self.draw();self.hint.set("Lokaler Entwurf geändert. FM bleibt unverändert.")
        except (ValueError,TypeError) as e:self.hint.set(str(e));self.draw()
    def undo(self):self.act(self.plan.undo)
    def redo(self):self.act(self.plan.redo)
    def delete(self):self.act(lambda:self.plan.subtract(self.selected))
    def menu_press(self,e):
        k=self.point(e)
        if not k:return
        if k not in self.selected:self.selected={k}
        p=tk.Menu(self.root,tearoff=0)
        p.add_command(label="Auswahl leeren",command=self.delete)
        p.add_command(label="Tag kopieren",command=lambda:self.setclip(m.slot(k[0],0),1))
        p.add_command(label="Woche kopieren",command=lambda:self.setclip(m.slot(self.week,0),7))
        if self.clip:p.add_command(label="Kopie hier einfügen",command=lambda:self.act(lambda:self.plan.apply_block(m.slot(k[0],0),self.clip)))
        p.add_command(label="Rückgängig",command=self.undo);p.add_command(label="Wiederholen",command=self.redo)
        try:p.tk_popup(e.x_root,e.y_root)
        finally:p.grab_release()
    def setclip(self,key,days):
        self.clip=self.plan.block(key,days)
        self.hint.set(f"{len(self.clip)} belegte, frei planbare Slots kopiert.")
    def feed_templates(self):
        self.list_templates=m.recent(self.db,self.scope,"template",30)
        self.templates.delete(0,"end")
        for t in self.list_templates:self.templates.insert("end",t["name"])
    def template(self):
        v=self.plan.block(m.slot(self.week,0),7)
        if not v:self.hint.set("Keine frei planbaren Einheiten als Vorlage vorhanden.");return
        name=simpledialog.askstring("LEO-Wochenvorlage","Name der lokalen Woche",parent=self.d.r)
        if name and name.strip():
            m.store(self.db,self.scope,"template",{"name":name.strip()[:90],"values":v});self.feed_templates()
    def tplapply(self,i):
        if self.list_templates and 0<=i<len(self.list_templates):
            self.act(lambda:self.plan.apply_block(m.slot(self.week,0),self.list_templates[i]["values"]))
    def save(self):
        if self.fixed is not None and (getattr(self.d,"src",None)!=self.src_tag or getattr(self.d,"track",None)!=self.path):
            self.hint.set("Save gewechselt. Mannschaftsfenster zuerst neu öffnen.");return
        digest=m.store(self.db,self.scope,"draft",{"slots":self.plan.dump(),"base":self.saved.get("date")})
        self.hint.set("Entwurf lokal gespeichert · "+digest[:10]+" · kein FM-Import")
    def export(self):
        name=filedialog.asksaveasfilename(parent=self.d.r,title="LEO-Entwurf exportieren (kein natives FM-Format)",
                                        defaultextension=".json",filetypes=[("LEO-Entwurf","*.json")])
        if name:
            Path(name).write_text(json.dumps({"schema":"leo.fm27.training-draft.v1","source":"leo_local","slots":self.plan.dump()},ensure_ascii=False,indent=2),encoding="utf8")
            self.hint.set("Nur LEO-JSON gespeichert. Kein Import in FM ausgeführt.")
    def compare(self):
        a,b=self.saved,self.menu
        if a["state"]!="available" or b["state"]!="observed":
            self.hint.set("Vergleich offen: Gespeicherter Kalender und bestätigter Menü-Kalender müssen separat verfügbar sein.");return
        if a["club"]!=b["club"] or not b.get("date") or b["date"]!=a["date"]:
            self.hint.set("Kalender unterscheiden sich in Team oder Datum. Keine automatische Vermischung.");return
        x={(d,i):n for d,i,n in a["slots"]};y={(d,i):n for d,i,n in b["slots"]};diff=[k for k in sorted(x.keys()&y.keys()) if x[k]!=y[k]]
        self.hint.set(f"{len(diff)} geänderte Slots im bestätigten Überlapp, {len(y.keys()-x.keys())} nur im Menü belegt. Nichts überschrieben.")



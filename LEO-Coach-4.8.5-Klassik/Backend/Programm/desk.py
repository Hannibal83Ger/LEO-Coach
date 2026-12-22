import os, sys, json, sqlite3, tkinter as tk, threading, queue
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
import scouting as s
import save_source as live
import role_panel as roles
import profil_de as pr
import gem_model as gm
import gem_stats as gs
import gem_intelligence as gi
import leo_roles as lr
import transfer_fees as fees
import team_view as teams_ui
import team_source as teams_db
import local_tactics as local_tac
import tactic_workbench
from contextlib import closing
import time, re
import module_sync
from loading31 import Meter

import zipper_theme as z
import source_status
from studio_edition import WITH_AI, WITH_LIVE_READER
from zipper_theme import BG, SIDE, PANEL, EDGE, INK, MUTED, ACC, TEAL, DARK, WARNING, LIGHT, DEEP, FACE
FONT="Segoe UI" if sys.platform=="win32" else "DejaVu Sans"
PAGES={
"Übersicht":("00 / TRAINERZENTRALE", "Leo · Dein Co-Trainer", "Spielstand, Kader und Analyse zentral im Blick. Du entscheidest, was in FM umgesetzt wird.", []),
"Aufstellung":("MANNSCHAFT   /   MODUL 02","Aufstellung","Wer spielt wo? Kader, gespeicherte Auswahl und beide Formationen.",[]),
"Taktik":("SPIELPLAN   /   WERKBANK","Taktik","Vom FM-Stand zum eigenen Entwurf. Was du hier änderst, bleibt in LEO.",[]),
"Spielanalyse":("03 / MATCH-INTELLIGENZ","Data Center","Analyse nach Abpfiff aus dem Save. Live-Spieltag separat. Jede Grafik lässt sich groß öffnen.",["Matchübersicht","Heatmaps & Passkarten","Spielerbeiträge","Quellen & Zeitraum"]),
"Standards":("SPIELPLAN / STANDARDS","Standard-Werkstatt","Ecken, Freistöße, Einwürfe und Elfmeter als lokale Entwürfe.",[]),
"Training":("03 / ENTWICKLUNG","Trainingswoche","Belastung, Spieltage und taktische Schwachstellen zusammen planen.",["Wochenkalender","Tactical Effectiveness","Einheiten & Aufwand","FM-Übergabe"]),
"Scouting":("04 / KADERPLANUNG","Scouting","Im lokalen FM27-Spielstand suchen, filtern und Kandidaten merken.",[]),
"Mystic Stats":("05 / VEREINSINTELLIGENZ","Mystic Stats","Form, Stärken und Warnsignale aus belegten Vereinsdaten.",[]),
"Verlauf":("05 / VEREINSARCHIV","Karriere-Verlauf","Entscheidungen, Spielsitzungen und beobachtete Folgen pro Verein.",["Sitzungen","Taktikänderungen","Entwicklung","CSV pro Verein"]),
"Leo & Daten":("06 / QUELLEN UND ABDECKUNG","Leo & Daten","Was vorhanden ist, was fehlt und woher die Werte kommen.",[]),
}
def frm(w,b=BG,**kw): return tk.Frame(w,bg=b,**kw)
def lbl(w,text="",size=11,color=INK,bg=None,bold=False,**kw):
    return tk.Label(w,text=text,fg=color,bg=bg or w.cget("bg"),font=(FONT,size,"bold" if bold else "normal"),anchor="w",justify="left",**kw)
def btn(w,text,cmd,primary=False,**kw):
    return tk.Button(w,text=text,command=cmd,disabledforeground=MUTED if not primary else "#344952",font=(FONT,10,"bold"),padx=11,pady=6,bd=0,highlightthickness=0,relief="flat",cursor="hand2",
                     bg=ACC if primary else EDGE,fg=DARK if primary else INK,activebackground="#82fff1" if primary else LIGHT,activeforeground=DARK if primary else INK,**kw)
def display(x):
    return "—" if x is None or x=="" else str(x)
def eur(v):
    if v is None:return "—"
    if v>=1_000_000:return f"{v/1_000_000:.2f}".rstrip("0").rstrip(".").replace(".",",")+" Mio. €"
    return f"{v:,}".replace(",",".")+" €"
def valuation(r,base=False):
    lo,hi=r["value_low"],r["value_high"]
    def money(v):
        return eur(v).replace(" €","") if base else eur(v)
    return money(hi) if lo==hi else money(lo)+" – "+money(hi)
class Desk:
    def __init__(self,r,root):
        self.r=r;self.root=root;self.db=s.open_db(root);self.src=s.current(self.db);self.n=None
        from scout_result47 import read_weights
        self.scout_weights47=read_weights(root)
        from scout_critical471 import DEFAULT_LEVEL
        self.scout_level471=DEFAULT_LEVEL
        self.scout_ref471="AUTO";self.squad_goal471="Startelfverstärkung";self.squad_gap471=3;self.squad_only471=False
        self.jobq=queue.Queue();self.scout_filters=None;self.p=0;self.pname="";self.status=tk.StringVar(value="Lokal · keine Verbindung zu FM")
        self.importing=False;self.nav={};self.gem_only=False;self.events=queue.Queue();self.attempt=None
        saved=module_sync.committed(root,self.db)
        self.committed_src=saved[0] if saved else None
        self.track=saved[1] if saved else None
        self.career_anchor=saved[2] if saved else None
        if saved:self.src=self.committed_src
        self.stable=None;self.fail_note=""
        self.role_draft=("", "", "");self.role_filter=("", "", "");self.head_sort=("pa",True)
        self.gem_cache=None;self.gem_pending=None;self.gem_q=queue.Queue();self.gem_explain={};self.gem_view="Rolle & Preis";self.take_conversion=False;self.gem_options=gi.Options();self.gem_target_src=None;self.gem_cancel=None
        self.fee_queue=queue.Queue();self.fee_loading=None;self.fee_attempted=set();self.fee_views=[]
        self.team_queue=queue.Queue();self.team_loading=set();self.team_errors={}
        self.tm_live_queue=queue.Queue();self.tm_live_busy=None;self.tm_live=None;self.tm_live_error=None;self.tm_live_on=False;self.tm_live_enabled=WITH_LIVE_READER;self.tm_next=0;self.api_signature=None;self.api=None
        self.compute_mode="Automatisch";self.amd_autostart=False
        if WITH_AI:
            import compute_monitor
            self.compute_mode,self.amd_autostart=compute_monitor.policy(self.db)
        if sys.platform=="win32":
            if WITH_AI:
                import leo_ai,leo_setup,leo_sidecar
                leo_ai.MANAGED=self.ai_runtime=leo_setup.Runtime(root.parent/"KI")
                self.leo_amd=leo_sidecar.AMDHelper(root.parent/"KI",self.ai_runtime)
                r.after(700,lambda:compute_monitor.maybe_start(self))
        self.team_origin=None;self.team_selected=None;self.team_tactic=0;self.team_phase="combined";self.team_tab="squad";self.team_overlay=False;self.team_pick_mode=None
        r.title("LEO Coach 4.1  /  Klassik ohne KI");r.configure(bg=BG);r.minsize(970,655)
        sw,sh=r.winfo_screenwidth(),r.winfo_screenheight()
        w,h=min(2460 if sw>=2300 else 1580,max(970,sw-80)),min(1180,max(655,sh-70))
        r.geometry(f"{w}x{h}+{max(0,(sw-w)//2)}+{max(0,(sh-h)//2)}")
        style=ttk.Style(r);style.theme_use("clam")
        style.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=INK,rowheight=37,borderwidth=0,lightcolor=PANEL,darkcolor=PANEL,bordercolor=PANEL,font=(FONT,10))
        style.configure("Treeview.Heading",background=EDGE,foreground=INK,borderwidth=0,relief="flat",font=(FONT,9,"bold"),padding=5)
        style.map("Treeview",background=[("selected",LIGHT)],foreground=[("selected",INK)])
        for orient in ("Vertical","Horizontal"):
            style.configure(orient+".TScrollbar",background=EDGE,troughcolor=PANEL,bordercolor=PANEL,
                            lightcolor=EDGE,darkcolor=EDGE,arrowcolor=MUTED,arrowsize=12)
        style.configure("TCombobox",fieldbackground=PANEL,foreground=INK,background=EDGE,arrowcolor=ACC,bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE)
        style.map("TCombobox",bordercolor=[("focus",TEAL)],arrowcolor=[("disabled",MUTED)])
        style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",INK)],selectbackground=[("readonly",PANEL)])
        style.configure("TEntry",fieldbackground=PANEL,foreground=INK,insertcolor=INK,bordercolor=EDGE)
        style.configure("TNotebook",background=BG,borderwidth=0)
        style.configure("TNotebook.Tab",background=EDGE,foreground=INK,padding=(11,6))
        style.map("TNotebook.Tab",background=[("selected",ACC)],foreground=[("selected",DARK)])
        r.option_add("*TCombobox*Listbox.background",PANEL);r.option_add("*TCombobox*Listbox.foreground",INK)
        self.shell=frm(r);self.shell.pack(fill="both",expand=True)
        nav=frm(self.shell,SIDE,width=216);nav.pack(side="left",fill="y");nav.pack_propagate(False)
        brand=frm(nav,SIDE);brand.pack(fill="x",padx=16,pady=(22,26))
        mark=tk.Canvas(brand,width=44,height=44,bg=SIDE,highlightthickness=0)
        mark.pack(side="left",padx=(0,8))
        mark.create_oval(1,1,43,43,outline="",fill=ACC)
        mark.create_line(16,12,16,30,30,30,fill=DARK,width=3)
        mak=frm(brand,SIDE);mak.pack(side="left",fill="x",expand=True)
        lbl(mak,"LEO",19,FACE,bold=True).pack(fill="x")
        lbl(mak,"FM  /  STUDIO",8,TEAL,bold=True).pack(fill="x")
        captions={};groups=[]
        self.nav_compact=False
        def collapse():
            self.nav_compact=not self.nav_compact
            nav.configure(width=66 if self.nav_compact else 216)
            folding.configure(text="›" if self.nav_compact else "‹  Navigation")
            if self.nav_compact:
                mak.pack_forget();foot.pack_forget()
                for g,_ in groups:g.pack_forget()
            else:
                mak.pack(side="left",fill="x",expand=True)
                foot.pack(side="bottom",fill="x",padx=11,pady=12)
                for label,before in groups:
                    label.pack(fill="x",padx=17,pady=(11,6),before=before)
            for page,b in self.nav.items():
                b.configure(text=captions[page][0 if self.nav_compact else 1],
                            anchor="center" if self.nav_compact else "w")
            if launch is not None:launch.configure(text="KI" if self.nav_compact else "Leo-Coach öffnen")
        folding=btn(nav,"‹  Navigation",collapse,anchor="w")
        folding.pack(fill="x",padx=9,pady=(0,8))
        for p,(group,items) in enumerate((("SPIELTAG",("Übersicht","Aufstellung","Taktik","Spielanalyse","Standards","Training")),
                                          ("KARRIERE",("Scouting","Mystic Stats","Verlauf","Leo & Daten")))):
            section=lbl(nav,group,8,MUTED,bold=True)
            section.pack(fill="x",padx=17,pady=(11 if p else 0,6))
            for ix,page in enumerate(items):
                n=ix+1+(6 if p else 0)
                caption="Data Center" if page=="Spielanalyse" else page
                if page=="Leo & Daten":caption="Leo & Daten"
                captions[page]=(f"{n:02d}",f"{n:02d}   "+caption)
                b=btn(nav,captions[page][1],lambda p=page:self.show(p),anchor="w")
                b.pack(fill="x",padx=9,pady=2,ipady=3);self.nav[page]=b
                if ix==0:groups.append((section,b))
        launch=None
        if WITH_AI:
            launch=btn(nav,"Leo-Coach öffnen",self.launch_coach,True)
            launch.configure(bg=z.AI)
            launch.pack(fill="x",padx=9,pady=(12,3))
        if os.environ.get("LEO_WOLKE_EMBED")=="1":nav.pack_forget()
        foot=frm(nav,DEEP);foot.pack(side="bottom",fill="x",padx=11,pady=12)
        lbl(foot,"●   NUR AUF DIESEM PC",8,ACC,bold=True,padx=9,pady=7).pack(fill="x")
        lbl(foot,("FM27 STUDIO   " if WITH_AI else "OHNE KI   ")+s.VERSION,8,MUTED,padx=9).pack(fill="x",pady=(0,8))
        holder=frm(self.shell);holder.pack(side="left",fill="both",expand=True,padx=24,pady=(16,8))
        lbl(holder,textvariable=self.status,size=9,color=MUTED).pack(side="bottom",fill="x",pady=(7,1))

        globalbar=frm(holder,DEEP)
        if os.environ.get("LEO_WOLKE_EMBED")!="1":globalbar.pack(fill="x",pady=(0,8))
        lbl(globalbar,"LEO COACH 4.1   /   LOKALE DATEN",9,MUTED,padx=10,pady=8).pack(side="left")
        btn(globalbar,"Re-Sync",lambda:module_sync.resync(self)).pack(side="right",padx=6,pady=4)
        btn(globalbar,"Sync",lambda:module_sync.click(self),True).pack(side="right",padx=6,pady=4)
        self.load_meter=Meter(holder,fill="x",pady=(0,8))
        self.body=frm(holder);self.body.pack(fill="both",expand=True)
        self.load_meter.pack["before"]=self.body
        self.show("Übersicht" if sys.platform=="win32" else "Scouting")
        r.after(120,self.tick)
        r.after(350,self.auto_start)
        r.protocol("WM_DELETE_WINDOW",self.close)
        r.bind("<Destroy>",self.on_destroy,add="+")
    def launch_coach(self):
        if not WITH_AI:return
        import coach_studio
        coach_studio.open_coach(self,sys.modules[__name__],self.pname)
    def close(self):
        if self.importing:
            self.status.set("Der lokale Import läuft noch. Danach lässt sich Studio schließen.")
            return
        self.shutdown()
        self.r.destroy()
    def on_destroy(self,event):
        if event.widget is self.r:self.shutdown()
    def shutdown(self):
        if getattr(self,"_resources_released",False):return
        self._resources_released=True
        if self.gem_cancel:self.gem_cancel.set()
        # Tear down UI immediately; only non-Tk services wait on their own sockets/processes.
        services=tuple(x for x in (self.api,getattr(self,"leo_amd",None),getattr(self,"ai_runtime",None)) if x)
        runtime=getattr(self,"ai_runtime",None)
        if runtime:runtime.stopping=True
        amd=getattr(self,"leo_amd",None)
        if amd:
            amd.shut.set()
            amd.rt.stopping=True
        if services:
            def finish():
                for service in services:
                    try:service.close()
                    except (OSError,ValueError):pass
            threading.Thread(target=finish,name="LEO Dienstende",daemon=False).start()
        # This interpreter belongs to Studio. Cancel idle/poll/hover Tcl jobs
        # while their registered callbacks still exist, then tear down widgets.
        for job in self.r.tk.splitlist(self.r.tk.call("after","info")):
            try:self.r.tk.call("after","cancel",job)
            except tk.TclError:pass
        self.db.close()
    def show(self,page):
        if page!="Scouting":
            self.src=self.committed_src
        self.clear_tip()
        self.training_panel=None
        self.pname=page
        for p,b in self.nav.items():b.configure(bg=ACC if p==page else SIDE,fg=DARK if p==page else FACE)
        for w in self.body.winfo_children():w.destroy()
        tag,title,sub,panels=PAGES[page]
        top=frm(self.body);top.pack(fill="x",pady=(0,12))
        left=frm(top);left.pack(side="left",fill="x",expand=True)
        lbl(left,tag,9,TEAL,bold=True).pack(fill="x")
        lbl(left,title,26,bold=True).pack(fill="x",pady=(2,2))
        lbl(left,sub,10,MUTED,wraplength=730).pack(fill="x")
        if page in ("Taktik","Training","Standards"):
            import reference_library_view
            btn(top,"Vorlagen & Lehrmaterial",lambda:reference_library_view.open_library(self,sys.modules[__name__],page)).pack(side="right",anchor="e")
        if page=="Scouting":
            for w in left.winfo_children():w.destroy()
            lbl(left,"KADERPLANUNG   /   MODUL 01",9,TEAL,bold=True).pack(fill="x",pady=(6,0))
            actions=frm(top);actions.pack(side="right",anchor="e")
            btn(actions,"Spielstand wechseln",self.choose).pack(side="right",padx=(7,0))
            btn(actions,"Aktualisieren",self.refresh,True).pack(side="right")
            self.scout()
        elif page=="Aufstellung":
            actions=frm(top);actions.pack(side="right",anchor="e")
            btn(actions,"Save aktualisieren",self.refresh).pack(side="right")
            self.team_page()
        elif page=="Übersicht":
            import coach_studio
            coach_studio.mount(self,sys.modules[__name__])
        elif page=="Spielanalyse":
            import analysis_view
            import long_term_archive_view
            archive_bar=frm(self.body,DEEP);archive_bar.pack(fill="x",pady=(0,5))
            btn(archive_bar,"Langzeitarchiv",lambda:long_term_archive_view.open_archive(self,sys.modules[__name__])).pack(side="right",padx=8,pady=4)
            analysis_view.mount(self,sys.modules[__name__])
        elif page=="Training":
            import training_center_view
            self.training_panel=training_center_view.mount(self,sys.modules[__name__])
        elif page=="Standards":
            import standard_lab_view
            standard_lab_view.mount(self,sys.modules[__name__])
        elif page=="Taktik":
            import normal_fm_view
            normal_fm_view.mount(self,sys.modules[__name__],"Taktik")
        elif page=="Leo & Daten":
            import data_health
            data_health.mount(self,sys.modules[__name__])
        elif page=="Mystic Stats":
            import mystic_stats
            mystic_stats.mount(self,sys.modules[__name__])
        elif page=="Verlauf":
            import career_view
            career_view.mount(self,sys.modules[__name__])
        else:
            lbl(top,"DESIGNVORSCHAU",9,WARNING,bg=PANEL,bold=True,padx=12,pady=7).pack(side="right",anchor="n",pady=12)
            self.preview(page,panels)
        feedback=module_sync.request(self,page)
        if feedback and not self.importing:self.status.set(feedback)
    def team_page(self):
        import normal_fm_view
        return normal_fm_view.mount(self,sys.modules[__name__],"Aufstellung")

    def legacy_team_page(self):
        row=self.db.execute("select stats from sources where id=?",(self.src,)).fetchone()
        self.cover=json.loads(row["stats"]) if row else {}
        self.base=self.cover.get("kind")=="fm27"
        origin=self.cover.get("loc")
        if origin!=self.team_origin:
            self.team_origin=origin;self.team_selected=None;self.team_tactic=0;self.team_overlay=False;self.team_pick_mode=None
        data=teams_db.cached(self.db,self.src) if self.base else None
        if data is not None:
            owned=teams_ui.pick_team(data)
            # If a refreshed save has a new managed team, follow it, rather than sticky old career context.
            if getattr(self,"team_last_own",None)!=owned:
                self.team_selected=owned;self.team_tactic=0;self.team_overlay=False;self.team_pick_mode=None
            self.team_last_own=owned
            teams_ui.mount(self,sys.modules[__name__],data)
            return
        box=frm(self.body,PANEL);box.pack(fill="x")
        def banner(title,detail):
            lbl(box,title,17,bold=True).pack(fill="x",padx=16,pady=(15,5))
            lbl(box,detail,10,MUTED,wraplength=595).pack(fill="x",padx=16,pady=(0,12))
        if not self.base or not self.track:
            banner("Lokalen Save verbinden","Dieselbe .fm-Datei wie im Scouting. Keine CSV, kein zweiter Import von Hand.")
            btn(box,"Spielstand auswählen",self.choose,True).pack(anchor="w",padx=16,pady=(0,12))
            return
        if self.src in self.team_errors:
            banner("Keine Mannschaftsdaten gelesen",self.team_errors[self.src])
            btn(box,"Erneut versuchen",lambda:(self.team_errors.pop(self.src,None),self.show("Aufstellung"))).pack(anchor="w",padx=16,pady=(0,12))
            return
        banner("Mannschaft und Taktik werden gelesen","LEO lädt die Daten des aktuellen Saves im Hintergrund. Scouting bleibt nutzbar.")
        self.request_team(self.src,self.track)
    def request_team(self,src,path):
        if not src or not path or src in self.team_loading or src in self.team_errors:return
        self.team_loading.add(src)
        root,done=self.root,self.team_queue
        def run():
            try:
                teams_db.read_save(root,src,path)
                done.put((src,None))
            except Exception as e:
                msg=str(e).replace(str(path),"[Spielstand]")[:200] if isinstance(e,ValueError) else type(e).__name__
                done.put((src,msg or "Unbekannter Lesefehler"))
        threading.Thread(target=run,daemon=True).start()
    def read_live_team(self,team,key=None,foreground=True):
        if not WITH_LIVE_READER:
            self.status.set("Diese Ausgabe liest Aufstellungen aus Spielständen.")
            return
        if self.tm_live_busy is not None:
            return
        if key is None:key=(self.src,self.team_selected)
        self.tm_live_busy=key
        self.tm_next=time.monotonic()+60
        if foreground:
            self.tm_live_enabled=True
            self.tm_live_error=None
            self.show("Aufstellung")
        def run():
            try:
                self.tm_live_queue.put((key,local_tac.collect(team),None,foreground))
            except Exception as e:
                msg=str(e) if isinstance(e,ValueError) else "Der lokale Live-Leser konnte nicht gestartet werden."
                self.tm_live_queue.put((key,None,msg,foreground))
        threading.Thread(target=run,daemon=True).start()
    def live_switch(self):
        if not WITH_LIVE_READER:return
        self.tm_live_enabled=not self.tm_live_enabled
        if not self.tm_live_enabled:self.tm_live_on=False
        else:self.tm_next=0
        self.api_signature=None
        self.show("Aufstellung")
    def graphic(self,event):
        c=event.widget;c.delete("all");w,h=event.width,event.height
        if w<10 or h<10:return
        stripe="#4e704e";line="#81a269"
        for i in range(0,7):
            x=-55+i*70
            c.create_polygon(x,0,x+32,0,x+110,h,x+78,h,fill="#294a36",outline="")
        c.create_rectangle(25,15,w-20,h-15,outline=stripe,width=1)
        mid=(w+5)/2;c.create_line(mid,15,mid,h-15,fill=stripe)
        rad=min(20,h/4);c.create_oval(mid-rad,h/2-rad,mid+rad,h/2+rad,outline=stripe,width=1)
        c.create_rectangle(w-61,h*.25,w-20,h*.75,outline=stripe)
        c.create_line(w*.30,h*.69,w*.51,h*.50,w*.73,h*.25,fill=line,width=2,smooth=True,dash=(4,4))
        for x,y,r in ((.30,.69,4),(.51,.50,5),(.73,.25,7)):
            c.create_oval(w*x-r,h*y-r,w*x+r,h*y+r,fill=ACC,outline="")
    def auto_start(self):
        self.poll_save()
    def refresh(self):
        if os.environ.get("LEO_WOLKE_EMBED")=="1" and (self.root/"freeze-design-test.flag").is_file():
            self.status.set("Wölkchen-Archiv: eingefrorener geprüfter Stand.");return
        if self.importing:return
        if self.career_anchor:self.run_save(Path(self.career_anchor),True)
        else:self.status.set('Kein bestätigter Spielstand. Unter "Spielstand wechseln" eine .fm-Datei auswählen.')
    def run_save(self,path,automatic=False):
        if (Path(__file__).resolve().parents[2]/"isolated-test.flag").is_file():
            self.status.set("Klassik-Abnahme: Teststand ohne Save-Import.");return
        if self.importing:return
        # Both explicit choices use the native shadow pipeline and its lock.
        # Only an explicit file choice may change the selected career.
        self.importing=True;self.fail_note=""
        self.status.set("Spielstand gefunden – wird lokal gelesen …")
        self.load_meter.report("Schritt 1 von 4: Spielstand prüfen")
        def run():
            try:
                from shadow_save4 import run
                mode="now" if automatic else "choose"
                out=run(self.root,mode,str(path) if mode=="choose" else None,
                        progress=self.events.put,on_rows=lambda n,total:self.events.put(("Spieler verarbeiten",n,total)))
                if out["state"] not in ("ok","duplicate","unchanged"):
                    raise ValueError(out.get("message","Keine Schattenkopie übernommen."))
                packet=module_sync.committed(self.root)
                if not packet:raise ValueError("Keine bestätigte Schattenkopie verfügbar.")
                self.jobq.put((packet,"",automatic))
            except Exception as e:
                msg=str(e).replace(str(path),"[Spielstand]")[:320]
                self.jobq.put((None,msg or e.__class__.__name__,automatic))
        threading.Thread(target=run,daemon=True).start()
    def poll_save(self):
        # The WPF application owns automatic save discovery. Classic follows
        # only finalized shadow commits, not intermediate Scouting settings.
        if self.importing:return False
        saved=module_sync.committed(self.root,self.db)
        if saved and saved!=(self.committed_src,self.track,self.career_anchor):
            self.adopt_commit(saved)
            return True
        return False
    def preview(self,page,names):
        lead=frm(self.body,PANEL);lead.pack(fill="x",pady=(0,11))
        lbl(lead,"Nicht verbunden",14,WARNING,bold=True).pack(fill="x",padx=16,pady=(11,3))
        lbl(lead,"Entwurf zur Layout-Abnahme. Kein Live-Zugriff, keine berechneten Werte.",10,MUTED).pack(fill="x",padx=16,pady=(0,12))
        stage=frm(self.body);stage.pack(fill="both",expand=True)
        stage.columnconfigure(0,weight=3);stage.columnconfigure(1,weight=2)
        for i,name in enumerate(names):
            row,col=divmod(i,2);stage.rowconfigure(row,weight=1)
            p=frm(stage,PANEL);p.grid(row=row,column=col,sticky="nsew",padx=(0,9) if col==0 else 0,pady=(0,9))
            lbl(p,f"0{i+1}   {name}",12,bold=True).pack(fill="x",padx=15,pady=(12,5))
            if page in ("Aufstellung","Spielanalyse") and i in (0,1):
                cv=tk.Canvas(p,bg="#142e2a",bd=0,highlightthickness=0,height=84);cv.pack(fill="both",expand=True,padx=15,pady=(0,12))
                def pitch(evt,c=cv):
                    c.delete("all");w,h=evt.width,evt.height
                    c.create_rectangle(12,9,w-12,h-9,outline="#406b60");c.create_line(w/2,9,w/2,h-9,fill="#406b60")
                    rad=min(26,h/4);c.create_oval(w/2-rad,h/2-rad,w/2+rad,h/2+rad,outline="#406b60")
                    for x,dx in ((12,33),(w-12,-33)):
                        c.create_rectangle(x,h*.28,x+dx,h*.72,outline="#406b60")
                cv.bind("<Configure>",pitch)
            elif page=="Training" and i==0:
                week=frm(p,PANEL);week.pack(fill="x",padx=15,pady=(4,9))
                for day in ("Mo","Di","Mi","Do","Fr","Sa","So"):
                    lbl(week,day,10,TEAL,bg=EDGE,padx=7,pady=5).pack(side="left",fill="x",expand=True,padx=(0,3))
            else:
                lbl(p,"Für dieses Modul noch keine Daten",9,MUTED).pack(fill="x",padx=15,pady=(0,12))
    def choose(self):
        if os.environ.get("LEO_WOLKE_EMBED")=="1" and (self.root/"freeze-design-test.flag").is_file():
            self.status.set("Wölkchen-Archiv: eingefrorener geprüfter Stand.");return
        if self.importing:return
        w=tk.Toplevel(self.r,bg=BG);w.title("LEO  /  Spielstand wechseln");w.geometry("630x420")
        w.transient(self.r)
        lbl(w,"Lokale FM27-Spielstände",19,bold=True).pack(fill="x",padx=15,pady=(14,4))
        lbl(w,"In den Standardordnern gefunden. Die neuesten Dateien stehen oben.",10,MUTED).pack(fill="x",padx=15)
        files=live.discover()
        box=tk.Listbox(w,bg=PANEL,fg=INK,selectbackground=ACC,selectforeground=DARK,font=(FONT,11),relief="flat",activestyle="none",highlightthickness=0)
        box.pack(fill="both",expand=True,padx=15,pady=10)
        for q in files:
            try:date=time.strftime("%d.%m.%Y %H:%M",time.localtime(q.stat().st_mtime))
            except OSError:date=""
            box.insert("end",q.stem+"    ·    "+date)
        if files:box.selection_set(0)
        actions=frm(w);actions.pack(fill="x",padx=15,pady=(0,10))
        def pick():
            ids=box.curselection()
            if ids:
                q=files[ids[0]];w.destroy();self.run_save(q)
        btn(actions,"Gefundenen Save laden",pick,True,state="normal" if files else "disabled").pack(side="left")
        def browse():
            q=filedialog.askopenfilename(parent=w,title="Lokalen FM27-Spielstand öffnen",filetypes=[("FM27-Spielstand","*.fm")])
            if q:w.destroy();self.run_save(Path(q))
        btn(actions,"Andere .fm-Datei …",browse).pack(side="right")
        box.bind("<Double-1>",lambda _:pick())
    def tick(self):
        try:
            while True:
                event=self.events.get_nowait()
                if isinstance(event,tuple):
                    self.load_meter.report(*event)
                else:
                    self.status.set(event)
                    if self.importing:self.load_meter.report(event)
        except queue.Empty:pass
        try:saved,e,auto=self.jobq.get_nowait()
        except queue.Empty:pass
        else:self.finish_import(saved,e,auto)
        try:
            while True:
                k,rows,note=self.gem_q.get_nowait()
                if self.gem_pending==k:
                    self.gem_pending=None
                    self.gem_cache=(k,rows,note)
                    if self.pname=="Scouting" and (self.gem_only or self.profile_filter_active() or self.ability_filter_active() or self.head_sort[0]=="index" or any(self.role_filter)):self.apply(False)
        except queue.Empty:pass
        try:
            while True:
                k=self.fee_queue.get_nowait()
                if self.fee_loading==k:self.fee_loading=None
                if self.src==k:
                    self.fee_views=[(f,p) for f,p in self.fee_views if f.winfo_exists()]
                    for f,p in self.fee_views:self.paint_fee(f,p)
                if self.pname=="Scouting":
                    self.scan_fees()
                    if self.src==k and self.gem_only and self.gem_view!="Pressing-Profil" and fees.info(self.db,k):
                        self.apply(False)
        except queue.Empty:pass
        try:
            while True:
                k,error=self.team_queue.get_nowait()
                self.team_loading.discard(k)
                if error:self.team_errors[k]=error
                if k==self.src and self.pname=="Spielanalyse":self.show(self.pname)
                if k==self.src and self.pname=="Übersicht" and (refresh:=getattr(self,"refresh_home",None)):refresh()
        except queue.Empty:pass
        try:
            while True:
                k,value,error,foreground=self.tm_live_queue.get_nowait()
                if self.tm_live_busy==k:self.tm_live_busy=None
                if k[0]==self.src and self.tm_live_enabled:
                    old=self.tm_live[1] if self.tm_live and self.tm_live[0]==k else None
                    changed=bool(value and (not old or old["plans"]!=value["plans"] or old["date"]!=value["date"] or
                           (self.team_pick_mode and old.get("fitness")!=value.get("fitness"))))
                    if value:
                        self.tm_live=(k,value)
                        if foreground or not old:
                            self.tm_live_on=True;self.team_tactic=0
                            if foreground:self.team_tab="picks"
                    modified=(error!=self.tm_live_error or changed or foreground)
                    self.tm_live_error=error
                    if modified and self.pname=="Aufstellung" and k[1]==self.team_selected:self.show("Aufstellung")
                    elif self.pname=="Taktik" and value and not old:self.show("Taktik")
        except queue.Empty:pass
        if getattr(self,"_tick_at",0)+4<time.monotonic():
            self._tick_at=time.monotonic()
            self.poll_save()
        self.r.after(125,self.tick)
    def close_revision_windows(self):
        for key in ("profile_window", "trainer_memory_window"):
            win=getattr(self,key,None)
            if win is not None and win.winfo_exists():win.destroy()
    def finish_import(self,saved,e,auto):
        self.importing=False
        if not e:
            self.load_meter.report("Synchronisieren und Ansicht aktualisieren")
            self.r.update_idletasks()
        self.load_meter.finish(error=bool(e))
        if e:
            self.fail_note=e
            self.status.set("Spielstand nicht geändert · "+e[:165])
            if not auto:messagebox.showerror("Spielstand nicht lesbar",e,parent=self.r)
            return
        self.adopt_commit(saved, force=True)
    def adopt_commit(self,saved,force=False):
        revision,path,anchor=saved
        historical=self.pname=="Scouting" and self.src!=self.committed_src and not force
        if not historical and self.src!=revision:
            self.clear_tip()
            self.close_revision_windows()
            self.tm_live=None;self.tm_live_on=False;self.tm_live_error=None;self.tm_next=0
        self.committed_src=revision;self.track=path;self.career_anchor=anchor
        if not historical:
            self.src=revision
            self.p=0
        self.team_errors.pop(revision,None)
        self.show(self.pname)
        self.status.set("Bestätigte Schattenkopie aktualisiert – Original-Spielstand unverändert")
    def source_change(self,event=None):
        i=self.src_combo.current()
        if i<0:return
        source=self.source_rows[i]["id"]
        if self.src!=source:self.close_revision_windows()
        # Historic Scouting/GEM selections are window-local; they must never
        # redirect the other modules or Developer API to another revision.
        self.src=source
        self.p=0;self.show("Scouting")
    def field(self,bar,title,var,w,values=None):
        p=frm(bar,PANEL);p.pack(side="left",padx=(0,9),pady=7)
        caption=lbl(p,title,8,TEAL,bold=True);caption.pack(fill="x",pady=(0,3))
        if values is None:
            e=tk.Entry(p,textvariable=var,width=w,background=BG,foreground=INK,insertbackground=INK,font=(FONT,10),
                       relief="flat",highlightthickness=1,highlightbackground=EDGE,highlightcolor=ACC,state="normal",takefocus=True)
            # Tk is embedded as a child of a separate WPF process. Give an
            # explicitly clicked editable field the keyboard focus.
            e.bind("<Button-1>",lambda event: event.widget.focus_force(),add="+")
        else:
            e=ttk.Combobox(p,textvariable=var,width=w,values=values,state="readonly")
        e.caption=caption
        e.pack(ipady=4,fill="x")
        e.bind("<Return>",lambda _:self.apply(gems=self.gem_only))
        if values:e.bind("<<ComboboxSelected>>",lambda _:self.apply())
        return e
    def scout(self):
        self.source_rows=s.sources(self.db)
        # Isolated snapshots may not carry a production active-source setting.
        # Select only the exact accepted revision, and only in this window.
        if not self.src and (Path(__file__).resolve().parents[2]/"isolated-test.flag").is_file():
            try:
                from source_plan341 import accepted
                source=accepted(self.root)["source"]
                watch=json.loads((self.root/"save-shadows"/"watch.json").read_text(encoding="utf-8"))
                keys={c["src"] for c in watch["careers"].values() if c.get("working")==source.get("file") and c.get("day")==source.get("game_date") and c.get("src")}
                if len(keys)==1 and any(x["id"] in keys for x in self.source_rows):self.src=next(iter(keys))
            except (OSError,ValueError,TypeError,KeyError):pass
        row=next((x for x in self.source_rows if x["id"]==self.src),None)
        self.cover=json.loads(row["stats"]) if row else {}
        self.base=self.cover.get("kind")=="fm27"
        hero=frm(self.body,DEEP);hero.pack(fill="x",pady=(0,9))
        story=frm(hero,DEEP);story.pack(side="left",fill="both",expand=True,padx=20,pady=(8,8))
        cv=tk.Canvas(hero,background=DEEP,highlightthickness=0,width=188,height=79)
        cv.pack(side="right",padx=(0,13),pady=2);cv.bind("<Configure>",self.graphic)
        lbl(story,"TRANSFERSTUDIO",8,ACC,bold=True).pack(fill="x")
        lbl(story,"GEM & Transfersuche",26,FACE,bold=True).pack(fill="x")
        title=(self.cover.get("club") or (row["label"] if row else "Lokalen Spielstand einlesen"))
        date_badge=source_status.labels(self.cover.get("date"))[0] if self.base else "Importierter Stand"
        msg=title+"  /  "+date_badge
        lbl(story,msg,10,"#c8dbb8",wraplength=740).pack(fill="x")
        metrics=frm(self.body);metrics.pack(fill="x",pady=(0,7))
        def count(n):return f"{n:,}".replace(",",".") if isinstance(n,int) else "—"
        for ix,(n,txt) in enumerate(((self.cover.get("rows"),"SPIELER IM SAVE"),(self.cover.get("price"),"MIT MARKTWERT"),(self.cover.get("pa"),"MIT POTENZIAL"))):
            p=frm(metrics,PANEL);p.pack(side="left",fill="x",expand=True,padx=(0,6))
            wrap=frm(p,PANEL);wrap.pack(fill="x",padx=11,pady=8)
            lbl(wrap,count(n),15,bold=True).pack(side="left",padx=(0,9))
            lbl(wrap,txt,8,TEAL,bold=True).pack(side="left")
        btn(metrics,"Diagnose",self.diagnose).pack(side="right",pady=3)
        if not row:
            p=frm(self.body,PANEL);p.pack(fill="both",expand=True)
            lbl(p,"Dein Save. Kein Export.",22,bold=True).pack(fill="x",padx=24,pady=(31,7))
            lbl(p,"LEO sucht beim Start in den üblichen FM27-Ordnern. Ist dein Spielstand woanders, wählst du ihn einmal. Danach liest LEO Änderungen an genau dieser Datei selbst ein.",11,MUTED,wraplength=700).pack(fill="x",padx=24,pady=6)
            btn(p,"Lokalen Spielstand auswählen",self.choose,True).pack(anchor="w",padx=24,pady=16)
            return
        filters=frm(self.body,PANEL);filters.pack(fill="x",pady=(0,9))
        from scout_filter46 import mount
        mount(self,filters)
        levelbar=frm(filters,EDGE);levelbar.pack(fill="x",padx=10,pady=(4,4))
        from scout_critical471 import LEVELS,LEVEL_SOURCE
        lbl(levelbar,"ZIELNIVEAU / TEST-GRENZEN",9,ACC,bold=True,padx=10,pady=4).pack(side="left")
        levelvar=tk.StringVar(value=self.scout_level471)
        levelbox=ttk.Combobox(levelbar,textvariable=levelvar,values=tuple(LEVELS),state="readonly",width=30,style="Scout46.TCombobox");levelbox.pack(side="left",padx=6)
        def changelevel(_):
            self.scout_level471=levelvar.get();self.p=0
            if self.profile_filter_active():self.apply(False)
        levelbox.bind("<<ComboboxSelected>>",changelevel)
        lbl(levelbar,"Community-Mediane England · andere Ligen sowie Elite/Amateur: TEST-Richtwerte. Zielniveau wählen.",9,MUTED,padx=8).pack(side="left")
        from league_reference471 import catalog,GOALS
        refs,auto,cur=catalog(self.root)
        refbar=frm(filters,EDGE);refbar.pack(fill="x",padx=10,pady=(0,4))
        lbl(refbar,"LIGAREFERENZ",9,ACC,bold=True,padx=8).pack(side="left")
        autolabel="Auto: "+(auto or "kein aktueller Ligabezug (TEST-Niveau)")
        reflabel=tk.StringVar(value=autolabel if self.scout_ref471=="AUTO" else next((k for k,v in refs.items() if v==self.scout_ref471),autolabel))
        searchref=tk.StringVar();entry=tk.Entry(refbar,textvariable=searchref,width=14,bg=BG,fg=INK,insertbackground=INK)
        entry.pack(side="left",padx=5);entry.bind("<Button-1>",lambda e:e.widget.focus_force(),add="+")
        refbox=ttk.Combobox(refbar,textvariable=reflabel,state="readonly",values=(autolabel,*refs),width=56,style="Scout46.TCombobox");refbox.pack(side="left",padx=5)
        entry.bind("<KeyRelease>",lambda _:refbox.configure(values=(autolabel,*[k for k in refs if all(w in k.casefold() for w in searchref.get().casefold().split())])))
        def selectref(_):
            self.scout_ref471=refs.get(reflabel.get(),"AUTO");self.p=0
            if self.profile_filter_active():self.apply(False)
        refbox.bind("<<ComboboxSelected>>",selectref)
        lbl(refbar,"Save zuerst · Basis nur Ergänzung",9,MUTED,padx=8).pack(side="left")
        squadbar=frm(filters,EDGE);squadbar.pack(fill="x",padx=10,pady=(0,4))
        lbl(squadbar,"KADERVERGLEICH",9,ACC,bold=True,padx=8).pack(side="left")
        goalvar=tk.StringVar(value=self.squad_goal471);goalbox=ttk.Combobox(squadbar,textvariable=goalvar,values=GOALS,state="readonly",width=23,style="Scout46.TCombobox");goalbox.pack(side="left",padx=5)
        lbl(squadbar,"Mindestabstand /100",9,MUTED,padx=5).pack(side="left")
        gapvar=tk.StringVar(value=str(self.squad_gap471));gapbox=ttk.Combobox(squadbar,textvariable=gapvar,values=tuple(range(0,21)),state="readonly",width=4);gapbox.pack(side="left")
        onlyvar=tk.BooleanVar(value=self.squad_only471)
        def squadchange(_=None):
            self.squad_goal471=goalvar.get();self.squad_gap471=int(gapvar.get());self.squad_only471=onlyvar.get();self.p=0;self.head_sort=("squad471",True)
            if self.role_filter[0]:self.apply(False)
        goalbox.bind("<<ComboboxSelected>>",squadchange);gapbox.bind("<<ComboboxSelected>>",squadchange)
        tk.Checkbutton(squadbar,text="Nur passende Kaderziele (TEST)",variable=onlyvar,command=squadchange,bg=EDGE,fg=INK,selectcolor=BG,activebackground=EDGE,activeforeground=INK).pack(side="left",padx=8)
        lbl(squadbar,"Kaderstand: "+(cur["day"] if cur else "offen"),9,MUTED,padx=5).pack(side="right")
        lbl(filters,"02  /  RAHMENBEDINGUNGEN",9,TEAL,bold=True,padx=10).pack(fill="x")
        f=frm(filters,PANEL);f.pack(anchor="w",padx=10)
        actions=frm(filters,PANEL);actions.pack(fill="x",padx=10,pady=(0,7))
        values=self.scout_filters or ("","","","","","Potenzial")
        self.v=[tk.StringVar(value=x if i!=1 else "") for i,x in enumerate(values)]
        self.watchflag=tk.BooleanVar(value=getattr(self,"watchonly",False))
        for ix,title,w in ((0,"NAME / VEREIN",20),(2,"WERT VON" if self.base else "WERT VON €",12),
                           (3,"WERT BIS" if self.base else "WERT BIS €",12),(4,"ALTER BIS",8)):
            entry=self.field(f,title,self.v[ix],w)
            if ix==3:self.gem_price_caption=entry.caption
        btn(actions,"Transfersuche",self.apply,True).pack(side="left",padx=(0,7))
        btn(actions,"GEM-Ranking",self.gems).pack(side="left",padx=(0,7))
        self.lens=tk.StringVar(value=self.gem_view)
        lens_box=ttk.Combobox(actions,textvariable=self.lens,state="readonly",values=tuple(gm.LENSES),width=17)
        lens_box.pack(side="left",padx=(0,7));lens_box.bind("<<ComboboxSelected>>",lambda _:self.gems() if self.gem_only else None)
        btn(actions,"GEM-Optionen",self.gem_settings).pack(side="left",padx=(0,7))
        btn(actions,"Suchgewichte",self.weight_settings47).pack(side="left",padx=(0,7))
        lbl(actions,"GEM-Sortierfokus",8,MUTED).pack(side="left",padx=(2,6))
        x=tk.Checkbutton(actions,text="Merkliste",variable=self.watchflag,command=lambda:self.apply(False),bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL,activeforeground=INK,font=(FONT,9))
        x.pack(side="left")
        self.convert_var=tk.BooleanVar(value=self.take_conversion)
        def change_gem_scope():
            self.take_conversion=self.convert_var.get()
            if self.gem_only:self.p=0;self.apply(False)
        tk.Checkbutton(actions,text="Umschüler bei Gems",variable=self.convert_var,command=change_gem_scope,
                       bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL,activeforeground=INK,font=(FONT,9)).pack(side="left",padx=(8,0))
        main=frm(self.body);main.pack(fill="both",expand=True)
        l=frm(main,PANEL);l.pack(side="left",fill="both",expand=True,padx=(0,10))
        self.detail=frm(main,PANEL,width=365);self.detail.pack(side="right",fill="y");self.detail.pack_propagate(False)
        header=frm(l,PANEL);header.pack(fill="x",padx=9,pady=(7,3))
        self.result_title=lbl(header,"",10,TEAL,bold=True);self.result_title.pack(side="left")
        self.gem_play_mode=tk.StringVar(value=getattr(self,"gem_play_show","Treffer"))
        self.gem_play_box=ttk.Combobox(header,textvariable=self.gem_play_mode,state="readonly",
                                       width=18,values=("Nur bestätigt","? Prüfen","Alle","Ausgeschlossen"))
        def scope_changed(_):
            self.gem_play_show=self.gem_play_mode.get()
            self.p=0
            if self.gem_only or self.profile_filter_active() or self.ability_filter_active():self.apply(False)
        self.gem_play_box.bind("<<ComboboxSelected>>",scope_changed)
        if WITH_AI:
            btn(header,"Mit Leo besprechen",self.scouting_chat,True).pack(side="right",padx=4)
        def plot():
            rows=list(self.gem_explain.values())
            if not any(r.get("advanced") for r in rows):
                self.status.set("Transferkarte: zuerst eine erweiterte GEM-Suche ausführen.");return
            from gem_view import price_compare
            src=self.src
            price_compare(self.r,rows,lambda n:self.open_profile(n,src))
        btn(header,"Transferkarte",plot).pack(side="right",padx=4)
        def cockpit():
            import scout_cockpit
            scout_cockpit.show(self,sys.modules[__name__])
        btn(header,"Scout-Cockpit",cockpit).pack(side="right",padx=4)
        btn(header,">",lambda:self.change_page(1)).pack(side="right",padx=(3,0))
        btn(header,"<",lambda:self.change_page(-1)).pack(side="right")
        self.base_cols=(("name","SPIELER",175),("club","VEREIN",115),("pos","POS",68),("age","J.",36),
                   ("price","MARKTWERT",95),("ca","CA",43),("pa","PA",43),("fit","ROLLENFIT",82),("profile","LEISTUNG",100),("index","LEO-INDEX",83),("ability","ATTRIBUT",79),("gem","GEM",62))
        self.cols=self.base_cols
        self.table=ttk.Treeview(l,columns=tuple(k for k,_,_ in self.cols),show="headings",selectmode="browse")
        self.table.tag_configure("zebra",background=DEEP)
        self.table.tag_configure("critical_stop",foreground="#FF857E",background="#381D28")
        self.table.tag_configure("critical_review",foreground="#FFD187")
        for i,(ident,title,w) in enumerate(self.cols):
            self.table.column(ident,width=w,minwidth=38 if i in (3,5,6) else 60,stretch=i in (0,1,4,7,8),anchor="w" if i<3 else "e")
        self.set_headings()
        sy=ttk.Scrollbar(l,orient="vertical",command=self.table.yview);self.table.configure(yscrollcommand=sy.set);sy.pack(side="right",fill="y");sx=ttk.Scrollbar(l,orient="horizontal",command=self.table.xview);self.table.configure(xscrollcommand=sx.set);sx.pack(side="bottom",fill="x");self.table.pack(fill="both",expand=True)
        self.table.bind("<<TreeviewSelect>>",self.select)
        self.table.bind("<Return>",self.open_selected_profile)
        self.table.bind("<KP_Enter>",self.open_selected_profile)
        self.table.bind("<ButtonPress-1>",self.press_player)
        self.table.bind("<ButtonRelease-1>",self.click_player)
        self.table.bind("<Motion>",self.hover)
        def leave(_):
            self.pressed_player=None;self.clear_tip()
        self.table.bind("<Leave>",leave)
        for event in ("<MouseWheel>",) if sys.platform=="win32" else ("<MouseWheel>","<Button-4>","<Button-5>"):
            self.table.bind(event,lambda _:self.clear_tip())
        self.tip_after=None;self.tip=None;self.hover_id=None;self.pressed_player=None
        lbl(l,"Interne Save-Währung, kein bestätigter Europreis. Marktwert ist keine Ablöse." if self.base else "Marktwert ist keine Ablöse. Fehlende Werte werden bei aktivem Budget ausgeschlossen.",8,MUTED,wraplength=690).pack(fill="x",padx=10,pady=5)
        self.search_formula=lbl(l,"",8,MUTED,wraplength=1000)
        self.search_formula.pack(fill="x",padx=10,pady=(0,4))
        self.p=0
        self.scan_fees()
        self.apply(False)
    def scan_fees(self):
        if (Path(__file__).resolve().parents[2]/"isolated-test.flag").is_file():return
        src=self.src
        if not src or src!=self.committed_src or self.fee_loading or src in self.fee_attempted or not self.track or self.cover.get("kind")!="fm27":return
        if fees.info(self.db,src):return
        self.fee_attempted.add(src);self.fee_loading=src
        path,root=self.track,self.root
        def run():
            try:fees.load(root,src,path)
            except Exception:
                # The profile remains usable when this save section is unsupported.
                pass
            finally:self.fee_queue.put(src)
        threading.Thread(target=run,daemon=True).start()
    def fee_card(self,host,r):
        frame=frm(host,PANEL)
        frame.pack(fill="x",padx=13,pady=(5,2))
        self.fee_views=[(f,p) for f,p in self.fee_views if f.winfo_exists()]
        self.fee_views.append((frame,r))
        self.paint_fee(frame,r)
    def paint_fee(self,frame,r,rows=None):
        for x in frame.winfo_children():x.destroy()
        if rows is None:rows=fees.evidence(self.db,r["src"],r["tag"])
        e=fees.best(rows)
        if e:
            tag="Ausstiegsklausel" if e["kind"]=="clause" else "Eigenes Gebot · Vertragsphase"
            text=tag+"  ·  "+eur(e["amount"]).replace(" €","")
        else:
            approx=fees.estimate(r,self.cover.get("date")) if self.base else None
            if approx:text="Ablöse grob  ·  "+eur(approx["low"]).replace(" €","")+"–"+eur(approx["high"]).replace(" €","")
            elif rows:text="Ablöse offen · Hinweise vorhanden"
            elif self.fee_loading==r["src"]:text="Ablösehinweise werden gelesen …"
            else:text="Ablöse offen"
        lbl(frame,text,8,TEAL,bold=True,wraplength=180).pack(side="left",fill="x",expand=True)
        btn(frame,"Ablöse prüfen",lambda:self.fee_details(frame.winfo_toplevel(),r)).pack(side="right",padx=(4,0))
    def fee_details(self,parent,r):
        w=tk.Toplevel(parent,bg=BG);w.title("LEO  /  Ablöse  /  "+r["name"]);w.geometry("700x490");w.transient(parent)
        from tk_lifetime import Lifetime
        life=Lifetime(w)
        lbl(w,r["name"],20,bold=True).pack(fill="x",padx=15,pady=(12,3))
        lbl(w,"MARKTWERT ≠ ABLÖSE",9,TEAL,bold=True).pack(fill="x",padx=15)
        lbl(w,"Marktwert laut Save: "+valuation(r,self.base),10,MUTED).pack(fill="x",padx=15,pady=(2,7))
        body=frm(w,PANEL);body.pack(fill="both",expand=True,padx=15,pady=(0,8))
        t=tk.Text(body,bg=PANEL,fg=INK,wrap="word",relief="flat",font=(FONT,10),padx=11,pady=8,highlightthickness=0)
        sc=ttk.Scrollbar(body,orient="vertical",command=t.yview);sc.pack(side="right",fill="y")
        t.configure(yscrollcommand=sc.set);t.pack(fill="both",expand=True)
        def fmt(n):return eur(n).replace(" €","")
        def fill():
            if not w.winfo_exists():return
            q=fees.evidence(self.db,r["src"],r["tag"])
            lines=[]
            if self.fee_loading==r["src"]:
                lines.append("LEO liest den lokalen Spielstand. Die Ansicht aktualisiert sich von selbst.")
                life.after(450,fill)
            elif not q:
                info=fees.info(self.db,r["src"])
                lines.append("Keine verwendbare Ausstiegsklausel oder eigenes Gebot im gelesenen Save gefunden." if info and info["contracts"] else "Dieser Save liefert hier keine lesbaren Ablösesignale.")
                lines.append("Die Preisforderung für deinen Verein ist offen. Der Marktwert ersetzt sie nicht.")
            for a in sorted(q,key=lambda x:(x["kind"] not in ("negotiating","clause"),x["amount"])):
                desc=a["label"]+": "+fmt(a["amount"])+" (Save-Währung)"
                if a.get("club"):desc+=" · "+a["club"]
                if a.get("expiry"):desc+=" · bis "+a["expiry"]
                lines.append(desc)
                k=a["kind"]
                if k=="conditional":lines.append("Bedingung in FM prüfen; nicht als gültige Ablöse für deinen Verein gerechnet.")
                if k=="clause":lines.append("Vertraglich gespeicherter Klauselbetrag. Kein Nachweis, dass der Spieler zu dir wechseln will.")
                if k in ("negotiating","pending"):
                    facts=[f"Grundbetrag {fmt(a['base'])}",f"Raten {fmt(a['rates'])}"] if a["rates"] else []
                    if a.get("incomplete"):facts.append("Teil der Raten nicht lesbar")
                    for condition,amount,extra in a.get("bonuses",[]):facts.append(f"{fmt(extra)} zusätzlich nach {amount} {condition}")
                    if a.get("resale"):facts.append(f"{a['resale']} % Weiterverkaufsgewinn")
                    if facts:lines.append(" · ".join(facts))
                    if k=="negotiating":lines.append("Festbetrag laut gespeichertem Gebot in der Vertragsphase. Noch kein vollzogener Transfer.")
                    else:lines.append("Dieses Gebot ist keine bestätigte Preisforderung.")
                lines.append("")
            est=fees.estimate(r,self.cover.get("date")) if self.base else None
            if est:
                lines.append("Verhandlungsspanne (Schätzung): "+fmt(est["low"])+" bis "+fmt(est["high"])+" (Save-Währung)")
                lines.append(f"Grundlage: Marktwert und ca. {est['months']} Monate Vertragslaufzeit, mit einem Altersfaktor.")
                lines.append(est["note"])
                lines.append("")
            lines.append("Kein Gehalt, Handgeld oder Beraterhonorar eingerechnet. Eine geringere verhandelte Ablöse ist möglich.")
            t.configure(state="normal");t.delete("1.0","end");t.insert("1.0","\n".join(lines));t.configure(state="disabled")
        fill()
    def gem_settings(self):
        w=tk.Toplevel(self.r,bg=BG);w.title("LEO / GEM-Optionen");w.transient(self.r)
        body=frm(w,PANEL);body.pack(fill="both",expand=True,padx=12,pady=12)
        current=self.gem_options
        val={}
        def field(name,text,takes=None):
            line=frm(body,PANEL);line.pack(fill="x",pady=3)
            lbl(line,text,10,INK).pack(side="left",padx=(0,15))
            v=val[name]=tk.StringVar(value=str(getattr(current,name) if getattr(current,name) is not None else ""))
            e=ttk.Combobox(line,textvariable=v,values=takes,width=28,state="readonly") if takes else ttk.Entry(line,textvariable=v,width=31)
            e.pack(side="right")
        field("system","Taktisches System",gi.SYSTEMS)
        field("focus","Suchfokus",gi.FOCUSES)
        field("price","Budget bezieht sich auf",gi.PRICE_MODES)
        field("fee","Zusätzliche Ablösegrenze")
        field("wage","Wochengehalt bis")
        field("total","Ablöse + 52 Wochen Gehalt bis")
        field("months","Restvertrag höchstens (Monate)")
        field("side","Außenverteidigerseite",("","links","rechts"))
        field("level","Rollen-Mindestniveau (−3 bis +3)",tuple(range(-3,4)))
        from gem_nations474 import REGIONS,DUAL
        field("min_ca","CA mindestens")
        field("min_pa","PA mindestens")
        field("region","Nationalität / Region",REGIONS)
        field("dual","Zweitnationalität berücksichtigen",DUAL)
        preset=tk.BooleanVar(value=False)
        def youth_preset():
            from gem_practice473 import YOUTH
            val["focus"].set(YOUTH);val["min_ca"].set("90");val["min_pa"].set("150");val["region"].set("EU-intern");val["dual"].set("Ja");preset.set(True)
        btn(body,"U17 EU · CA 90 / PA 150",youth_preset,True).pack(fill="x",pady=4)
        picked=current.target if self.gem_target_src==self.src else None
        name=tk.StringVar()
        def target_label():
            q=s.player(self.db,self.src,picked) if picked is not None else None
            name.set(q["name"] if q else "Kein Partner ausgewählt")
        def pick(value):
            nonlocal picked
            picked=value
            target_label()
        target_label()
        line=frm(body,PANEL);line.pack(fill="x",pady=(7,5))
        lbl(line,"Project 100 / Sturmduo · Partner",10,ACC).pack(side="left")
        btn(line,"Auswahl übernehmen",lambda:pick(self.n)).pack(side="right")
        btn(line,"Löschen",lambda:pick(None)).pack(side="right",padx=4)
        lbl(body,size=10,color=MUTED,textvariable=name).pack(fill="x")
        # Choose a current own striker directly, without searching through the transfer market.
        from team_source import cached as cached_team
        own_data=cached_team(self.db,self.src) or {}
        own_teams=[t for t in (own_data.get("teams") or {}).values() if t.get("own")]
        partner_choices={}
        if len(own_teams)==1:
            for entry in own_teams[0].get("players",[]):
                n=entry if type(entry)==int else entry.get("n")
                if type(n)!=int:continue
                pr=s.player(self.db,self.src,n)
                if pr and "stc" in roles.natural(pr["position"]):
                    partner_choices[pr["name"]+" · UID "+str(pr["tag"])]=n
        if partner_choices:
            selected=tk.StringVar(value=next((k for k,v in partner_choices.items() if v==picked),"Eigenen Stürmer auswählen"))
            combo=ttk.Combobox(body,textvariable=selected,values=tuple(partner_choices),state="readonly",width=42)
            combo.pack(fill="x",pady=4)
            combo.bind("<<ComboboxSelected>>",lambda _:pick(partner_choices[selected.get()]))
        lbl(body,"Praxis: belegte Liga-Leistung · Jugend: Entwicklungsprojektion · Sturmduo: beide Richtungen. Max. 26; Knipser mindestens 0,35 Nichtelfmetertore/90 und Praxiswert 50 (TEST).",9,MUTED,wraplength=460).pack(fill="x",pady=4)
        note=tk.StringVar()
        lbl(body,size=9,color=MUTED,textvariable=note,wraplength=460).pack(fill="x",pady=6)
        def save():
            money={}
            for key in ("fee","wage","total"):
                txt=val[key].get().strip()
                if self.base and ("€" in txt or "eur" in txt.casefold()):
                    note.set("Bitte Beträge ohne € in der Währung des Spielstands eingeben.");return
                money[key]=s.amount(txt) if txt else None
                if txt and money[key] is None:note.set("Bitte einen gültigen Betrag in Save-Währung eintragen.");return
            m=val["months"].get().strip()
            if m and (not m.isascii() or not m.isdigit() or len(m)>3):note.set("Restvertrag: ganze Monate eingeben.");return
            limits={}
            for key in ("min_ca","min_pa"):
                t=val[key].get().strip()
                if t and (not t.isascii() or not t.isdigit() or not 1<=int(t)<=200):note.set("CA/PA: 1 bis 200 oder leer.");return
                limits[key]=int(t) if t else None
            if preset.get():self.v[4].set("16")
            self.gem_options=gi.Options(**money,**limits,region=val["region"].get(),dual=val["dual"].get(),months=int(m) if m else None,target=picked,
                  **{k:val[k].get() for k in ("system","focus","price","side")},level=int(val["level"].get()))
            self.gem_target_src=self.src
            w.destroy()
            if self.gem_only or preset.get():self.gems()
            else:self.apply()
        btn(body,"Übernehmen",save,True).pack(anchor="e",pady=(3,0))

    def gems(self):
        raw=self.v[3].get().strip()
        cap=s.amount(raw) if raw else None
        if raw and not cap:
            self.status.set("Bitte ein gültiges maximales Budget größer null eingeben oder das Feld leer lassen.");return
        if cap is None and self.gem_options.fee is None and (self.gem_options.price!="Marktwert" or self.gem_options.focus=="Preis-Leistung"):
            self.status.set("Dieser Preisfokus benötigt ein Budget. Für GEM Sport: Marktwert / Ausgewogen wählen.");return
        self.gem_view=self.lens.get()
        self.head_sort=("gem",True)
        self.gem_only=True
        self.apply(gems=True)
    def ability_filter_active(self):
        return bool(getattr(self,"ability_filter46",()))
    def profile_filter_active(self):
        return getattr(self,"gem_play_filter",((),"Egal","Egal"))!=((),"Egal","Egal")
    def gem_result(self,q,lo,hi,age,watch,sort,desc,profiles_only=False):
        pick=self.role_filter;mode="profiles" if profiles_only else gm.LENSES[self.gem_view]
        if mode not in ("press","profiles") and self.gem_options.price!="Marktwert" and lo is not None:
            self.status.set("Wert von wird im Ablösemodus weiterhin als Mindest-Marktwert verwendet.")
        from dataclasses import replace
        config=self.gem_options
        if self.gem_target_src!=self.src and config.target is not None:config=replace(config,target=None)
        include_switch=self.take_conversion and (mode!="press" or any(pick))
        f=getattr(self,"gem_play_filter",((),"Egal","Egal"))
        pf=f if f!=((),"Egal","Egal") else None
        af=getattr(self,"ability_filter46",())
        from league_reference471 import ref_context,squad_context
        level=ref_context(self.root,self.scout_ref471,pick[0],self.scout_level471)
        squad=squad_context(self.root,pick[0])
        goal,gap=self.squad_goal471,self.squad_gap471;candidate_day=self.cover.get("date")
        weights=dict(self.scout_weights47);want_index=sort=="index";levelkey=(level["source_id"],level["label"],self.scout_ref471) if isinstance(level,dict) else level
        k=(self.src,q,lo,hi,age,watch,pick,mode,include_switch,config,
           bool(fees.info(self.db,self.src)) if mode not in ("press","profiles") else False,pf,af,tuple(sorted(weights.items())),want_index,levelkey,squad["source"] if squad else None,goal,gap)
        if not self.gem_cache or self.gem_cache[0]!=k:
            if k!=self.gem_pending:
                if self.gem_cancel:self.gem_cancel.set()
                cancel=self.gem_cancel=threading.Event()
                self.gem_pending=k
                self.table.delete(*self.table.get_children());self.gem_explain={}
                self.result_title.configure(text="Suche läuft …");self.detail_player(None)
                path=self.track if self.src==self.committed_src and self.cover.get("kind")=="fm27" else None
                tracked=path
                root=self.root
                def run():
                    note=""
                    if tracked and not cancel.is_set() and not (Path(__file__).resolve().parents[2]/"isolated-test.flag").is_file():
                        try:gs.load(root,k[0],tracked,lambda msg:self.events.put(msg) if not cancel.is_set() else None)
                        except Exception:note="Saisonleistung nicht lesbar; Wertung nutzt die verfügbaren Attribute."
                    if cancel.is_set():return
                    try:
                        with closing(s.open_db(root)) as db:
                            if profiles_only:
                                from scout_performance46 import candidates
                                r=candidates(db,k[0],q,lo,hi,age,watch,pick,pf,cancel,ability_filter=af,critical_level=level,options=config,root=root)
                            else:
                                r=s.gem_candidates(db,k[0],q,lo,hi,age,watch,pick,mode,include_switch,k[9],cancel=cancel,play_filter=pf,ability_filter=af,critical_level=level,root=root,
                                    progress=lambda n:self.events.put(n if isinstance(n,str) else f"GEM-Suche · {n:,} Profile geprüft".replace(",",".")))
                            if want_index or squad:
                                from ability_compass46 import from_raw
                                from league_reference471 import squad_compare
                                ids={x["n"]:x for x in r}
                                numbers=list(ids)
                                for i in range(0,len(numbers),400):
                                    if cancel.is_set():return
                                    part=numbers[i:i+400];marks=",".join("?" for _ in part)
                                    for raw in db.execute("select n,tag,raw,position from players where src=? and n in ("+marks+")",(k[0],*part)):
                                        if squad:ids[raw["n"]]["squad471"]=squad_compare(raw["raw"],pick[0],squad,int(raw["tag"]) if str(raw["tag"]).isdigit() else None,candidate_day,goal,gap,ids[raw["n"]],af)
                                        if not want_index:continue
                                        idx="gkindex" if roles.natural(raw["position"])=={"gk"} else "index"
                                        d=from_raw(raw["raw"],raw["position"],(idx,))[idx]
                                        ids[raw["n"]]["index_value47"]=d["value"] if d["complete"] else None
                    except (ValueError,TypeError,KeyError,sqlite3.Error,RuntimeError) as e:
                        r=[];note="Gem-Suche fehlgeschlagen: "+(str(e) if isinstance(e,ValueError) else e.__class__.__name__)
                    if not cancel.is_set():
                        from scout_result47 import project,common_comparison
                        for row in r:
                            row["result47"]=project(row,pf[0] if pf else (),af,weights,pick)
                        common_comparison(r,pf[0] if pf else (),af,weights,pick)
                        self.gem_q.put((k,r,note))
                threading.Thread(target=run,daemon=True).start()
            self.status.set("LEO prüft Rollenqualität, Preis und belegte Saisonleistung …")
            return None
        _,rows,note=self.gem_cache
        field={"gem":"gemfit","ca":"ca","pa":"pa","fit":"rolefit","name":"name","pos":"position",
               "club":"club","price":"value_high","age":"age","ability":"ability_rank","index":"index_value47"}.get(sort,"gemfit")
        if sort in ("practice473","minutes473","league473","pair473","nation474","youth474","age475"):
            def practical(r):
                x=r.get("practice473") or {}
                return {"age475":(r.get("age475") or {}).get("index"),"practice473":x.get("performance_score"),"minutes473":x.get("minutes"),
                    "league473":(x.get("league") or {}).get("league"),"pair473":(x.get("pair") or {}).get("score"),"nation474":(r.get("nationality474") or {}).get("label"),"youth474":(x.get("youth_basis") or {}).get("score")}[sort]
            found=[(practical(a),a) for a in rows if practical(a) is not None]
            missing=[a for a in rows if practical(a) is None]
            ranked=[a for _,a in sorted(found,key=lambda v:v[0],reverse=desc)]+missing
        dynamic=sort in ("relative47","match47","core47","coverage47","why47","f47_role","critical471","squad471","squadstatus471") or sort.startswith(("p47_","a47_"))
        if sort in ("practice473","minutes473","league473","pair473","nation474","youth474","age475"):pass
        elif dynamic:
            from scout_result47 import rank
            ranked=rank(rows,sort,desc)
        else:
            found=[a for a in rows if a.get(field) not in (None,"")]
            missing=[a for a in rows if a.get(field) in (None,"")]
            ranked=sorted(found,key=lambda r:r[field].casefold() if isinstance(r[field],str) else r[field],reverse=desc)+missing
        if pf:
            if sort=="profile":
                ranked.sort(key=lambda r:(r["performance42"]["must"],r["performance42"]["bonus"]),reverse=desc)
                ranked.sort(key=lambda r:r["performance42"]["status"]!="passt")
            elif (not dynamic and sort not in ("gem","index")) or sort=="match47":
                ranked.sort(key=lambda r:r["performance42"]["status"]!="passt")
            checked=sum(r["performance42"]["status"]=="passt" for r in ranked)
            review=sum(r["performance42"]["status"]=="prüfen" for r in ranked)
            excluded=len(ranked)-checked-review
            note=(note+" · " if note else "")+f"{checked} bestätigt · {review} Prüfen · {excluded} kritische Ausschlüsse (übrige Filter erfüllt)"
            if not self.gem_play_box.winfo_manager():self.gem_play_box.pack(side="left",padx=8)
            scope=self.gem_play_mode.get()
            if scope in ("Treffer","Nur bestätigt"):allowed={"passt"}
            elif scope=="Ausgeschlossen":allowed={"ausgeschlossen"}
            elif scope=="Alle":allowed={"passt","prüfen"}
            else:allowed={"prüfen"}
            ranked=[r for r in ranked if r["performance42"]["status"] in allowed]
            if scope=="Alle":ranked.sort(key=lambda r:r["performance42"]["status"]!="passt")
        else:
            self.gem_play_box.pack_forget()
        if af:note=(note+" · " if note else "")+f"{len(ranked)} erfüllen die Attribut-Mindestwerte (vollbelegt)"
        if squad:
            qualified=sum(bool(r.get("squad471") and r["squad471"].get("qualified") is True) for r in ranked)
            note=(note+" · " if note else "")+f"{qualified} passen zum Transferziel (TEST)"
            if self.squad_only471:ranked=[r for r in ranked if r.get("squad471",{}).get("qualified") is True]
        if not profiles_only:
            from gem_practice473 import shortlist
            total_before=len(ranked)
            ranked=shortlist(ranked,show_excluded=bool(pf and self.gem_play_mode.get()=="Ausgeschlossen"),show_review=bool(pf and self.gem_play_mode.get() in ("? Prüfen","Alle")))
            note=(note+" · " if note else "")+f"Top {len(ranked)} von {total_before} GEM-Kandidaten · maximal 26"
        import zlib
        chunk=[row|{"advanced":json.loads(zlib.decompress(row["detail_z"]))} if "detail_z" in row else row
               for row in ranked[self.p*100:self.p*100+100]]
        self.gem_explain={a["n"]:a for a in chunk}
        return len(ranked),chunk,note
    def clear_tip(self):
        if getattr(self,"tip_after",None):
            self.r.after_cancel(self.tip_after);self.tip_after=None
        if getattr(self,"tip",None):
            self.tip.destroy();self.tip=None
        self.hover_id=None
    def table_player(self,event):
        if self.table.identify_region(event.x,event.y) not in ("tree","cell"):return ""
        return self.table.identify_row(event.y)
    def press_player(self,event):
        self.pressed_player=self.table_player(event)
        self.clear_tip()
    def open_selected_profile(self,event=None):
        table=getattr(self,"table",None)
        if table is None or not table.winfo_exists():return
        selected=table.selection()
        if selected:self.open_profile(int(selected[0]))
        if event is not None:return "break"

    def open_profile(self,n,expected_src=None):
        if not self.src or expected_src is not None and expected_src!=self.src:return
        seed=getattr(self,"profile_seed",None)
        row=seed[2] if seed and seed[:2]==(self.src,n) else s.player(self.db,self.src,n)
        if row is None:
            self.status.set("Das Spielerprofil gehört nicht mehr zur aktiven Auswahl.")
            return
        return self.full_attributes(row)

    def click_player(self,event):
        ident=self.table_player(event)
        pressed=self.pressed_player;self.pressed_player=None
        if not ident or ident!=pressed:return
        self.open_profile(int(ident))
    def hover(self,event):
        ident=self.table_player(event)
        if ident==self.hover_id:return
        self.clear_tip()
        if not ident or self.pressed_player:return
        self.hover_id=ident
        x,y=event.x_root,event.y_root
        def display_tip():
            self.tip_after=None
            if self.pname!="Scouting" or not self.table.exists(ident) or self.hover_id!=ident:return
            p=s.player(self.db,self.src,int(ident))
            if p:self.preview_player(p,x,y)
        self.tip_after=self.r.after(365,display_tip)
    def preview_player(self,p,x,y):
        tip=tk.Toplevel(self.r);tip.withdraw();tip.overrideredirect(True)
        tip.configure(bg=DEEP)
        head=frm(tip,DEEP);head.pack(fill="x",padx=11,pady=(8,6))
        lbl(head,p["name"],15,FACE,bold=True,wraplength=570).pack(fill="x")
        value=valuation(p,self.base)
        q=fees.best(fees.evidence(self.db,p["src"],p["tag"]))
        if q:
            caption="Klausel" if q["kind"]=="clause" else "Vertragsphase"
            lbl(head,caption+"  "+eur(q["amount"]).replace(" €",""),8,ACC,wraplength=570).pack(fill="x",pady=(1,0))
        lbl(head," · ".join((display(p["club"]),display(p["position"]),"CA "+display(p["ca"]),
                            "PA "+display(p["pa"]),"Wert "+value)),8,"#d1e6bf",wraplength=570).pack(fill="x",pady=(2,0))
        from ability_compass46 import summary,format_value
        cap=summary(p["raw"],p["position"])
        lbl(head,"Kompass: "+" · ".join(v["label"].replace("LEO-Feldspielerindex","Index").replace("LEO-Torwartindex","TW-Index")+" "+format_value(v) for v in cap.values()),9,ACC,wraplength=570).pack(fill="x",pady=4)
        from scout_result47 import explanation
        evidence=explanation(self.gem_explain.get(p["n"],{}))
        if evidence:lbl(head,("SUCHPROFIL\n"+evidence)[:800],9,ACC,wraplength=570).pack(fill="x",pady=3)
        data=frm(tip,PANEL);data.pack(fill="both",expand=True,padx=1,pady=(0,1))
        cols=frm(data,PANEL);cols.pack(fill="x",padx=8,pady=(7,2))
        groups=("Torwart" if "gk" in roles.natural(p["position"]) else "Technik","Mental","Physis")
        attrs=roles.attributes(p["raw"])
        for g in groups:
            col=frm(cols,PANEL);col.pack(side="left",fill="both",expand=True,padx=4)
            lbl(col,g.upper(),8,TEAL,bold=True).pack(fill="x",pady=(0,3))
            for key,caption in pr.GROUPS[g]:
                val=attrs.get(roles.key(key))
                line=frm(col,PANEL);line.pack(fill="x")
                lbl(line,caption,8,INK,width=20).pack(side="left")
                lbl(line,display(val),8,TEAL if val and val>=15 else MUTED,bold=bool(val),width=3).pack(side="right")
        best,alt=lr.recommend(p["raw"],p["position"])
        if best:
            role=" / ".join(name for _,name in best["roles"])
            lbl(data,"Leo: "+role,8,TEAL,bold=True,wraplength=565).pack(fill="x",padx=11,pady=(3,1))
        if alt:
            v=roles.POSITIONS[alt["pos"]].split(" · ")[0]
            tag="Seitenwechsel testen" if alt["kind"]=="side" else "Umschulung testen"
            lbl(data,tag+": "+v+" · "+ " / ".join(name for _,name in alt["roles"]),8,MUTED,wraplength=565).pack(fill="x",padx=11)
        lbl(data,"Klick für das volle Profil",8,MUTED).pack(fill="x",padx=11,pady=(3,7))
        tip.update_idletasks()
        tw,th=tip.winfo_reqwidth(),tip.winfo_reqheight()
        # Anchor above or below the pointer, never across its active row.
        rx=self.r.winfo_rootx();ry=self.r.winfo_rooty()
        rw=self.r.winfo_width();rh=self.r.winfo_height()
        nx=min(max(rx+4,x+16),max(rx+4,rx+rw-tw-8))
        ny=y+22 if y+22+th<=ry+rh else max(ry+4,y-th-22)
        if ny<=y<=ny+th:
            if x+18+tw<=rx+rw:nx=x+18
            elif x-tw-18>=rx:nx=x-tw-18
        tip.geometry(f"{tw}x{th}{nx:+d}{ny:+d}")
        self.tip=tip
        tip.deiconify()
    def weight_settings47(self):
        from scout_result47 import weights_for,save_weights
        from gem_play42 import P
        from ability_compass46 import NAMES
        chosen=getattr(self,"gem_play_filter",((),"Egal","Egal"))[0];ability=getattr(self,"ability_filter46",())
        weights=weights_for(chosen,ability,self.scout_weights47,self.role_filter)
        if not weights:self.status.set("Zuerst Eigenprofil oder Attributfilter auswählen.");return
        window=tk.Toplevel(self.r,bg=BG);window.title("LEO / Suchgewichte");window.geometry("540x"+str(min(750,200+40*len(weights))));window.transient(self.r)
        lbl(window,"SCOUTINGPHILOSOPHIE",17,ACC,bold=True,padx=12,pady=8).pack(fill="x")
        lbl(window,"Gewichte 0–100; werden auf 100 % normiert. Muss/Bonus und Mindestfilter bleiben unverändert. 0 = nur filtern, nicht bewerten.",10,MUTED,wraplength=500,padx=12,pady=3).pack(fill="x")
        labels={f"p47_{k}":P[k].title+" ("+req+")" for k,req in chosen}|{f"a47_{k}":NAMES[k] for k,_ in ability}
        if "f47_role" in weights:labels["f47_role"]="FM-Rollenfit"
        body=frm(window,PANEL);body.pack(fill="both",expand=True,padx=12,pady=5)
        inputs={}
        for k,v in weights.items():
            line=frm(body,PANEL);line.pack(fill="x",pady=3)
            lbl(line,labels[k],10,INK).pack(side="left",padx=5)
            var=inputs[k]=tk.StringVar(value=f"{v:g}")
            e=tk.Entry(line,textvariable=var,width=9,bg=BG,fg=INK,insertbackground=INK);e.pack(side="right",padx=5)
        notice=lbl(window,"",9,ACC,wraplength=490,padx=12,pady=4);notice.pack(fill="x")
        def receive():
            import math
            try:
                vals={k:float(v.get().replace(",",".")) for k,v in inputs.items()}
                if not all(math.isfinite(v) and 0<=v<=100 for v in vals.values()) or not sum(vals.values()):raise ValueError()
                result=self.scout_weights47|vals;save_weights(self.root,result)
            except (ValueError,OSError) as exc:notice.configure(text="Mindestens ein Gewicht >0, alle 0–100. Speichern muss möglich sein.");return
            self.scout_weights47=result;window.destroy()
            self.head_sort=("relative47",True);self.p=0;self.apply(False)
        def reset():
            for k,v in weights_for(chosen,ability,pick=self.role_filter).items():inputs[k].set(f"{v:g}")
        btn(window,"Standard",reset).pack(side="left",padx=12,pady=8)
        btn(window,"Gewichte speichern und sortieren",receive,True).pack(side="right",padx=12,pady=8)
    def refresh_search_columns47(self):
        from scout_result47 import columns
        chosen=getattr(self,"gem_play_filter",((),"Egal","Egal"))[0]
        ability=getattr(self,"ability_filter46",())
        from league_reference471 import squad_context
        self.squad_preview471=squad_context(self.root,self.role_filter[0])
        dynamic=columns(chosen,ability,self.role_filter,bool(self.squad_preview471))
        # Keep criteria beside the player, with market/CA/PA still accessible.
        rest=tuple(c for c in self.base_cols[4:] if c[0]!="gem")
        gemcol=(("gem","GEM /100" if self.v[3].get().strip() or self.gem_options.fee is not None else "GEM SPORT /100",120),) if self.gem_only else ()
        if self.gem_only and self.gem_options.focus in gi.PRACTICE_FOCUSES and self.gem_view!="Pressing-Profil":
            gemcol+= (("practice473","PRAXIS /100",110),("minutes473","MINUTEN",90),("league473","LIGA / BELEGE",240),("pair473","DUO /100",92))
        if self.gem_options.region!="Alle":gemcol+=(("nation474","NATION / KLUB",155),)
        youth=self.gem_options.focus==gi.PRACTICE_FOCUSES[1]
        requested_age=s.num(self.v[4].get().strip(),12,100) if self.v[4].get().strip() else None
        if youth or (requested_age is not None and requested_age<=20):gemcol+=(("age475","ALTERS-GEM /100",135),)
        if self.gem_only and youth:gemcol+=(("youth474","MENTALBASIS /100",130),)
        cols=self.base_cols[:4]+gemcol+dynamic+rest
        if dynamic:cols=tuple(col for col in cols if col[0]!="ability")
        if cols!=self.cols:
            self.table.delete(*self.table.get_children())
            self.cols=cols;self.table.configure(columns=tuple(k for k,_,_ in cols))
            for k,title,w in cols:
                self.table.column(k,width=w,minwidth=min(w,55),stretch=k in ("name","club","why47"),anchor="w" if k in ("name","club","pos","why47") else "e")
        from scout_result47 import weights_for
        w=weights_for(chosen,ability,self.scout_weights47,self.role_filter);v=sum(w.values())
        self.search_formula.configure(text=("Rohindex: gewichtete 0–100-Werte (unterschiedliche Maßstäbe). Vergleich: alle Kriterien als Perzentile derselben vollständigen Treffergruppe (mind. 12; keine Erfolgswahrscheinlichkeit). Belege: vorhanden / benötigt. Restgewicht: "+", ".join(f"{k[4:]} {100*x/v:.0f} %" for k,x in w.items()) if dynamic and v else "") )
        if self.head_sort[0] not in {k for k,_,_ in cols}:self.head_sort=("match47",True) if dynamic else ("pa",True)
    def set_headings(self):
        for k,title,_ in self.cols:
            arrow=(" ↓" if self.head_sort[1] else " ↑") if self.head_sort[0]==k else ""
            self.table.heading(k,text=title+arrow,command=lambda col=k:self.sort_on(col))
    def sort_on(self,k):
        if k=="ability" and not self.ability_filter_active():
            self.status.set("Zuerst einen Attribut-Mindestfilter hinzufügen.");return
        if k=="profile" and not self.profile_filter_active():
            self.status.set("Zuerst ein LEO-Eigenprofil auswählen.");return
        if k=="gem" and not self.gem_only:
            self.status.set("Gems finden starten, um den Gem-Wert zu berechnen.");return
        if k=="fit" and not self.gem_only and not any(self.role_filter[1:]):
            self.status.set("Im Spielerprofil zuerst eine Rolle auswählen und auf die Suche anwenden.");return
        old,descending=self.head_sort
        self.head_sort=(k,not descending if k==old else k in ("pa","ca","fit","profile","gem","ability","match47","core47","coverage47","relative47","index","f47_role","critical471","squad471","practice473","minutes473","pair473","youth474","age475") or k.startswith(("p47_","a47_")))
        self.p=0
        self.apply(False)
    def apply(self,reset=True,gems=False):
        if not self.src:return
        values=tuple(x.get().strip() for x in self.v)
        q,pos,lo,hi,age,order=values
        vals=[s.amount(x) if x else None for x in (lo,hi)]
        if self.base and any("€" in x or "eur" in x.casefold() for x in (lo,hi)):
            self.status.set("Für Save-Werte ohne € filtern. Die interne Währung ist nicht als EUR belegt.");return
        a=s.num(age,12,100) if age else None
        if (lo and vals[0] is None) or (hi and vals[1] is None) or (age and a is None) or (None not in vals and vals[0]>vals[1]):
            self.status.set("Filter ungültig. Beispiele: 50k bis 750.000, Alter 23.");return
        if reset:
            if getattr(self,"commit_ability_filter46",None) and not self.commit_ability_filter46():return
            self.p=0;self.gem_only=gems
            if self.gem_options.focus==gi.PRACTICE_FOCUSES[1]:self.head_sort=("age475",True)
            elif gems and self.gem_options.focus in gi.PRACTICE_FOCUSES:self.head_sort=("gem",True)
            elif self.profile_filter_active() or self.ability_filter_active() or any(self.role_filter[1:]):self.head_sort=("match47",True)
            elif not gems and self.head_sort[0] in ("gem","profile","fit","ability"):self.head_sort=("fit",True) if any(self.role_filter[1:]) else ("pa",True)
            elif not gems and any(self.role_filter[1:]):self.head_sort=("fit",True)
        self.scout_filters=values
        self.watchonly=self.watchflag.get()
        price_title="WERT BIS" if self.base else "WERT BIS €"
        if self.gem_only and self.gem_view!="Pressing-Profil" and self.gem_options.price!="Marktwert":price_title="ABLÖSEBUDGET"
        self.gem_price_caption.configure(text=price_title)
        from league_reference471 import squad_context
        profiles_only=not self.gem_only and ((a is not None and a<=20) or self.gem_options.focus==gi.PRACTICE_FOCUSES[1] or self.gem_options.region!="Alle" or self.gem_options.min_ca is not None or self.gem_options.min_pa is not None or self.profile_filter_active() or self.ability_filter_active() or self.head_sort[0]=="index" or any(self.role_filter[1:]) or bool(squad_context(self.root,self.role_filter[0])))
        if not self.gem_only and not profiles_only and self.gem_pending is not None:
            if self.gem_cancel:self.gem_cancel.set()
            self.gem_pending=None
        self.refresh_search_columns47()
        order,desc=self.head_sort
        self.set_headings()
        extra=""
        if self.gem_only or profiles_only:
            result=self.gem_result(q,*vals,a,self.watchonly,order,desc,profiles_only)
            if result is None:return
            total,rows,extra=result
        else:
            self.gem_play_box.pack_forget()
            self.gem_explain={}
            total,rows=s.search(self.db,self.src,q,pos,*vals,a,order,self.watchonly,self.p,False,self.role_filter,desc,root=self.root)
        self.total=total
        import coach_scouting
        active=bool(q or pos or lo or hi or age or self.watchonly or any(self.role_filter) or self.gem_only or profiles_only)
        labels=[roles.label(roles.catalog()[(phase,k)])
                for phase,k in zip(("ip","oop"),self.role_filter[1:]) if (phase,k) in roles.catalog()]
        self.leo_scouting_view=coach_scouting.capture(self.src,self.cover,rows,total,self.p,
            "Gems" if self.gem_only else "Scouting",
            {"Position":pos or self.role_filter[0] or None,"Marktwert von":vals[0],"Marktwert bis":vals[1],
             "Maximalalter":a,"Rollen":labels,"Merkliste":bool(self.watchonly),"LEO-Eigenprofile":list(getattr(self,"gem_play_filter",((),"Egal","Egal"))[0]),"Attributkompass":list(getattr(self,"ability_filter46",())),
             "Preismodus":self.gem_options.price if self.gem_only and self.gem_view!="Pressing-Profil" else None,
             "Ablöse bis":self.gem_options.fee if self.gem_only and self.gem_view!="Pressing-Profil" else None},
            self.gem_view if self.gem_only else None)
        if active:self.leo_scouting=self.leo_scouting_view
        elif not getattr(self,"leo_scouting",None) or self.leo_scouting["src"]!=self.src:
            self.leo_scouting=None
        self.clear_tip()
        self.table.delete(*self.table.get_children())
        from ability_compass46 import from_raw,format_value
        visible={}
        if rows:
            ids=[int(row["n"]) for row in rows]
            marks=",".join("?" for _ in ids)
            for x in self.db.execute("select n,raw,position from players where src=? and n in ("+marks+")",(self.src,*ids)):
                index="gkindex" if roles.natural(x["position"])=={"gk"} else "index"
                v=from_raw(x["raw"],x["position"],(index,))[index]
                visible[x["n"]]=("TW " if index=="gkindex" else "")+format_value(v)
        for row in rows:
            if isinstance(row,dict):row["index46"]=visible.get(row["n"],"—")
            factor=5 if self.gem_only else 1
            fit=row.get("rolefit") if isinstance(row,dict) else (row["rolefit"] if "rolefit" in row.keys() else None)
            score=(f"{fit*factor:.1f}".replace(".",",")+("/100" if self.gem_only else "/20")) if fit is not None and (self.gem_only or any(self.role_filter[1:])) else "—"
            gem=f"{row['gemfit']*5:.1f}".replace(".",",") if self.gem_only else "—"
            tag="↗  " if self.gem_only and row.get("conversion") else ""
            perf=row.get("performance42") if isinstance(row,dict) else None
            proof=("Treffer" if perf["status"]=="passt" else "STOP" if perf["status"]=="ausgeschlossen" else "? Prüfen") if perf else "—"
            if perf and perf["status"]=="ausgeschlossen":tag="STOP  "+tag
            if perf and perf["status"]=="prüfen":tag="⚑  "+tag
            fixed=((("★  " if row["starred"] else "")+tag+row["name"]),display(row["club"]),display(row["position"]),display(row["age"]),valuation(row,self.base),display(row["ca"]),display(row["pa"]),score,proof,visible.get(row["n"],"-"),f"{row.get('ability_rank'):.0f}" if isinstance(row,dict) and row.get("ability_rank") is not None else "-",gem)
            cells=dict(zip((c[0] for c in self.base_cols),fixed))
            if isinstance(row,dict):
                cells.update(row.get("result47",{}).get("texts",{}))
                if nat:=row.get("nationality474"):cells["nation474"]=nat["label"]
                if ag:=row.get("age475"):cells["age475"]=f"{ag['index']:.2f} (n={ag['peers']})" if ag.get("index") is not None else "Pruefen"
                if yb:=(row.get("practice473") or {}).get("youth_basis"):
                    cells["youth474"]=f"{yb['score']:.1f} (TEST)" if yb.get("score") is not None else "Prüfen"
                if praxis:=row.get("practice473"):
                    pscore=praxis.get("performance_score"); pair=praxis.get("pair") or {}
                    cells.update(practice473=f"{pscore:.1f}" if pscore is not None else "Prüfen",
                        minutes473=str(int(praxis["minutes"])) if praxis.get("minutes") is not None else "-",
                        league473=(praxis.get("league") or {}).get("league","Liga offen")+
                            (" · Saison" if pscore is not None else " · Prüfen"),
                        pair473=f"{pair['score']:.1f} (TEST)" if pair else "-")
            self.table.insert("","end",iid=str(row["n"]),tags=("critical_stop",) if perf and perf["status"]=="ausgeschlossen" else ("critical_review",) if perf and perf["status"]=="prüfen" else ("zebra",) if row["n"]%2 else (),values=tuple(cells.get(c[0],"-") for c in self.cols))
        self.result_title.configure(text=f"{total:,} {'Gem-Kandidaten' if self.gem_only else 'Treffer'}  /  Seite {self.p+1}".replace(",","."))
        if self.gem_only:
            msg={"Rolle & Preis":"Rollenqualität, Preis und belegte Liga-Leistung",
                 "Torjäger":"Tore ohne Elfmeter, wenn belegbar",
                 "Vorlagengeber":"Chancenproduktion, Spielertyp und Systemfit",
                 "Innenverteidiger":"Absicherung, Luftduelle, Aufbau und Nebenmann",
                 "Außenverteidiger":"Links/rechts, Breite, invers und Kontersicherung",
                 "Pressing-Profil":"Druckaktionen, wenn belegbar · sonst Attributprofil"}.get(self.gem_view,"")
            if not hi and self.gem_options.fee is None:extra=(extra+" · " if extra else "")+"GEM Sport ohne Preisgewicht; kein Budgetlimit."
            self.status.set(extra or ("Gems · "+msg+(" · ↗ Umschüler" if any(self.role_filter) and self.take_conversion else "")+" · Marktwert ist keine Ablöse."))
        elif profiles_only:
            if order=="index":extra=(extra+" · " if extra else "")+"LEO-Index absteigend/aufsteigend über alle Treffer; TW und Feldspieler haben unterschiedliche Kategorien. Fehlende Werte zuletzt."
            self.status.set(extra or "LEO-Eigenprofile: Saisonwerte und Belege; kein GEM-Preisranking.")
        elif any(self.role_filter):
            p,ip,oop=self.role_filter
            tags=[roles.POSITIONS.get(p,"")]
            tags.extend(roles.label(roles.catalog()[(phase,k)]) for phase,k in (("ip",ip),("oop",oop)) if k)
            self.status.set("Rollenfilter aktiv: "+"  /  ".join(t for t in tags if t))
        else:
            self.status.set("Marktwertspalte fehlt oder enthält keine auswertbaren Werte." if self.cover.get("price",0)==0 and (lo or hi) else "Bereit · keine Datenübertragung")
        if rows:self.table.selection_set(str(rows[0]["n"]));self.table.focus(str(rows[0]["n"]));self.detail_player(rows[0]["n"])
        else:self.detail_player(None)
    def scouting_chat(self):
        if not WITH_AI:return
        import coach_studio,leo_ai
        def facts():
            return coach_studio.chat_data(self,transfer_first=True,focused=self.n,module="Scouting")
        leo_ai.open_chat(self,sys.modules[__name__],facts,prompts=(
            ("Favoriten vergleichen","Vergleiche die aktuellen Treffer für meine Taktik. Wen davon zuerst scouten und wieso?"),
            ("Ablöse einordnen","Welche Preise bei diesen Treffern sind belegt, welche nur geschätzt?")))
    def change_page(self,d):
        p=self.p+d
        if 0<=p and p*100<self.total:self.p=p;self.apply(False)
    def select(self,e=None):
        sel=self.table.selection()
        if sel and self.n!=int(sel[0]):self.detail_player(int(sel[0]))
    def detail_player(self,n):
        self.n=n
        for w in self.detail.winfo_children():w.destroy()
        p=self.detail
        lbl(p,"SPIELERPROFIL",8,TEAL,bold=True).pack(fill="x",padx=13,pady=(11,4))
        r=s.player(self.db,self.src,n) if n is not None else None
        self.profile_seed=(self.src,n,r) if r else None
        if not r:
            lbl(p,"Keine passenden Spieler",13,bold=True).pack(fill="x",padx=13,pady=(5,4))
            self.role_controls(p,None)
            return
        lbl(p,r["name"],17,bold=True,wraplength=276).pack(fill="x",padx=13)
        lbl(p," · ".join(display(r[k]) for k in ("club","position","age")),9,MUTED,wraplength=270).pack(fill="x",padx=13,pady=(2,8))
        btn(p,"Großes Spielerprofil ↗",lambda n=n,src=self.src:self.open_profile(n,src),True).pack(fill="x",padx=13,pady=(0,8))
        from scout_result47 import explanation
        match=self.gem_explain.get(n,{})
        why=explanation(match)
        if why:
            result=match["result47"]["texts"]
            badge=frm(p,EDGE);badge.pack(fill="x",padx=13,pady=(0,5))
            lbl(badge,"ROHINDEX "+result.get("match47","-")+" · VERGLEICH "+result.get("relative47","-")+" · Belege "+result.get("coverage47","-"),10,ACC,bold=True,wraplength=310,padx=8,pady=4).pack(fill="x")
            lbl(badge,why,9,INK,wraplength=310,padx=8,pady=4).pack(fill="x")
        metrics=frm(p,PANEL);metrics.pack(fill="x",padx=13)
        for title,val in (("CA",display(r["ca"])),("PA",display(r["pa"])),("SAVE-WERT" if self.base else "MARKTWERT",valuation(r,self.base))):
            m=frm(metrics,EDGE);m.pack(side="left",fill="both",expand=True,padx=(0,3))
            lbl(m,title,7,TEAL,bold=True,padx=5).pack(fill="x")
            lbl(m,val,9,bold=True,padx=5,wraplength=125).pack(fill="x",pady=(1,3))
        self.fee_card(p,r)
        if type(r["age"])==int and r["age"]<=20:
            from gem_age475 import for_player
            ag=for_player(self.root,self.db,self.src,r["tag"])
            val=ag.get("index")
            lbl(p,(f"ALTERS-GEM {val:.2f}/100 | {ag['position'].upper()}, {ag['age']} J., n={ag['peers']}" if val is not None else "ALTERS-GEM: keine geeignete Vergleichsgruppe"),9,ACC,wraplength=310,padx=12,pady=4).pack(fill="x")
        from ability_compass46 import summary,format_value,show as compass
        cap=summary(r["raw"],r["position"])
        lbl(p,"KOMPASS  ·  "+"  /  ".join(v["label"].replace("LEO-Feldspielerindex","Index").replace("LEO-Torwartindex","TW-Index")+": "+format_value(v) for v in cap.values()),8,ACC,wraplength=330,padx=12,pady=4).pack(fill="x")
        btn(p,"Attributkompass / Details",lambda:compass(self.r,r)).pack(fill="x",padx=13,pady=(0,4))
        def research_open():
            from gem_research46 import show
            show(self,r)
        btn(p,"FM27-Forschungsbelege",research_open).pack(fill="x",padx=13,pady=(4,0))
        notes=frm(p,PANEL);notes.pack(fill="x",padx=13,pady=(7,5))
        btn(notes,"Notiz / Merkliste",lambda:self.note(n,r["note"]),True).pack(side="left")
        if r["note"] is not None:btn(notes,"Entfernen",lambda:self.remove(n)).pack(side="right")
        if r["note"]:lbl(p,r["note"][:170],9,MUTED,wraplength=270).pack(fill="x",padx=13,pady=(0,5))
        g=self.gem_explain.get(n)
        if g:
            if "gemfit" in g:
                detail=frm(p,PANEL);detail.pack(fill="x",padx=13,pady=(4,0))
                btn(detail,"Warum ein Gem?",lambda:self.explain_gem(r,g),True).pack(side="left")
                lbl(detail,("LEO  %.1f/100"%(5*g["gemfit"])).replace(".",","),9,TEAL,bold=True).pack(side="right")
            if perf:=g.get("performance42"):
                from gem_play_ui42 import report
                heading="Leistungsbelege" if perf["status"]=="passt" else "⚑ Leistungsprofil prüfen"
                btn(p,heading,lambda:report(self.r,r["name"],perf,g.get("critical471"))).pack(fill="x",padx=13,pady=(4,0))
        self.role_controls(p,r)
        lbl(p,"Vorschau beim Drüberfahren · Profil per Klick",8,MUTED,wraplength=280).pack(fill="x",padx=13,pady=(4,9))
    def explain_gem(self,row,g):
        if g.get("advanced"):
            from gem_view import report
            return report(self.r,row,g["advanced"])
        w=tk.Toplevel(self.r,bg=BG);w.title("LEO  /  Gem-Begründung");w.geometry("720x470");w.transient(self.r)
        lbl(w,row["name"],20,bold=True).pack(fill="x",padx=18,pady=(12,3))
        lbl(w,"WARUM DIESER SPIELER?",9,TEAL,bold=True).pack(fill="x",padx=18,pady=(0,8))
        def local(v):return ("%.2f"%v).replace(".",",")
        texts=[
            "Qualität  "+local(g["quality"])+"/20  ·  "+roles.POSITIONS.get(g["pos"],g["pos"]),
            *[("Mit Ball" if phase=="ip" else "Ohne Ball")+": "+name+" · "+local(fit[0])+"/20 · "+f"{fit[1]} von {fit[2]} Kernattributen lesbar" for phase,name,fit in g["picks"]],
            "Preisvorteil  +"+local(g["bargain"])+" · Marktwert "+valuation(row,self.base)+" im Verhältnis zu deinem Budget.",
        ]
        switch=g.get("conversion")
        if switch:
            old=roles.POSITIONS[switch["from"]].split(" · ")[0]
            target=roles.POSITIONS[switch["to"]].split(" · ")[0]
            delta=switch["delta"]
            change=(("+" if delta>=0 else "")+local(delta)+" Attributfit gegenüber seiner besten vertrauten Position.")
            line="Ähnlicher Attributfit. Starken Fuß für die Rolle prüfen." if switch["side"] else change
            texts.append(f"Umschüler {old} → {target} · "+line)
            f=switch["familiarity"]
            texts.append((f"Position im Save: {f}/20" if f else "Positionswert nicht gelesen")+f" · −{local(switch['risk'])} für den Wechselaufwand. Leistungen in der alten Rolle sind kein Nachweis für die neue.")
        if g["signal"]:
            label,n,rate,mins,club=g["signal"]
            texts.append(f"Liga beim A-Team  ·  {n} {label} · {local(rate)} pro 90 in {mins} Minuten"+(" · "+club if club else ""))
            texts.append("Beobachtete Leistung  +"+local(g["output"])+" · Keine Liga-Niveaukorrektur.")
        elif not switch:
            texts.append("Kein Leistungsschub: Für diesen Fokus fehlen geeignete Ligadaten oder 450 belastbare Minuten.")
            if g["estimated_pressure"]:texts.append("Pressing-Profil nur aus Attributen; keine beobachteten Druckaktionen belegt.")
        if g["perf"]:
            p=g["perf"]
            texts.append("Liga beim A-Team, insgesamt: "+f"{p['minutes']} Min. · {display(p['goals'])} Tore · {display(p['assists'])} Vorlagen")
            if g["lens"]=="press" and p.get("pressures_completed") is not None and 0<=p["pressures_completed"]<=(p.get("pressures") or 0):
                texts.append(f"Druckaktionen laut Save: {p['pressures_completed']} abgeschlossen von {p['pressures']} versucht.")
        texts.append("CA und PA werden angezeigt, entscheiden aber nicht über den Gem-Rang.")
        for ix,t in enumerate(texts):lbl(w,t,10,INK,bg=PANEL,wraplength=665,padx=10,pady=5).pack(fill="x",padx=17,pady=(0,3))
    def full_attributes(self,r):
        if not r:return
        self.clear_tip()
        old=getattr(self,"profile_window",None)
        profile_key=(r["src"],r["n"])
        if old is not None and old.winfo_exists():
            if getattr(self,"profile_key",None)==profile_key:
                old.deiconify();old.lift()
                return old
            old.destroy()
        w=self.profile_window=tk.Toplevel(self.r,bg=BG)
        self.profile_key=profile_key
        from tk_lifetime import Lifetime
        life=Lifetime(w)
        w.withdraw()
        w.title("LEO  /  Spielerprofil  /  "+r["name"])
        w.bind("<Escape>",lambda _ : w.destroy())
        def clear_profile(event):
            if event.widget is w and self.profile_window is w:
                self.profile_window=None
                self.profile_key=None
        w.bind("<Destroy>",clear_profile,add="+")
        sw,sh=self.r.winfo_screenwidth(),self.r.winfo_screenheight()
        width,height=min(1620,sw-44),min(1050,sh-85)
        w.geometry(f"{width}x{height}+{max(0,(sw-width)//2)}+{max(0,(sh-height)//2)}")
        w.minsize(min(1020,width),min(610,height));w.transient(self.r)
        restored_geometry=None
        def resize_profile(_=None):
            nonlocal restored_geometry
            if sys.platform=="win32":
                try:
                    if w.state()=="zoomed":
                        w.state("normal")
                        return "break"
                    if restored_geometry is None:
                        w.state("zoomed")
                        if w.state()=="zoomed":
                            return "break"
                except tk.TclError:
                    pass
            if restored_geometry is None:
                restored_geometry=w.geometry()
                width=w.winfo_screenwidth()
                height=max(w.winfo_reqheight(),w.winfo_screenheight()-44)
                w.geometry(f"{width}x{height}+0+0")
            else:
                w.geometry(restored_geometry)
                restored_geometry=None
            return "break"
        w.bind("<F11>",resize_profile)
        head=frm(w,DEEP);head.pack(fill="x",padx=15,pady=(13,9))
        htext=frm(head,DEEP);htext.pack(side="left",fill="x",expand=True,padx=15,pady=(10,12))
        lbl(htext,"SPIELERPROFIL   /   FOOTBALL MANAGER 27",8,ACC,bold=True).pack(fill="x")
        name_line=frm(htext,DEEP);name_line.pack(fill="x")
        copy_timer=None
        def copy_player_name():
            nonlocal copy_timer
            self.r.clipboard_clear()
            self.r.clipboard_append(r["name"])
            self.r.update_idletasks()
            copy_button.configure(text="Kopiert ✓")
            life.cancel(copy_timer)
            copy_timer=life.after(1500,lambda:copy_button.configure(text="Name kopieren"))
        copy_button=btn(name_line,"Name kopieren",copy_player_name)
        copy_button.pack(side="right",padx=(8,0),pady=2)
        from ability_compass46 import show as compass
        btn(name_line,"Attributkompass",lambda:compass(w,r),True).pack(side="right",padx=(8,0),pady=2)
        btn(name_line,"Maximieren / Normal",resize_profile).pack(side="right",padx=(8,0),pady=2)
        if type(r["age"])==int and r["age"]<=20:
            from gem_age475 import for_player
            ag=for_player(self.root,self.db,r["src"],r["tag"])
            if ag.get("index") is not None:lbl(name_line,f"Alters-GEM {ag['index']:.2f} (n={ag['peers']})",10,ACC,padx=10).pack(side="right")
        lbl(name_line,r["name"],24,FACE,bold=True).pack(side="left",fill="x",expand=True)
        pos=roles.natural(r["position"])
        known=[name.split(" · ")[0] for k,name in roles.POSITIONS.items() if k in pos]
        identity_line=" · ".join([display(r["club"]),(" / ".join(known) or display(r["position"])),
                                 (str(r["age"])+" Jahre") if r["age"] else "Alter nicht lesbar"])
        identity_label=lbl(htext,identity_line,11,MUTED,wraplength=910)
        identity_label.pack(fill="x")
        for t,val in reversed([("CA",display(r["ca"])),("PA",display(r["pa"])),("SAVE-WERT" if self.base else "MARKTWERT",valuation(r,self.base))]):
            block=frm(head,EDGE);block.pack(side="right",fill="y",padx=(0,8),pady=11,ipadx=9)
            lbl(block,t,8,ACC,bold=True).pack(fill="x",pady=(7,0))
            lbl(block,val,15,FACE,bold=True).pack(fill="x")
        def scroll_zone(side,padding,wide=0):
            outer=frm(w,PANEL,**({"width":wide} if wide else {}))
            outer.pack(side=side,fill="y" if wide else "both",expand=not wide,padx=padding,pady=(0,10))
            if wide:outer.pack_propagate(False)
            c=tk.Canvas(outer,bg=PANEL,highlightthickness=0,bd=0,width=wide or 515)
            scroll=ttk.Scrollbar(outer,orient="vertical",command=c.yview)
            c.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right",fill="y")
            c.pack(side="left",fill="both",expand=True)
            pane=frm(c,PANEL)
            item=c.create_window(0,0,anchor="nw",window=pane)
            # Geometry callbacks must not continuously reconfigure one another.
            # Coalesce scrollbar updates and skip unchanged item dimensions.
            queued=None
            applied_width=None
            applied_bounds=None
            def resize_canvas(e):
                nonlocal applied_width
                if e.width>1 and e.width!=applied_width:
                    applied_width=e.width
                    c.itemconfigure(item,width=e.width)
            def refresh_bounds():
                nonlocal queued,applied_bounds
                queued=None
                if not c.winfo_exists():return
                bounds=c.bbox(item)
                if bounds and bounds!=applied_bounds:
                    applied_bounds=bounds
                    c.configure(scrollregion=bounds)
            def resized_pane(_=None):
                nonlocal queued
                if queued is None:queued=c.after_idle(refresh_bounds)
            def cancel_bounds(e):
                if e.widget is c and queued is not None:c.after_cancel(queued)
            c.bind("<Configure>",resize_canvas)
            pane.bind("<Configure>",resized_pane)
            c.bind("<Destroy>",cancel_bounds,add="+")
            def wheel(e):
                under=w.winfo_containing(e.x_root,e.y_root)
                while under is not None and under is not outer:
                    under=getattr(under,"master",None)
                if under is outer:
                    c.yview_scroll(-1 if e.delta>0 or e.num==4 else 1,"units")
                    return "break"
            for evt in ("<MouseWheel>","<Button-4>","<Button-5>"):w.bind(evt,wheel,add="+")
            return pane
        right=scroll_zone("right",(0,15),min(405,max(338,width//4)))
        fee_frame=frm(right,PANEL);fee_frame.pack(fill="x",padx=13,pady=(5,2))
        lbl(fee_frame,"Ablösehinweise werden gelesen …",8,MUTED).pack(fill="x")
        self.role_controls(right,r)
        recommendations=frm(right,PANEL);recommendations.pack(fill="x")
        placeholder=lbl(recommendations,"Rollenvorschläge werden berechnet …",8,MUTED,padx=12,pady=4)
        placeholder.pack(fill="x")
        data=pr.extra_cells(r["raw"])
        if data:
            lbl(right,"ZUR PERSON & ZUM VERTRAG",8,TEAL,bold=True).pack(fill="x",padx=13,pady=(8,3))
            for label,v in data:
                l=frm(right,PANEL);l.pack(fill="x",padx=13,pady=2)
                lbl(l,label,9,MUTED).pack(side="left")
                lbl(l,str(v),9,bold=True).pack(side="right")
        body=scroll_zone("left",(15,8))
        attrs=roles.attributes(r["raw"])
        primary=("Torwart" if "gk" in pos else "Technik","Mental","Physis")
        wrap=max(95,min(215,(width-min(405,max(338,width//4))-90)//3-45))
        def attribute_box(parent,group,keys,compact=False):
            p=frm(parent,PANEL);p.pack(side="left",fill="both",expand=True,padx=(0,6))
            lbl(p,group.upper(),11,TEAL,padx=11,pady=7,bold=True,bg=EDGE).pack(fill="x")
            for idx,(code,label) in enumerate(keys):
                v=attrs.get(roles.key(code))
                l=frm(p,PANEL if idx%2 else DEEP);l.pack(fill="x")
                lbl(l,display(v),12,z.POSITIVE if v and v>=15 else INK if v else MUTED,bold=True,padx=10).pack(side="right")
                caption=lbl(l,label,10 if compact else 11,INK,padx=9,pady=4,wraplength=wrap)
                caption.pack(side="left",fill="x",expand=True)
            return p
        columns=frm(body);columns.pack(fill="x")
        for k in primary:
            attribute_box(columns,k,pr.GROUPS[k])
        tabs=frm(body);tabs.pack(fill="x",pady=(9,4))
        extra=frm(body);extra.pack(fill="x")
        def extra_group(key):
            for child in extra.winfo_children():child.destroy()
            a=pr.GROUPS[key]
            mid=(len(a)+2)//3
            for i in range(0,len(a),max(1,mid)):attribute_box(extra,key if i==0 else " ",a[i:i+mid],True)
        btn(tabs,"Versteckte Werte",lambda:extra_group("Versteckt")).pack(side="left",padx=(0,5))
        other="Technik" if primary[0]=="Torwart" else "Torwart"
        btn(tabs,other,lambda:extra_group(other)).pack(side="left")
        if r["src"]==self.src and (entry:=self.gem_explain.get(r["n"])) and entry.get("advanced"):
            from gem_view import report
            btn(tabs,"Warum ein Gem?",lambda:report(w,r,entry["advanced"]),True).pack(side="left",padx=6)
        extra_group("Versteckt")
        lbl(body,"—  Nicht im Spielstand lesbar. Keine Schätzung.",8,MUTED).pack(fill="x",pady=(5,2))
        w.deiconify()
        w.lift()
        payload=dict(r)
        output=queue.Queue(maxsize=1)
        db_path=(self.root/"Scouting.sqlite").resolve().as_uri()+"?mode=ro"
        cancelled=life.cancelled
        def enrich():
            if cancelled.is_set():return
            meta=None;rows=None;result=None
            try:
                with closing(sqlite3.connect(db_path,uri=True,timeout=.6)) as db:
                    db.row_factory=sqlite3.Row
                    raw=db.execute("select stats from sources where id=?",(payload["src"],)).fetchone()
                    meta=json.loads(raw[0]) if raw else {}
                    rows=fees.evidence(db,payload["src"],payload["tag"])
            except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                pass
            if cancelled.is_set():return
            try:result=lr.recommend(payload["raw"],payload["position"])
            except (ValueError,TypeError,KeyError):
                pass
            if not cancelled.is_set():output.put((meta,rows,result))
        def receive():
            if not w.winfo_exists() or self.profile_window is not w:return
            try:meta,rows,result=output.get_nowait()
            except queue.Empty:
                life.after(40,receive);return
            if isinstance(meta,dict):
                badge=source_status.labels(meta.get("date"))[0] if meta.get("kind")=="fm27" else "Importierter Stand"
                identity_label.configure(text=identity_line+" · "+badge)
            self.paint_fee(fee_frame,payload,rows=rows if rows is not None else [])
            if result is None:
                placeholder.configure(text="Rollenvorschläge momentan nicht verfügbar.")
            else:
                placeholder.destroy()
                self.leo_recommendation(recommendations,payload,result=result)
        threading.Thread(target=enrich,daemon=True,name="LEO profile supplement").start()
        life.after(20,receive)
        return w
    def leo_recommendation(self,p,r,result=None):
        best,alt=result if result is not None else lr.recommend(r["raw"],r["position"])
        pane=frm(p,EDGE);pane.pack(fill="x",padx=13,pady=8)
        lbl(pane,"LEOS ROLLENVORSCHLAG",8,TEAL,bold=True,padx=8,pady=4).pack(fill="x")
        def lines(rec,label):
            place=roles.POSITIONS[rec["pos"]]
            lbl(pane,label+" · "+place.split(" · ")[0],9,INK,bold=True,padx=8,pady=2).pack(fill="x")
            for phase,name in rec["roles"]:
                lbl(pane,("MB: " if phase=="ip" else "OB: ")+name,8,MUTED,padx=8,wraplength=270).pack(fill="x")
        if not best:
            lbl(pane,"Zu wenig lesbare Rollenattribute für einen Vorschlag.",8,MUTED,padx=8,pady=4,wraplength=270).pack(fill="x");return
        lines(best,"Vertraute Position")
        if not alt:
            lbl(pane,"Keine andere Feldposition passt klar besser.",8,MUTED,padx=8,pady=5,wraplength=270).pack(fill="x");return
        lines(alt,"Seitenwechsel testen" if alt["kind"]=="side" else "Umschulung testen")
        label=" / ".join(f"{n} {v}" for v,n in alt["strengths"])
        lbl(pane,label,8,MUTED,padx=8,wraplength=270).pack(fill="x")
        score=("Ähnlicher Attributfit, Fuß prüfen" if alt["kind"]=="side" else "+"+("%.1f"%alt["delta"]).replace(".",",")+" Attributfit")
        f=("Positionswert "+str(alt["rating"])+"/20" if alt["rating"] else "Positionswert noch nicht gelesen")
        lbl(pane,score+" · "+f,8,TEAL,bold=True,padx=8,pady=5,wraplength=270).pack(fill="x")
        if alt["alternatives"]:
            opts=[]
            for x in alt["alternatives"]:
                ab=roles.POSITIONS[x["pos"]].split(" · ")[0]
                opts.append(ab+(" · Seitenwechsel" if x["kind"]=="side" else (" +%.1f"%x["delta"]).replace(".",",")))
            lbl(pane,"Weitere Tests: "+"  /  ".join(opts),8,MUTED,padx=8,pady=3,wraplength=270).pack(fill="x")
    def role_controls(self,parent,player):
        panel=frm(parent,EDGE);panel.pack(fill="x",padx=13,pady=(7,2))
        box=frm(panel,EDGE);box.pack(fill="x",padx=8,pady=7)
        lbl(box,"SPIELER-ROLLENVERGLEICH",8,TEAL,bold=True).pack(fill="x",pady=(0,4))
        used,ip,oop=self.role_draft
        posvar=tk.StringVar(value=roles.POSITIONS.get(used,roles.ALL_POS))
        reverse={v:k for k,v in roles.POSITIONS.items()}
        rolevars=[tk.StringVar(),tk.StringVar()]
        combo=[]
        def one(title,var,choices):
            line=frm(box,EDGE);line.pack(fill="x",pady=2)
            lbl(line,title,8,TEAL,width=9).pack(side="left")
            c=ttk.Combobox(line,textvariable=var,values=choices,state="readonly",width=24,font=(FONT,9))
            c.pack(side="left",fill="x",expand=True);return c
        posbox=one("Position",posvar,[roles.ALL_POS,*roles.POSITIONS.values()])
        for title,var in zip(("Mit Ball","Ohne Ball"),rolevars):
            combo.append(one(title,var,[]))
        text=tk.StringVar()
        lbl(box,textvariable=text,size=8,color=MUTED,wraplength=275).pack(fill="x",pady=(4,4))
        buttons=frm(box,EDGE);buttons.pack(fill="x")
        def update(rebuild=False):
            pos=reverse.get(posvar.get(),"")
            allowed=[roles.choices(p,pos) for p in ("ip","oop")]
            if rebuild:
                for i,(a,k) in enumerate(zip(allowed,self.role_draft[1:])):
                    combo[i].configure(values=[roles.NO_ROLE,*a])
                    rolevars[i].set(next((n for n,x in a.items() if x==k),roles.NO_ROLE))
            selected=[a.get(v.get(),"") for a,v in zip(allowed,rolevars)]
            self.role_draft=(pos,*selected)
            info=[]
            if player:
                n=roles.natural(player["position"])
                if pos:info.append("Position im Save hinterlegt" if pos in n else "Position nicht als natürlich belegt")
                if any(selected):
                    attrs=roles.attributes(player["raw"])
                    for title,p,k in zip(("MB","OB"),("ip","oop"),selected):
                        if not k:continue
                        val=roles.fit(attrs,p,k)
                        info.append(f"{title} {val:.1f}/20".replace(".",",") if val is not None else f"{title}: Attribute fehlen")
                if info and any(selected):info.append("LEO-Attributfit")
            text.set("  ·  ".join(info) or "Prüfen oder auf die Trefferliste anwenden.")
        def use():
            self.role_filter=self.role_draft
            if self.pname=="Scouting" and hasattr(self,"scout_filter_sync"):self.scout_filter_sync()
            if any(self.role_filter[1:]) and not self.gem_only:self.head_sort=("fit",True)
            elif self.head_sort[0]=="fit":self.head_sort=("pa",True)
            self.p=0
            if self.pname!="Scouting":self.show("Scouting")
            else:self.apply(False)
        def reset():
            self.role_filter=self.role_draft=("", "", "")
            if self.pname=="Scouting" and hasattr(self,"scout_filter_sync"):self.scout_filter_sync()
            if self.head_sort[0]=="fit":self.head_sort=("pa",True)
            self.p=0
            if self.pname!="Scouting":self.show("Scouting")
            else:self.apply(False)
        posbox.bind("<<ComboboxSelected>>",lambda _:update(True))
        for c in combo:c.bind("<<ComboboxSelected>>",lambda _:update())
        btn(buttons,"Auf Suchfilter anwenden",use,True).pack(side="left")
        btn(buttons,"Löschen",reset).pack(side="right")
        update(True)
    def persist_selection(self,n):
        self.apply(False)
        if self.table.exists(str(n)):self.table.selection_set(str(n));self.table.see(str(n));self.detail_player(n)
    def note(self,n,old):
        src=self.src
        t=simpledialog.askstring("Merkliste","Notiz (optional):",initialvalue=old or "",parent=self.r)
        if t is not None and src==self.src:
            s.remember(self.db,src,n,t)
            self.log_watch(n,True,t)
            self.sync_gem_watch(n,True)
            self.persist_selection(n)
    def sync_gem_watch(self,n,star):
        if self.gem_cache:
            key,rows,note=self.gem_cache
            if key[5]:self.gem_cache=None
            else:
                for q in rows:
                    if q["n"]==n:q["starred"]=star;break
    def log_watch(self,n,marked,note=""):
        import career_bus as bus
        r=s.player(self.db,self.src,n)
        if r is not None:
            warning=bus.log(self,"Scouting","Merkliste",r["tag"] or n,"Lokale Merkliste",
                    r["name"]+(" gemerkt" if marked else " entfernt"),
                    {"Spielername":r["name"],"Status":"Gemerkt" if marked else "Entfernt","Notiz":note[:1200]})
            if warning:self.status.set(warning)
    def remove(self,n):
        s.forget(self.db,self.src,n)
        self.log_watch(n,False)
        self.sync_gem_watch(n,False)
        if self.p>0:self.p=0
        self.apply(False)
    def diagnose(self):
        w=tk.Toplevel(self.r,bg=BG);w.title("LEO · Daten-Diagnose");w.geometry("720x470")
        w.transient(self.r)
        lines=[f"LEO FM27 / Scouting {s.VERSION}",f"Build: {self.cover.get('build','nicht bekannt')} · Datum: {self.cover.get('date','nicht bekannt')}",f"Import: {self.cover.get('rows',0)} Zeilen, {self.cover.get('bad_rows',0)} übersprungen",
               f"Wert: {self.cover.get('price',0)} · CA: {self.cover.get('ca',0)} · PA: {self.cover.get('pa',0)}",
               "Warnungen beim Lesen: "+str(self.cover.get("warning_count",0)),
               "Letzter Leseversuch: "+("fehlgeschlagen" if self.fail_note else "kein Fehler gemeldet"),
               "Keine Spielerlisten, Dateinamen oder Pfade enthalten."]
        value="\n".join(lines)
        lbl(w,"Diagnose für den Chat",17,bold=True).pack(fill="x",padx=16,pady=(14,7))
        t=tk.Text(w,wrap="word",bg=PANEL,fg=INK,font=(FONT,10),relief="flat",padx=10,pady=8)
        t.pack(fill="both",expand=True,padx=16,pady=(0,8));t.insert("1.0",value);t.configure(state="disabled")
        def cp():self.r.clipboard_clear();self.r.clipboard_append(value);b.configure(text="Kopiert")
        b=btn(w,"Diagnose kopieren",cp,True);b.pack(side="right",padx=16,pady=(0,12))
def launch():
    if "--smoke" in sys.argv and not WITH_AI:
        from no_ai_smoke import run
        return run(Path(sys.argv[1]))
    dlg=tk.Tk()
    if len(sys.argv)>1:root=Path(sys.argv[1])
    else:root=Path.home()/".leo-fm27-neu"
    try:Desk(dlg,root)
    except OSError as e:messagebox.showerror("LEO startet nicht",str(e),parent=dlg);dlg.destroy();return
    dlg.mainloop()
if __name__=="__main__":launch()





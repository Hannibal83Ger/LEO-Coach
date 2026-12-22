"""Separate hub for independently scoped first-team, reserves and youth plans."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import queue,threading
import training_center as core
import training_teams as model
import training_center_view
from classic_data41 import context,training_scope

def open_hub(d,u):
    top=tk.Toplevel(d.r,bg=u.BG);top.title("LEO 3.0 / Training für alle Mannschaften");top.geometry("1580x900");top.minsize(1000,620)
    top.bind("<Escape>",lambda _:top.destroy())
    tkvar=tk.StringVar(master=top,value="Lese die FM27-Mannschaften und den gespeicherten Stand …")
    u.lbl(top,"TRAINING CENTER  /  MANNSCHAFTEN",15,u.TEAL,bold=True,padx=10,pady=8).pack(fill="x")
    u.lbl(top,textvariable=tkvar,wraplength=1050,padx=10,pady=5).pack(side="bottom",fill="x")
    if context(d) is None:
        tkvar.set("Kein verfolgter FM27-Spielstand.");return top
    parent=u.frm(top);parent.pack(fill="both",expand=True,padx=7,pady=5)
    results=queue.Queue();path=d.track;start_src=d.src
    def load():
        try:
            from save_source import sig
            stamp=sig(path);docs=model.read_teams(path)
            if sig(path)!=stamp:raise ValueError("Spielstand wurde beim Lesen verändert.")
            results.put((docs,None))
        except (OSError,ValueError,TypeError,RuntimeError) as e:
            results.put((None,str(e)[:190]))
        except Exception as e:
            results.put((None,type(e).__name__))
    threading.Thread(target=load,name="LEO FM27 training squads",daemon=True).start()
    context={"panels":{}}
    def poll():
        if not top.winfo_exists():return
        if d.src!=start_src or d.track!=path:
            tkvar.set("Spielstand geändert; bitte das Mannschaftsfenster erneut öffnen.");return
        try:docs,error=results.get_nowait()
        except queue.Empty:top.after(350,poll);return
        if error:tkvar.set(error);return
        display(d,u,top,parent,tkvar,docs,context)
    top.after(150,poll)
    return top

def display(d,u,top,parent,notice,docs,ctx):
    nav=ttk.Notebook(parent);nav.pack(fill="both",expand=True)
    by={}
    for uid,data in sorted(docs.items(),key=lambda x:x[1]["team_slot"]):
        pane=u.frm(nav,u.PANEL);nav.add(pane,text=data["team_name"]);by[str(pane)]=(uid,data,pane)
        core.store(d.db,training_scope(d,uid),"fm_save",data)
    def select(*_):
        tab=nav.select()
        if not tab or tab in ctx["panels"]:return
        uid,data,pane=by[tab]
        ctx["panels"][tab]=team(d,u,pane,data)
    nav.bind("<<NotebookTabChanged>>",select);select()
    notice.set(f"{len(docs)} Mannschaften. Unbestätigte U18-/U21-Zuordnungen bleiben Team-IDs; ein Trainingsziel kannst du pro Team wählen.")
    return nav

def team(d,u,pane,data):
    track=d.track;revision=d.src
    controls=u.frm(pane,u.DEEP);controls.pack(fill="x",pady=4)
    content=u.frm(pane);content.pack(fill="both",expand=True)
    plan=training_center_view.Planner(d,u,parent=content,fixed=data)
    team_id=data["team_id"]
    k=training_scope(d,team_id)
    cfg=core.recent(d.db,k,"profile")
    profiles=("Erste Mannschaft / ausgewogen","Zweite Mannschaft / Taktikverständnis","Jugend / Entwicklung")
    profile=tk.StringVar(master=pane,value=cfg[0]["name"] if cfg else profiles[0] if data["team_slot"]==0 else "Profil auswählen")
    box=ttk.Combobox(controls,textvariable=profile,values=profiles,state="readonly",width=36)
    box.pack(side="left",padx=5)
    box.bind("<<ComboboxSelected>>",lambda _:core.store(d.db,k,"profile",{"name":profile.get()}))
    def suggest():
        if d.src!=revision or d.track!=track:
            plan.hint.set("Save gewechselt. Mannschaftsfenster neu öffnen.");return
        if profile.get() not in profiles:plan.hint.set("Bitte zuerst Zweite oder Jugendprofil wählen.");return
        import analysis_data
        try:reports=analysis_data.cache(d.db,d.src,str(team_id)) or analysis_data.cache(d.db,d.src,team_id)
        except Exception:reports=None
        if profile.get()==profiles[1]:
            focus="Taktische Vertrautheit";note="Vereinsvorgabe Zweite: taktische Vertrautheit zuerst (Mit Ball / Pressingfalle als Testkandidaten)."
        elif profile.get()==profiles[2]:
            focus="Entwicklung";note="Vereinsvorgabe Jugend: Spielerentwicklung zuerst, Pflichtregeneration bleibt."
        else:focus,note=model.automatic_focus(reports,team_id)
        pattern,why=model.recommend_week(data,plan.week,focus,profile.get()==profiles[2])
        if not pattern:plan.hint.set(why);return
        if not messagebox.askyesno("LEO / Trainingsvorschlag",note+"\n\n"+why+"\n\nVorschlag in den lokalen Entwurf übernehmen? Vorhandene belegte Spiel- und Reisezeiten bleiben gesperrt.",parent=pane):return
        try:plan.plan.apply_block(core.slot(plan.week,0),pattern);plan.draw();plan.hint.set(note+"  "+why)
        except ValueError as e:plan.hint.set(str(e))
    def player_view():
        p=tk.Toplevel(pane,bg=u.BG);p.title("LEO / Individualtraining · lokale Vorschläge");p.geometry("1000x575")
        u.lbl(p,"Individualtraining aus bestätigten FM27-Profilen",14,u.TEAL,bold=True,padx=10,pady=7).pack(fill="x")
        cols=("name","age","focus","intensity")
        table=ttk.Treeview(p,columns=cols,show="headings",height=12,selectmode="browse")
        for a,b,w in (("name","Spieler",225),("age","Alter",65),("focus","Trainingsidee (LEO)",305),("intensity","Intensität im Save",145)):
            table.heading(a,text=b);table.column(a,width=w)
        sc=ttk.Scrollbar(p,orient="vertical",command=table.yview);sc.pack(side="right",fill="y");table.configure(yscrollcommand=sc.set)
        table.pack(fill="both",expand=True,padx=10,pady=5)
        extra=tk.StringVar(master=p)
        u.lbl(p,textvariable=extra,wraplength=930,padx=10,pady=6).pack(fill="x")
        selected={}
        for player in data["players"]:
            focus=model.personal(player);key=str(player["uid"])
            if key in selected:continue
            selected[key]=(player,focus)
            table.insert("","end",iid=key,values=(player["name"],player.get("age") or "–",focus.get("focus") or "Nicht belegt",focus.get("intensity") or "Nicht belegt"))
        def message(*_):
            selection=table.selection()
            if selection:
                x,y=selected[selection[0]];extra.set(y["rationale"]+"\n"+", ".join(f"{a.replace('_',' ')} {b}" for a,b in (y.get("attributes") or {}).items()))
            else:extra.set("Keine profilorientierte Trainingsidee ohne bestätigte Spielerwerte.")
        def store():
            sel=table.selection()
            if sel and d.src==revision and d.track==track:
                x,y=selected[sel[0]]
                if y.get("focus"):
                    core.store(d.db,k,"individual_proposal",{"player_uid":x["uid"],"name":x["name"],"focus":y["focus"],"attributes":y["attributes"],"source_date":data["date"]})
                    extra.set("Vorschlag lokal hinterlegt. Kein Individualtraining in FM geändert.")
        table.bind("<<TreeviewSelect>>",message);message()
        u.btn(p,"Vorschlag lokal merken",store).pack(anchor="e",padx=10,pady=5)
    u.btn(controls,"Woche vorschlagen",suggest,True).pack(side="left",padx=5)
    u.btn(controls,"Individualtraining",player_view).pack(side="left",padx=5)
    u.btn(controls,"FM-Originalvorlagen",lambda:originals(d,u,pane)).pack(side="left",padx=5)
    return plan

def originals(d,u,parent):
    p=tk.Toplevel(parent,bg=u.BG);p.title("LEO / Originale FM27-Trainingsvorlagen");p.geometry("730x480")
    u.lbl(p,"Unveränderte Community-Vorlage bereitstellen",15,u.TEAL,bold=True,padx=10,pady=7).pack(fill="x")
    vals=model.templates();cb=ttk.Combobox(p,values=vals,state="readonly",width=65);cb.pack(fill="x",padx=10,pady=6)
    if vals:cb.current(0)
    status=tk.StringVar(master=p,value="Dies ist kein Export deiner bearbeiteten Woche. Laden in FM über Training → Wochenplan → Benutzerdefinierte Pläne → Laden.")
    u.lbl(p,textvariable=status,wraplength=680,padx=10,pady=6).pack(fill="x")
    u.lbl(p,"Quelle: Jamie Bolden · FM27 Originalvorlagen. Kein Nachweis einer Wachstumssteigerung auf deinem Build.",size=9,color=u.MUTED,padx=10,pady=5).pack(fill="x")
    def write():
        if not cb.get():return
        root=filedialog.askdirectory(parent=p,title="FM27-Benutzerordner für Originalvorlage auswählen")
        if not root:return
        try:
            path,new=model.stage_original(cb.get(),root)
            status.set(f"{'Bereitgestellt' if new else 'Schon identisch vorhanden'}: {path.name}. In FM über den Trainingsplan-Dialog laden. Kein Spielstand geändert.")
        except (OSError,ValueError) as e:status.set(str(e))
    u.btn(p,"Originalvorlage im FM27-Ordner bereitstellen",write,True).pack(anchor="w",padx=10,pady=9)


"""Three independent, phase-aware filters for the transfer studio."""
import tkinter as tk
from tkinter import ttk
import role_panel as roles
from gem_play42 import P,D,C,A

NO_FM="Alle FM-Rollen"
NO_PROFILE="Eigenprofil auswählen …"

def role_options(pos):
    return {f"{'MB' if phase=='ip' else 'OB'} · {name}":(phase,key)
            for phase in ("ip","oop") for name,key in roles.choices(phase,pos).items()}

def profile_options(pos):
    return {f"{P[k].group} · {P[k].title}":k
            for k in sorted(P,key=lambda k:((D,C,A).index(P[k].group),P[k].title.casefold()))
            if not pos or pos in P[k].positions}

def set_position(pick,profiles,pos):
    allowed=set(role_options(pos).values())
    oldpos,ip,oop=pick
    kept=tuple((key,req) for key,req in profiles if not pos or pos in P[key].positions)
    return (pos,ip if ("ip",ip) in allowed else "",oop if ("oop",oop) in allowed else ""),kept

def set_role(pick,value):
    pos,_,_=pick
    if not value:return pos,"",""
    phase,key=value
    if (phase,key) not in role_options(pos).values():raise ValueError("Rolle passt nicht zur Position")
    return pos,key if phase=="ip" else "",key if phase=="oop" else ""

def mount(app,parent):
    from desk import BG,PANEL,INK,MUTED,ACC,EDGE,FONT,TEAL,frm,lbl,btn
    shell=frm(parent,PANEL);shell.pack(fill="x",padx=10,pady=(4,9))
    label=frm(shell,PANEL);label.pack(fill="x",pady=(0,5))
    lbl(label,"01  /  SUCHPROFIL DEFINIEREN",9,TEAL,bold=True).pack(side="left")
    lbl(label,"Position, FM-Rolle und LEO-Leistung sind unabhängig.",9,MUTED).pack(side="right")
    row=frm(shell,PANEL);row.pack(fill="x")
    for i,weight in enumerate((2,3,4)):row.grid_columnconfigure(i,weight=weight,uniform="scout46")
    style=ttk.Style(app.r)
    style.configure("Scout46.TCombobox",fieldbackground=BG,foreground=INK,background=EDGE,arrowcolor=ACC,padding=7,font=(FONT,11))
    style.map("Scout46.TCombobox",fieldbackground=[("readonly",BG)],foreground=[("readonly",INK)],selectbackground=[("readonly",BG)])
    def card(i,title,subtitle):
        c=frm(row,EDGE);c.grid(row=0,column=i,sticky="nsew",padx=(0,8 if i<2 else 0))
        lbl(c,title,11,ACC,bold=True,padx=10,pady=4).pack(fill="x")
        lbl(c,subtitle,8,MUTED,padx=10).pack(fill="x")
        return c
    a=card(0,"POSITION","Natürliche Position im Save")
    b=card(1,"FM-ROLLE","Mit Ball (MB) oder ohne Ball (OB)")
    c=card(2,"LEO-EIGENPROFILE","Muss/Bonus auswählen, danach Profil hinzufügen")
    pv=tk.StringVar();rv=tk.StringVar();ev=tk.StringVar(value=NO_PROFILE)
    pbox=ttk.Combobox(a,textvariable=pv,state="readonly",style="Scout46.TCombobox",values=[roles.ALL_POS,*roles.POSITIONS.values()])
    pbox.pack(fill="x",padx=10,pady=(6,9))
    rbox=ttk.Combobox(b,textvariable=rv,state="readonly",style="Scout46.TCombobox");rbox.pack(fill="x",padx=10,pady=(6,9))
    part=frm(c,EDGE);part.pack(fill="x",padx=10,pady=(6,9))
    ebox=ttk.Combobox(part,textvariable=ev,state="readonly",style="Scout46.TCombobox");ebox.pack(side="left",expand=True,fill="x",padx=(0,5))
    requirement=tk.StringVar(value="Muss")
    ttk.Combobox(part,textvariable=requirement,state="readonly",width=7,values=("Muss","Bonus")).pack(side="left",padx=(0,5))
    chip=frm(shell,PANEL);chip.pack(fill="x",pady=(6,0))
    foot=frm(shell,PANEL);foot.pack(fill="x",pady=(5,0))
    side=tk.StringVar();zone=tk.StringVar()
    for title,var in (("Positionsseite",side),("Halbraum",zone)):
        lbl(foot,title,8,TEAL,bold=True).pack(side="left",padx=(0,5))
        cb=ttk.Combobox(foot,textvariable=var,state="readonly",width=12,values=("Egal","Links","Rechts","Beidseitig"));cb.pack(side="left",padx=(0,12))
        cb.bind("<<ComboboxSelected>>",lambda _:update_side())
    # Independent attribute filters, in addition to observed seasonal profiles.
    from ability_compass46 import ORDER,NAMES
    ability=frm(shell,EDGE);ability.pack(fill="x",pady=(7,0))
    lbl(ability,"04  /  ATTRIBUTKOMPASS",9,ACC,bold=True,padx=10,pady=4).pack(side="left")
    av=tk.StringVar(value="Kompass wählen …");mv=tk.StringVar(value="70")
    options={NAMES[k]:k for k in ORDER}
    ttk.Combobox(ability,textvariable=av,values=list(options),state="readonly",width=27,style="Scout46.TCombobox").pack(side="left",padx=5)
    lbl(ability,"mind. /100",8,MUTED,padx=5).pack(side="left")
    ttk.Combobox(ability,textvariable=mv,values=tuple(range(0,101,5)),width=5).pack(side="left",padx=5)
    achip=frm(shell,PANEL);achip.pack(fill="x",pady=(3,0))
    def ability_sync():
        for obj in achip.winfo_children():obj.destroy()
        for i,(k,v) in enumerate(getattr(app,"ability_filter46",())):
            t=frm(achip,EDGE);t.grid(row=i//5,column=i%5,padx=(0,5),pady=2,sticky="w")
            lbl(t,NAMES[k]+f" ≥ {v:g}",9,ACC,padx=7,pady=3).pack(side="left")
            btn(t,"×",lambda k=k:ability_remove(k)).pack(side="left",padx=2)
    def ability_add(rerun=True):
        try:
            n=float(mv.get().replace(",","."))
            if not 0<=n<=100:raise ValueError()
        except ValueError:
            app.status.set("Mindestwert 0 bis 100 eingeben.");return False
        key=options.get(av.get())
        if key:
            current=dict(getattr(app,"ability_filter46",()));current[key]=n
            app.ability_filter46=tuple(sorted(current.items()));ability_sync();av.set("Kompass wählen …")
            if rerun:app.p=0;app.head_sort=("match47",True);app.apply(False)
        return True
    app.commit_ability_filter46=lambda:ability_add(False) if av.get() in options else True
    def ability_remove(key):
        current=dict(getattr(app,"ability_filter46",()));current.pop(key,None)
        app.ability_filter46=tuple(sorted(current.items()));ability_sync();app.p=0;app.apply(False)
    def ability_clear():
        app.ability_filter46=();ability_sync();av.set("Kompass wählen …");app.p=0;app.apply(False)
    btn(ability,"+ Filter",ability_add,True).pack(side="left",padx=5)
    btn(ability,"Kompass löschen",ability_clear).pack(side="right",padx=5)
    lbl(ability,"Aktive Filter stehen darunter. Auswahl + Filter oder direkt Suche starten. Kernwerte sind Pflicht.",8,MUTED,padx=8).pack(side="left")
    ability_sync()
    state_text=tk.StringVar()
    lbl(foot,textvariable=state_text,size=8,color=MUTED).pack(side="left",padx=4)
    def state():return getattr(app,"gem_play_filter",((),"Egal","Egal"))
    def write(profiles,newside=None,newzone=None):
        _,s,z=state()
        app.gem_play_filter=(tuple(sorted(profiles)),s if newside is None else newside,z if newzone is None else newzone)
        app.gem_play_show="Alle"
        if getattr(app,"gem_play_mode",None):app.gem_play_mode.set("Alle")
    def sync():
        pos,ip,oop=app.role_filter
        chosen,ss,zz=state()
        pv.set(roles.POSITIONS.get(pos,roles.ALL_POS))
        opts=role_options(pos)
        rbox.configure(values=[NO_FM,*opts])
        selected=[label for label,(phase,key) in opts.items() if (phase=="ip" and key==ip or phase=="oop" and key==oop)]
        rv.set(" + ".join(selected) if selected else NO_FM)
        active=" + ".join(P[key].title+" ("+req+")" for key,req in chosen)
        summary=f"{len(chosen)} aktiv: {active}" if chosen else NO_PROFILE
        ebox.configure(values=[summary,*profile_options(pos)])
        ev.set(summary);side.set(ss);zone.set(zz)
        for obj in chip.winfo_children():obj.destroy()
        if chosen:
            lbl(chip,"AKTIVE EIGENPROFILE",9,TEAL,bold=True,padx=4,pady=4).grid(row=0,column=0,columnspan=4,sticky="w")
            for i,(key,req) in enumerate(chosen):
                cell=frm(chip,EDGE);cell.grid(row=1+i//4,column=i%4,sticky="w",padx=(0,5),pady=2)
                lbl(cell,P[key].title+"  ·  "+req,9,ACC if req=="Muss" else MUTED,padx=8,pady=5).pack(side="left")
                btn(cell,"×",lambda k=key:remove(k)).pack(side="left",padx=(0,3))
        else:lbl(chip,"Noch keine Eigenprofile. Beispiel: Anker + Spielmacher (beide Muss).",9,MUTED,padx=4,pady=3).pack(anchor="w")
        state_text.set(f"{len(chosen)} Eigenprofile · Suche oder GEM starten")
    def poschange(_):
        pos=next((k for k,v in roles.POSITIONS.items() if v==pv.get()),"")
        old,ss,zz=state()
        app.role_filter,kept=set_position(app.role_filter,old,pos)
        app.role_draft=app.role_filter
        if kept!=old:write(kept)
        sync()
        if kept!=old:app.status.set("Nicht passende Eigenprofile wurden für die neue Position entfernt.")
    def rolechange(_):
        app.role_filter=set_role(app.role_filter,role_options(app.role_filter[0]).get(rv.get()))
        app.role_draft=app.role_filter
        sync()
    def add():
        key=profile_options(app.role_filter[0]).get(ev.get())
        if key:
            chosen=dict(state()[0]);chosen[key]=requirement.get();write(chosen.items());sync()
    def remove(key):
        chosen=dict(state()[0]);chosen.pop(key,None);write(chosen.items());sync()
    def update_side():
        write(state()[0],side.get(),zone.get());sync()
    def clear():
        app.role_filter=app.role_draft=("","","")
        write((),"Egal","Egal");sync()
    pbox.bind("<<ComboboxSelected>>",poschange);rbox.bind("<<ComboboxSelected>>",rolechange)
    ebox.bind("<<ComboboxSelected>>",lambda _:add())
    btn(foot,"Profilfilter löschen",clear).pack(side="right")
    combo=frm(shell,EDGE);combo.pack(fill="x",pady=(7,2))
    lbl(combo,"05  /  KOMBI-TESTPROFILE",9,ACC,bold=True,padx=10,pady=4).pack(side="left")
    cv=tk.StringVar(value="Kombi-Profile laden ...");choices={};profile_src=None
    cb=ttk.Combobox(combo,textvariable=cv,state="readonly",width=48,style="Scout46.TCombobox");cb.pack(side="left",fill="x",expand=True,padx=5)
    from threading import Thread
    from queue import SimpleQueue,Empty
    pending=False
    def load_combo():
        nonlocal pending,profile_src
        if pending:return
        pending=True;choices.clear();cb.configure(values=());cv.set("Kombi-Profile werden berechnet ...")
        source=app.src;root=app.root;work=SimpleQueue()
        def run():
            try:
                from synergy_lab467 import report
                from manual_tactics import snapshot_id
                from source_plan341 import accepted
                rev=snapshot_id(accepted(root));data=report(root,{"revision":rev,"mode":"combo"})
                if source!=data["identity_context"]["source_revision"]:raise ValueError("Kombi-Profile nur für den akzeptierten aktuellen Datenstand.")
                work.put((data,None))
            except Exception as exc:work.put((None,str(exc)[:160]))
        def poll():
            nonlocal pending,profile_src
            if not shell.winfo_exists():return
            try:data,error=work.get_nowait()
            except Empty:app.r.after(100,poll);return
            pending=False
            if source!=app.src:cv.set("Datenstand gewechselt: neu laden");return
            if error:cv.set("Kombi-Profile nicht verfügbar");app.status.set(error);return
            profile_src=data["identity_context"]["source_revision"]
            choices.update({p["label"]:p for p in data["search_presets"]});cb.configure(values=list(choices));cv.set(next(iter(choices),"Keine ausreichend belegten Kombi-Testprofile"))
            app.status.set(f"{len(choices)} Attribut-Testprofile aus beobachteten Positionskombinationen; keine Erfolgsprognose.")
        Thread(target=run,daemon=True).start();app.r.after(100,poll)
    def apply_combo():
        p=choices.get(cv.get())
        if not p:return
        if app.src!=profile_src:cv.set("Datenstand gewechselt: neu laden");choices.clear();return
        old,ss,zz=state();app.role_filter,kept=set_position(app.role_filter,old,p["position"]);app.role_draft=app.role_filter
        if kept!=old:write(kept)
        current=dict(getattr(app,"ability_filter46",()))
        for k,v in p["filters"]:current[k]=max(current.get(k,0),v)
        app.ability_filter46=tuple(sorted(current.items()));ability_sync();sync();app.status.set("Kombi-Testprofil angewendet; Position und Attributfilter, dann Suche/GEM starten.")
    btn(combo,"Neu laden",load_combo).pack(side="left",padx=4);btn(combo,"Anwenden",apply_combo,True).pack(side="right",padx=4)
    app.scout_filter_sync=sync
    sync()
    shell.after_idle(load_combo)
    return shell

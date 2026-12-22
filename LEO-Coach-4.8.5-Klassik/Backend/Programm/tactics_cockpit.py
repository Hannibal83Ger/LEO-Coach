"""Wide native tactics workspace. One context, two pitches, one linked slot."""

import studio_edition as edition
import tkinter as tk
from tkinter import ttk

import tactics_advice
import tactic_coach
import tactic_trials

import zipper_theme as z
import pitch_ui
GREEN=z.PITCH;LINE=z.MARK;OOP=z.DEFENCE
PHASE={"ip":"Mit Ball","oop":"Ohne Ball"}

def open_cockpit(d,u,context,pitch_background,apply,edit,report,save,configure=None):
    old=getattr(d,"cockpit_window",None)
    if old is not None and old.winfo_exists():
        old.lift();return
    w=d.cockpit_window=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / Taktik-Cockpit")
    sw,sh=w.winfo_screenwidth(),w.winfo_screenheight()
    ww,hh=min(2940,sw-32),min(1110,sh-85)
    w.geometry(f"{ww}x{hh}+{max(0,(sw-ww)//2)}+{max(0,(sh-hh)//2)}")
    w.minsize(min(990,ww),min(560,hh))
    w.bind("<Escape>",lambda _:w.destroy())
    compact=(sw<1550)
    state={"selected":None,"fallback":None,"goal":"Chancenqualität verbessern","cache":None,"editor":False,"phase":"ip","scope":"team"}
    header=u.frm(w,u.DEEP);header.pack(fill="x",padx=12,pady=9)
    title=u.frm(header,u.DEEP);title.pack(side="left",fill="x",expand=True,padx=12,pady=8)
    u.lbl(title,"WHITEPAPER  /  TAKTIK · ENTWURF · MATCHPLAN",8,u.ACC,bold=True).pack(fill="x")
    title_msg=tk.StringVar(value="Taktik-Cockpit")
    u.lbl(title,textvariable=title_msg,size=21,color=u.FACE,bold=True).pack(fill="x")
    stamp=tk.StringVar()
    u.lbl(title,textvariable=stamp,size=9,color="#cae0c3").pack(fill="x")
    tools=u.frm(header,u.DEEP);tools.pack(side="right",padx=10)
    if edition.WITH_AI:
        u.btn(tools,"Leo-Chat (lokal)",lambda:chat(),True).pack(side="right",padx=4)
    u.btn(tools,"A/B-Testplan",lambda:trials()).pack(side="right",padx=4)
    u.btn(tools,"Leo-Bericht",lambda:report()).pack(side="right",padx=4)
    u.btn(tools,"Entwurf speichern",lambda:save()).pack(side="right",padx=4)
    u.btn(tools,"Aktualisieren",lambda:reload_context()).pack(side="right",padx=4)
    if configure:
        u.btn(tools,"Analyse",lambda:page(False)).pack(side="right",padx=4)
        u.btn(tools,"Anweisungen",lambda:page(True,"team"),True).pack(side="right",padx=4)

    stage=u.frm(w);stage.pack(fill="both",expand=True,padx=12,pady=(0,6))
    stage.rowconfigure(0,weight=3)
    if compact:
        stage.rowconfigure(1,weight=2)
        for i in range(2):stage.columnconfigure(i,weight=1,minsize=340)
    else:
        for i,wgt in enumerate((5,5,4,4)):stage.columnconfigure(i,weight=wgt,minsize=285)
    fields={};hits={};field_hints={}
    for i,(p,label) in enumerate(PHASE.items()):
        panel=z.border(u.frm(stage,u.PANEL));panel.grid(row=0,column=i,sticky="nsew",padx=(0,7))
        u.lbl(panel,label.upper(),11,u.TEAL,bold=True,padx=9,pady=7).pack(fill="x")
        c=tk.Canvas(panel,bg=GREEN,highlightthickness=0,height=180,width=300)
        c.pack(fill="both",expand=True,padx=8,pady=(0,7))
        fields[p]=c;hits[p]={}
        tip=tk.StringVar(value="Rolle im Klartext: Spieler wählen")
        field_hints[p]=tip
        text=u.lbl(panel,textvariable=tip,size=9,color=u.TEAL,padx=9,pady=5,wraplength=305,height=2)
        text.pack(fill="x")
        panel.bind("<Configure>",lambda e,text=text:text.configure(wraplength=max(180,e.width-18)))
        c.bind("<Motion>",lambda e,ph=p:motion(ph,e))
        c.bind("<Leave>",lambda _,ph=p:field_hints[ph].set("Rolle im Klartext: Spieler wählen"))
        c.bind("<Configure>",lambda _,ph=p:paint(ph))
        c.bind("<ButtonRelease-1>",lambda e,ph=p:select(ph,e))

    def scrolling(column,r):
        frame=u.frm(stage,u.PANEL);frame.grid(row=r,column=column,sticky="nsew",padx=(0,7))
        canvas=tk.Canvas(frame,bg=u.PANEL,highlightthickness=0,width=280,height=160)
        scroll=ttk.Scrollbar(frame,orient="vertical",command=canvas.yview)
        scroll.pack(side="right",fill="y");canvas.pack(side="left",fill="both",expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        rframe=u.frm(canvas,u.PANEL)
        anchor=canvas.create_window(0,0,anchor="nw",window=rframe)
        def resized(e):
            canvas.itemconfigure(anchor,width=e.width)
            for item in rframe.winfo_children():
                if isinstance(item,tk.Label): item.configure(wraplength=max(210,e.width-26))
        canvas.bind("<Configure>",resized)
        rframe.bind("<Configure>",lambda _:canvas.configure(scrollregion=canvas.bbox("all")))
        return rframe
    inspector=scrolling(0,1) if compact else scrolling(2,0)
    plan=scrolling(1,1) if compact else scrolling(3,0)
    editor=u.frm(stage,u.PANEL)
    def linked_slots():
        data=state["cache"]
        return [(p,q) for p in PHASE for q in data["phases"][p] if selection(p,q)] if data else []
    def page(on,scope=None):
        state["editor"]=bool(on and configure)
        if scope is not None:state["scope"]=scope
        for parent in (inspector,plan):
            pane=parent.master.master
            if state["editor"]:pane.grid_remove()
            else:pane.grid()
        for child in editor.winfo_children():child.destroy()
        if not state["editor"]:
            editor.grid_remove()
            return
        editor.grid(row=1 if compact else 0,column=0 if compact else 2,columnspan=2,sticky="nsew")
        if state["cache"]:
            linked=linked_slots()
            scope=state["scope"] if linked else "team"
            configure(editor,state["phase"],linked,scope)
    foot=tk.StringVar(value="Schematische Raumbelegung · keine echten Laufwege · nichts wird in FM geschrieben.")
    u.lbl(w,textvariable=foot,size=9,color=u.MUTED,padx=12,pady=5).pack(fill="x")

    def selection(phase,entry):
        if entry["pair"] is None:
            return state["fallback"]==(phase,entry["slot"])
        return state["selected"]==entry["pair"]
    def select(phase,event):
        c=fields[phase]
        found=next((hits[phase][tag] for item in reversed(c.find_overlapping(event.x,event.y,event.x,event.y))
                    for tag in c.gettags(item) if tag in hits[phase]),None)
        if found is None:return
        state["selected"]=found["pair"];state["fallback"]=(phase,found["slot"])
        state["phase"]=phase
        redraw_fields();render_inspector()
        if state["editor"]:page(True,"position")
    def paint(phase):
        c=fields[phase];w_,h_=c.winfo_width(),c.winfo_height()
        c.delete("all");hits[phase].clear()
        if not state["cache"] or w_<40 or h_<60:return
        geometry=pitch_background(c,w_,h_)
        for r in (1,2):c.create_line(*geometry.xy(0,r/3),*geometry.xy(1,r/3),dash=(4,4),fill=LINE)
        for q in state["cache"]["phases"][phase]:
            if q["xy"] is None:continue
            x,y=geometry.xy(*q["xy"]);y=min(max(y,23),h_-28)
            tag=f"{phase}_pos_{q['slot']}"
            hits[phase][tag]=q
            label=q["name"].split()[-1] if q.get("name") and q["name"].split() else q["pos"]
            tint=u.ACC if q["changed"] else z.position_color(q["pos"])
            pitch_ui.player(c,x,y,tint,tag,selected=selection(phase,q))
            c.create_text(x,y+17,text=label,fill=u.FACE,font=(u.FONT,8,"bold"),tags=(tag,))
            c.create_text(x,y+29,text=q["pos"],fill=tint,font=(u.FONT,7),tags=(tag,))
    def motion(phase,e):
        c=fields[phase]
        slot=next((hits[phase][k] for obj in reversed(c.find_overlapping(e.x,e.y,e.x,e.y))
                   for k in c.gettags(obj) if k in hits[phase]),None)
        field_hints[phase].set(f'{slot["pos"]} · '+(slot["draft_role"] or slot["fm_role"] or "Rolle offen")
                              if slot else "Rolle im Klartext: Spieler wählen")
    def redraw_fields():
        for phase in PHASE:paint(phase)

    def alabel(parent,txt,size=10,color=None,bold=False):
        # Wrap to the actual right pane width so wide mode uses it, and do not cut on smaller displays.
        wpx=max(240,parent.winfo_width()-27)
        u.lbl(parent,txt,size,color or u.INK,bold=bold,padx=9,pady=4,wraplength=wpx).pack(fill="x")
    def render_inspector():
        for child in inspector.winfo_children():child.destroy()
        data=state["cache"]
        if not data:return
        linked=[(p,q) for p in PHASE for q in data["phases"][p] if selection(p,q)]
        alabel(inspector,(next((q["name"] for _,q in linked if q.get("name")),None) or
                         ("Verknüpfter Slot" if linked else "Slot-Inspektor")),16,bold=True)
        if not linked:
            alabel(inspector,"Klicke einen Spieler auf einem Feld. Wenn FM die Phasen verknüpft, leuchten beide Slots auf.",9,u.MUTED)
            if configure:u.btn(inspector,"Team-Anweisungen öffnen",lambda:page(True,"team"),True).pack(anchor="w",padx=9,pady=4)
            return
        if configure:
            for label,scope in (("Positionsanweisungen","position"),("Spieleranweisungen","personal")):
                u.btn(inspector,label,lambda v=scope:page(True,v)).pack(anchor="w",padx=9,pady=3)
        for phase,q in linked:
            alabel(inspector,f'{PHASE[phase].upper()}  ·  {q["pos"]}',10,u.TEAL,True)
            alabel(inspector,"FM: "+(q["fm_role"] or "nicht lesbar"),9)
            if q["draft_role"]:alabel(inspector,"Entwurf: "+q["draft_role"],10,bold=True)
            if q.get("new_fit") is not None:
                fitness=f'{q["new_fit"]:.1f}/20'
                if q.get("base_fit") is not None and q["changed"]:fitness=f'{q["base_fit"]:.1f} → {fitness}'
                alabel(inspector,"Attribut-Fit aus Save: "+fitness,9,u.MUTED)
            if q.get("recommendation"):
                r=q["recommendation"]
                alabel(inspector,f'Leos Option: {r["label"]} · {r["score"]:.1f}/20',10,u.TEAL)
                if r.get("why"):alabel(inspector,r["why"],9,u.MUTED)
                u.btn(inspector,"Rolle in Entwurf setzen",lambda ph=phase,e=q,k=r["key"]:change(ph,e,k),
                      True).pack(anchor="w",padx=9,pady=3)
            u.btn(inspector,"Slot in Werkbank öffnen",lambda ph=phase,e=q:edit(ph,e["slot"])).pack(anchor="w",padx=9,pady=3)
        sample=next((q.get("league_stats") for _,q in linked if q.get("league_stats")),None)
        if sample:
            alabel(inspector,"LIGA · SAVE-STATISTIK",9,u.TEAL,True)
            metrics=[f'{sample[k]} {caption}' for k,caption in (("minutes","Min."),("goals","Tore"),("assists","Vorlagen"),("key_passes","Schlüsselpässe")) if sample.get(k) is not None]
            alabel(inspector," · ".join(metrics),9,u.MUTED)
    def change(phase,q,key):
        key_before=state["cache"]["baseline_id"]
        fresh=context()
        if not fresh or fresh["baseline_id"]!=key_before:
            foot.set("FM-Stand oder Entwurf gewechselt. Prüfe den neuen Stand, bevor du übernimmst.");reload_context();return
        apply(phase,q["slot"],key);reload_context()
    def render_plan():
        for child in plan.winfo_children():child.destroy()
        data=state["cache"]
        if not data:return
        coaching=data.get("brief") or {}
        nxt=coaching.get("next")
        alabel(plan,"Matchplan & Leo-Rat",15,bold=True)
        if nxt:
            alabel(plan, f'{nxt["name"]} · {nxt["date"]} · {"Heim" if nxt["home"] else "Auswärts"}',10,bold=True)
            alabel(plan,"Gegnerform: "+tactics_advice.form(coaching.get("opponent",[])),9,u.MUTED)
        else:
            alabel(plan,"Kein nächster Gegner im geladenen Briefing. „Leo-Bericht“ liest Spielplan und Matchberichte ein.",9,u.MUTED)
        alabel(plan,"Worauf willst du hinaus?",9,u.TEAL,True)
        choices=ttk.Combobox(plan,values=tactic_coach.GOALS,state="readonly",width=24)
        choices.set(state["goal"]);choices.pack(fill="x",padx=9,pady=4)
        def new_goal(_):
            state["goal"]=choices.get();render_plan()
        choices.bind("<<ComboboxSelected>>",new_goal)
        for advice in cards():
            alabel(plan,advice.title,10,u.TEAL,True)
            alabel(plan,advice.evidence,9,u.MUTED)
            alabel(plan,"Ändern: "+advice.change,10)
            alabel(plan,"Risiko: "+advice.risk,9,u.MUTED)
            alabel(plan,"Prüfen: "+advice.measure,9,u.TEAL)
    def cards():
        data=state["cache"] or {}
        terms=[{"phase":p,"tasks":q["tasks"]} for p in PHASE for q in data.get("phases",{}).get(p,[])]
        stat=tactics_advice.shooting((data.get("brief") or {}).get("own",[]))
        return tactic_coach.suggest(state["goal"],terms,stats=stat if stat and stat["n"]>=2 else None)
    def chat_context():
        now=context()
        if not now:return {"Verfügbarkeit":"Kein aktiver Save oder Taktikentwurf."}
        state["cache"]=now
        public={"Verein":now["club"],"Datenquelle":now["source"],"Spieldatum":now["date"],
                "Ziel":state["goal"],"Varianten":now["changes"][:12]}
        brief=now.get("brief")
        if brief:
            public["Nächster Gegner"]=brief.get("next")
            public["Form und Spielstatistik"]=[{ "Abschnitt":a,"Beobachtung":b} for a,b in
                                            tactics_advice.briefing(brief) if a in ("Unsere Form","Gegnerform","Befund · Chancenqualität","Datenstand")]
        else:public["Datenlücke"]="Keine Match- oder Gegnerstatistik geladen."
        public["Ausgewählter Slot"]= [{"Phase":PHASE[p],"Spieler":q["name"],"Liga-Stats":q["league_stats"]}
                                             for p in PHASE for q in now["phases"][p] if selection(p,q)]
        public["Formationen"]={p:[{"Pos":q["pos"],"FM-Rolle":q["fm_role"],"Entwurf":q["draft_role"],
                                      "Spieler":q["name"],"Fit":round(q["new_fit"],2) if q["new_fit"] is not None else None,
                                      "Aufgaben":q["tasks"]}
                                       for q in now["phases"][p]] for p in PHASE}
        public["Hypothesen der Regeln"]=[a.__dict__ for a in cards()]
        import coach_studio
        return coach_studio.chat_data(d,module="Taktik",extra=public)
    def chat():
        if not edition.WITH_AI:return
        import leo_ai
        leo_ai.open_chat(d,u,chat_context,parent=w)
    def trials():
        data=context()
        if not data:return
        a=cards()
        brief=data.get("brief") or {}
        tactic_trials.window(d,u,data["career"],data["changes"],brief.get("own",[]),
                             state["goal"],a[0].measure if a else "Rollenaufgabe und Matchbericht vergleichen.",data["date"])
    def reload_context():
        captured=context()
        if not captured:
            state["cache"]=None
            title_msg.set("Kein aktiver Taktikentwurf")
            stamp.set("Zur Aufstellung wechseln und den aktuellen Stand prüfen.")
            redraw_fields();render_inspector();render_plan();page(False);return
        old=state.get("cache")
        if old is not None and old["baseline_id"]!=captured["baseline_id"]:
            state["selected"]=None;state["fallback"]=None
        state["cache"]=captured
        title_msg.set(captured["club"]+"  /  "+captured["name"])
        stamp.set(f'{captured["source"]} · {captured["date"] or "Datum nicht lesbar"} · {len(captured["changes"])} Änderungen im Entwurf')
        redraw_fields();render_inspector();render_plan()
        if state["editor"]:page(True)
    reload_context()

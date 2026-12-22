"""Reverse-scouting lab; no changes to FM and no network calls."""

import studio_edition as edition
import json
import queue
import tkinter as tk
from tkinter import ttk
import threading

import lab_sources as sources
import recruit_plan as plan
import role_panel as rp
import scouting as s
import tactic_workbench as work
import team_source as tm
import team_view as view
import career_bus as bus
import pitch_ui

def open_lab(d,u):
    prior=getattr(d,"lab_window",None)
    if prior is not None and prior.winfo_exists():
        prior.lift();return
    w=d.lab_window=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / Taktik-Labor")
    w.geometry(f"{min(d.r.winfo_screenwidth()-40,1300)}x{min(d.r.winfo_screenheight()-70,820)}")
    w.minsize(890,572);w.bind("<Escape>",lambda _:w.destroy())
    source=d.src
    snapshot=work.source_for(d)
    row=d.db.execute("select stats from sources where id=?",(source,)).fetchone()
    cover=json.loads(row["stats"]) if row else {}
    saved=tm.cached(d.db,source) if source else None
    own=view.pick_team(saved) if saved else None
    team=saved["teams"][own] if own else None
    key="lab-draft:"+str(cover.get("loc") or source or "empty")+":"+str(team.get("club_id") if team else "none")
    stored=d.db.execute("select value from settings where key=?",(key,)).fetchone()
    raw=json.loads(stored[0]) if stored else {}
    slots=raw.get("slots") or plan.default_board()
    settings=raw.get("settings") or {k:v[0] for k,v in plan.RULE_OPTIONS.items()}
    active={"phase":"ip","pick":0,"rev":0,"moving":None,"found":None,
            "league_checked":False,"league":None,"request":None}
    status=tk.StringVar(value="Freier Entwurf · Änderungen bleiben in LEO")
    budget=tk.StringVar(value=str(raw.get("budget") or ""))
    derive=tk.BooleanVar(value=True)
    top=u.frm(w,u.DEEP);top.pack(fill="x",padx=14,pady=(12,7))
    heading=u.frm(top,u.DEEP);heading.pack(side="left",fill="x",expand=True,padx=12,pady=8)
    u.lbl(heading,"TAKTIK · REVERSE SCOUTING",8,u.ACC,bold=True).pack(fill="x")
    u.lbl(heading,"Taktik-Labor",21,u.FACE,bold=True).pack(fill="x")
    u.lbl(heading,team["club"] if team else "Freier Entwurf · kein Verein erkannt",9,"#cae0c3").pack(fill="x")
    actions=u.frm(top,u.DEEP);actions.pack(side="right",padx=10)
    def save():
        if d.src!=source:
            status.set("Spielstand gewechselt. Labor bitte neu öffnen.");return
        value={"slots":slots,"settings":settings,"budget":budget.get()}
        with d.db:
            d.db.execute("insert or replace into settings values (?,?)",(key,json.dumps(value,ensure_ascii=False)))
        warning=bus.publish(d,bus.from_snapshot(d,source,cover,team),
                   ("Taktik-Labor","Labor-Entwurf","labor","Lokaler Entwurf · nicht in FM",
                    "Freie taktische Variante gespeichert",
                    {"Entwurf":value,"Budget (Save-Wert)":s.amount(budget.get())}))
        status.set(warning or "Entwurf lokal gespeichert.")
    u.btn(actions,"Entwurf speichern",save,True).pack(side="right")
    def copy_current():
        if not snapshot or not snapshot[5]:return
        tactic=snapshot[5][min(len(snapshot[5])-1,d.team_tactic)]
        built={i:{"i":i} for i in range(11)}
        for phase in plan.PHASES:
            rows,valid=tm.board(tactic,phase)
            if not valid or len(rows)!=11:
                status.set("Ausgangstaktik: Mit und ohne Ball nicht eindeutig verknüpft.");return
            for q in rows:
                pos=work.POS_KEYS.get(q["pos"])
                if q["pick"] is None or not pos or not q["xy"]:
                    status.set("Ausgangstaktik enthält nicht lesbare Positionen.");return
                role_key=next((k for (ph,k),r in rp.catalog().items()
                               if ph==phase and r["name"]==q["role"] and pos in r["positions"]),"")
                built[q["pick"]][phase]={"pos":pos,"x":q["xy"][0],"y":q["xy"][1],"role":role_key}
        slots[:]=list(built.values());mutated();paint();editor()
    def consult():
        if not edition.WITH_AI:return
        import coach_studio,leo_ai
        def facts():
            if d.src!=source:return coach_studio.chat_data(d,module="Taktik-Labor",
                    extra={"Labor-Entwurf":"Der Spielstand hat gewechselt. Alter Entwurf wird nicht zugemischt."})
            formations={}
            for ph in plan.PHASES:
                formations[work.PHASE[ph]]=[{"Position":v[ph]["pos"],
                    "Rolle":rp.label(r) if (r:=rp.catalog().get((ph,v[ph]["role"]))) else None}
                    for v in slots]
            return coach_studio.chat_data(d,module="Taktik-Labor",extra={"Labor-Entwurf":{
                "Quelle":"Lokal, nicht in FM angewendet","Formationen":formations,"Leitplanken":dict(settings),
                "Budget (Save-Wert)":s.amount(budget.get())}})
        leo_ai.open_chat(d,u,facts,parent=w,prompts=(("Rollen prüfen","Welche Rollen ergänzen sich im Labor-Entwurf mit und ohne Ball? Nenne die größte Lücke."),))
    if edition.WITH_AI:
        u.btn(actions,"Leo zum Entwurf",consult).pack(side="right",padx=(0,5))
    u.btn(actions,"FM-Formation kopieren",copy_current,state="normal" if snapshot and snapshot[5] else "disabled").pack(side="right",padx=(0,5))

    bar=u.frm(w,u.PANEL);bar.pack(fill="x",padx=14,pady=(0,7))
    phbuttons={}
    def phase_on(p):
        active["phase"]=p;paint();editor()
    for ph,title in work.PHASE.items():
        phbuttons[ph]=u.btn(bar,title,lambda p=ph:phase_on(p));phbuttons[ph].pack(side="left",padx=4,pady=4)
    cfg=tk.Checkbutton(bar,text="Positionscode beim Ziehen anpassen",variable=derive,bg=u.PANEL,fg=u.INK,
                       activebackground=u.PANEL,font=(u.FONT,9),bd=0,highlightthickness=0)
    cfg.pack(side="left",padx=10)
    u.lbl(w,textvariable=status,size=9,color=u.TEAL).pack(side="bottom",fill="x",padx=15,pady=(5,8))
    stage=u.frm(w);stage.pack(fill="both",expand=True,padx=14)
    stage.rowconfigure(0,weight=1);stage.columnconfigure(0,weight=1,minsize=360);stage.columnconfigure(1,weight=1,minsize=420)
    left=u.frm(stage,u.PANEL);left.grid(row=0,column=0,sticky="nsew",padx=(0,7))
    right=u.frm(stage,u.PANEL);right.grid(row=0,column=1,sticky="nsew")
    pitch=tk.Canvas(left,bg=view.PITCH,highlightthickness=0,width=350,height=250)
    pitch.pack(fill="both",expand=True,padx=9,pady=(9,4))
    u.lbl(left,"Ziehen verschiebt frei · beide Ballphasen getrennt · gleicher Slot bleibt gekoppelt",8,u.MUTED,
          padx=8,pady=6).pack(fill="x")
    edit=u.frm(right,u.PANEL);edit.pack(fill="x",padx=9,pady=6)
    controls=u.frm(right,u.PANEL);controls.pack(fill="x",padx=9,pady=(0,4))
    arow=u.frm(right,u.PANEL);arow.pack(fill="x",padx=9,pady=(0,4))
    u.lbl(arow,"GESAMTBUDGET",8,u.TEAL,bold=True).pack(side="left",padx=(0,5))
    tk.Entry(arow,textvariable=budget,width=10,bg=u.DEEP,insertbackground=u.INK,relief="flat",fg=u.INK,font=(u.FONT,10)).pack(side="left",ipady=4)
    advice=u.frm(right,u.PANEL);advice.pack(fill="both",expand=True,padx=9,pady=(0,8))
    scroll=ttk.Scrollbar(advice,orient="vertical");scroll.pack(side="right",fill="y")
    output=tk.Text(advice,wrap="word",bg=u.DEEP,fg=u.INK,font=(u.FONT,10),padx=9,pady=5,
                   relief="flat",yscrollcommand=scroll.set,state="disabled")
    output.tag_configure("head",foreground=u.TEAL,font=(u.FONT,10,"bold"),spacing1=5)
    scroll.configure(command=output.yview);output.pack(fill="both",expand=True)
    show_ids={}
    def render():
        output.configure(state="normal");output.delete("1.0","end")
        for heading,text in plan.synergy(slots,settings):
            output.insert("end",heading+"\n","head");output.insert("end",text+"\n")
        if active["found"]:
            needs,league=active["found"]
            if league:
                output.insert("end",f'Liga-Referenz: {league["name"] or "eindeutig zugeordnete Liga"} · {len(league["teams"])} Teams\n',"head")
            else:
                output.insert("end","Liga nicht belastbar erkannt. Keine Aussage über Ligastandard; Kaderfit bleibt sichtbar.\n","head")
            for idx,n in enumerate(needs,1):
                output.insert("end",f'{idx} · {n["kind"]}  ({plan.instructions(n["slot"])})\n',"head")
                player=f'{n["name"]} {n["fit"]:.1f}/20' if n["name"] else "niemand mit belastbarem Rollenfit"
                level=f' · Liga-Referenz {n["benchmark"]:.1f}/20 ({n["peer_n"]})' if n["benchmark"] is not None else ""
                focus={"stamina":"Ausdauer","workrate":"Einsatzfreude","anticipation":"Antizipation",
                       "crossing":"Flanken","acceleration":"Antritt","offtheball":"Ohne Ball","passing":"Passen",
                       "decisions":"Entscheidungen","firsttouch":"Ballannahme"}
                demand=[focus[k] for k in n["slot"].get("demands",[]) if k in focus]
                output.insert("end",f'Kader: {player} · {n["coverage"]} passende Profile{level}\n')
                if demand:output.insert("end","Plan-Zusatz: "+", ".join(demand)+".\n")
        else:
            output.insert("end","Drei Spielertypen\n","head")
            output.insert("end","„Kader abgleichen“ ermittelt drei Bedarfe. Für bestätigte Liga-Gems braucht Leo eine eindeutige Ligazugehörigkeit und genügend Vergleichsspieler.\n")
        output.configure(state="disabled")
    def mutated():
        active["rev"]+=1;active["found"]=None
        status.set("Entwurf geändert · Kaderbedarf bei Bedarf neu berechnen.")
        render()
    def paint(_=None):
        pitch.delete("all");show_ids.clear()
        for ph,b in phbuttons.items():b.configure(bg=u.ACC if ph==active["phase"] else u.EDGE,fg=u.DARK if ph==active["phase"] else u.INK)
        ww,hh=pitch.winfo_width(),pitch.winfo_height()
        if ww<10 or hh<10:return
        field=work.pitch_background(pitch,ww,hh)
        ph=active["phase"]
        for q in slots:
            node=q[ph];i=q["i"];x,y=field.xy(node["x"],node["y"]);tag=f"unit_{i}"
            show_ids[tag]=i
            r=plan.role(ph,node["role"])
            pitch_ui.player(pitch,x,y,u.ACC if i==active["pick"] else "#d7ead2",tag,selected=i==active["pick"])
            pitch.create_text(x,y+19,text=node["pos"].upper(),fill=u.INK,font=(u.FONT,8,"bold"),tags=(tag,))
    def hit(e):
        return next((show_ids[t] for item in reversed(pitch.find_overlapping(e.x,e.y,e.x,e.y))
                     for t in pitch.gettags(item) if t in show_ids),None)
    def press(e):
        i=hit(e)
        if i is not None:
            active["pick"]=i;active["moving"]=(i,active["phase"],e.x,e.y);paint();editor()
    def drag(e):
        q=active["moving"]
        if q is None or hypotxy(q[2:],(e.x,e.y))<4:return
        ph=q[1];node=slots[q[0]][ph]
        # Role clearing happens on drop only, not when crossing another area.
        x,y=pitch_ui.fit(pitch.winfo_width(),pitch.winfo_height()).to_norm(e.x,e.y)
        plan.move(node,x,y,ph,False)
        paint()
    def release(e):
        q=active["moving"];active["moving"]=None
        if q is None:return
        if hypotxy(q[2:],(e.x,e.y))>=4:
            x,y=pitch_ui.fit(pitch.winfo_width(),pitch.winfo_height()).to_norm(e.x,e.y)
            plan.move(slots[q[0]][q[1]],x,y,q[1],derive.get())
            mutated();paint();editor()
    pitch.bind("<ButtonPress-1>",press);pitch.bind("<B1-Motion>",drag);pitch.bind("<ButtonRelease-1>",release)
    pitch.bind("<Configure>",paint)
    def editor():
        for ch in edit.winfo_children():ch.destroy()
        ph=active["phase"];i=active["pick"];node=slots[i][ph]
        u.lbl(edit,f'SLOT {i+1}  /  {work.PHASE[ph].upper()}',8,u.TEAL,bold=True).pack(fill="x")
        row=u.frm(edit,u.PANEL);row.pack(fill="x",pady=4)
        labels={rp.POSITIONS[k]:k for k in plan.POS}
        pos=ttk.Combobox(row,values=list(labels),width=23,state="readonly")
        pos.set(rp.POSITIONS[node["pos"]]);pos.pack(side="left")
        opts=rp.choices(ph,node["pos"])
        roles_box=ttk.Combobox(row,values=list(opts),state="readonly" if opts else "disabled")
        r=plan.role(ph,node["role"]);roles_box.set(rp.label(r) if r else "Rolle wählen")
        roles_box.pack(side="left",fill="x",expand=True,padx=5)
        def newpos(_):
            node["pos"]=labels[pos.get()]
            if node["pos"] not in plan.role(ph,node["role"]).get("positions",[]):node["role"]=""
            mutated();paint();editor()
        def choose(_):
            node["role"]=opts[roles_box.get()];mutated();paint()
        pos.bind("<<ComboboxSelected>>",newpos);roles_box.bind("<<ComboboxSelected>>",choose)
    for index,(k,label) in enumerate(plan.RULE_LABELS.items()):
        r,c=divmod(index,2)
        box=u.frm(controls,u.PANEL);box.grid(row=r,column=c,sticky="ew",padx=(0,5),pady=(0,2));controls.columnconfigure(c,weight=1)
        u.lbl(box,label,8,u.MUTED).pack(fill="x")
        cb=ttk.Combobox(box,values=plan.RULE_OPTIONS[k],state="readonly",width=15)
        cb.set(settings.get(k) or plan.RULE_OPTIONS[k][0]);cb.pack(fill="x")
        def store(_,k=k,c=cb):
            settings[k]=c.get();mutated()
        cb.bind("<<ComboboxSelected>>",store)
    def launch(with_transfer=False):
        if not team or not saved:
            status.set("Kaderabgleich braucht einen erkannten eigenen Verein unter Aufstellung.");return
        if d.src!=source:
            status.set("Ein neuer Save ist offen. Öffne das Labor dafür erneut.");return
        if active["request"] is not None:
            status.set("Leo liest bereits die Kaderdaten.");return
        cap=s.amount(budget.get()) if with_transfer else 0
        if with_transfer and (not cap or cap<0):
            status.set("Bitte Gesamtbudget eingeben, z. B. 1.500.000 oder 1,5 Mio.");return
        if not any(all(q[p]["role"] for p in plan.PHASES) for q in slots):
            status.set("Setze für mindestens einen Slot Rollen mit und ohne Ball.");return
        nonce=active["rev"];active["request"]=nonce
        ans=queue.Queue();board=plan.plan_slots(slots,settings)
        status.set("Leo vergleicht Kader, Liga-Referenz und Budget …")
        def run():
            try:
                reply=sources.analyze(d.root,source,d.track,own,team,saved["teams"],board,cap,cover.get("date"),
                                      with_transfer,active["league_checked"],active["league"])
                ans.put((reply,None))
            except Exception as exc:ans.put((None,type(exc).__name__))
        def poll():
            if not w.winfo_exists():return
            try:reply,error=ans.get_nowait()
            except queue.Empty:w.after(180,poll);return
            active["request"]=None
            if error:status.set("Abgleich nicht verfügbar: "+error);return
            needs,league,targets=reply
            active["league_checked"]=True;active["league"]=league
            if nonce!=active["rev"] or d.src!=source:
                status.set("Entwurf oder Save hat sich geändert. Berechnung bitte neu starten.");return
            active["found"]=(needs,league);render()
            status.set("Kaderbedarf aktualisiert · Hinweise sind keine Matchsimulation.")
            if with_transfer:transfer_window(d,u,w,source,needs,league,targets,cap)
        threading.Thread(target=run,daemon=True).start();w.after(180,poll)
    u.btn(arow,"Transferfenster",lambda:launch(True),True).pack(side="right",padx=(4,0))
    u.btn(arow,"Kader abgleichen",launch).pack(side="right")
    editor();render()

def hypotxy(a,b):
    return abs(a[0]-b[0])+abs(a[1]-b[1])

def transfer_window(d,u,parent,source,needs,league,targets,budget):
    w=tk.Toplevel(parent,bg=u.BG);w.title("LEO / Transferfenster");w.geometry("890x520");w.transient(parent)
    w.bind("<Escape>",lambda _:w.destroy())
    u.lbl(w,"Transferfenster",21,bold=True,padx=12,pady=7).pack(fill="x")
    amount=lambda x:u.eur(x).replace(" €","")
    u.lbl(w,"Gesamtbudget "+amount(budget)+" · Save-Währung · Gehalt und Handgeld nicht eingerechnet",9,u.MUTED,padx=12).pack(fill="x")
    line=tk.StringVar()
    dropdown=ttk.Combobox(w,textvariable=line,values=[f'{i+1} · {n["kind"]} · {plan.instructions(n["slot"])}' for i,n in enumerate(needs)],
                         state="readonly" if needs else "disabled")
    dropdown.pack(fill="x",padx=12,pady=5)
    text=tk.StringVar()
    u.lbl(w,textvariable=text,size=9,color=u.TEAL,padx=12,pady=5,wraplength=855).pack(fill="x")
    table=ttk.Treeview(w,columns=("name","club","fit","price","proof","gem"),show="headings",height=7)
    for k,n,b in (("name","Spieler",155),("club","Verein",165),("fit","Fit /20",65),("price","Budgetansatz",90),
                  ("proof","Preisgrundlage",145),("gem","Status",135)):
        table.heading(k,text=n);table.column(k,width=b,anchor="w")
    table.pack(fill="both",expand=True,padx=12,pady=5)
    tagged={}
    extra=tk.StringVar()
    u.lbl(w,textvariable=extra,size=9,color=u.TEAL,padx=12,pady=4,wraplength=855).pack(fill="x")
    picks,total=plan.package(targets,budget)
    selected=[(i,p) for i,p in enumerate(picks) if p]
    basket=("Paket: "+", ".join(f'{i+1}: {p["name"]}' for i,p in selected)+
            f' · {amount(total)} von {amount(budget)}' if selected else
            "Kein Paket mit belastbar genug eingegrenztem Budgetansatz. Marktwert-Treffer bleiben Prüfaufträge.")
    u.lbl(w,basket,9,u.MUTED,padx=12,pady=6,wraplength=855).pack(fill="x")
    def consult():
        if not edition.WITH_AI:return
        import coach_studio,leo_ai
        def facts():
            if source!=d.src:return coach_studio.chat_data(d,module="Scouting",
                extra={"Transferpaket":"Aus früherem Spielstand; wird nicht zugemischt."})
            return coach_studio.chat_data(d,module="Scouting",extra={"Transferpaket":{
                "Budget (Save-Wert)":budget,"Paket":basket,"Bedarf":[plan.instructions(n["slot"]) for n in needs],
                "Kandidaten (Paket)": [p["name"] for _,p in selected],
                "Preisgrenze":"Weder Gehalt noch Handgeld enthalten; kein Kaufpreisversprechen."}})
        leo_ai.open_chat(d,u,facts,parent=w,prompts=(("Paket bewerten","Passt das Transferpaket zum taktischen Bedarf, und was soll ich vorher überprüfen?"),))
    def persist_package():
        warning=bus.log(d,"Scouting","Transferpaket","paket","Lokale Planung · kein Kaufpreisversprechen",basket,
               {"Budget (Save-Wert)":budget,"Spieler im Paket":[p["name"] for _,p in selected],"Budgetansatz":total},expected_src=source)
        extra.set(warning or ("Planung im Vereinsverlauf gesichert." if bus.active(d) else "Kein eindeutig betreuter Verein."))
    action=u.frm(w);action.pack(fill="x",padx=12,pady=4)
    if edition.WITH_AI:
        u.btn(action,"Leo zum Transferpaket",consult).pack(side="right")
    u.btn(action,"Paket im Verlauf merken",persist_package,state="normal" if selected else "disabled").pack(side="right",padx=6)
    def draw(_=None):
        ix=dropdown.current();table.delete(*table.get_children());tagged.clear()
        if ix<0:return
        n=needs[ix]
        if n["benchmark"] is not None:
            ref=f'Liga-Schwelle {n["benchmark"]:.2f}/20 anhand von {n["peer_n"]} Profilen.'
        else:
            ref="Keine tragfähige Liga-Schwelle. Kein Treffer wird als Liga-Gem ausgegeben."
        text.set(ref+(" Keine Spieler im gewählten Budget gefunden." if not targets[ix] else ""))
        for p in targets[ix]:
            label=("Liga-Gem" if p["gem"] else "Prüfen" if p["basis"]=="nur Marktwert" else "Kandidat")
            if p["same_league"]:label+=" · eigene Liga"
            item=table.insert("","end",values=(p["name"],p["club"],f'{p["fit"]:.2f}',amount(p["price"]),p["basis"],label))
            tagged[item]=p
    def open_player(e=None):
        p=tagged.get(table.identify_row(e.y) if e and e.type==tk.EventType.ButtonRelease else table.focus())
        if p is not None and d.src==source:
            d.full_attributes(s.player(d.db,source,p["n"]))
    def describe(_):
        p=tagged.get(table.focus())
        signal=p.get("signal") if p else None
        if signal:
            label,total,rate,mins,club=signal
            extra.set(f'{label}: {total} in {mins} Min. · {rate:.2f}/90 in derselben Liga.')
        elif p:
            extra.set("Rollenfit aus Attributen; kein Liga-Leistungsbonus ohne passende Stichprobe.")
        else:extra.set("")
    table.bind("<ButtonRelease-1>",open_player);table.bind("<Return>",open_player)
    table.bind("<<TreeviewSelect>>",describe)
    dropdown.bind("<<ComboboxSelected>>",draw)
    if needs:dropdown.current(0);draw()

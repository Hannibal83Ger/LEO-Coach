"""Native tactics workbench: an immutable FM baseline and a separate local draft."""

import studio_edition as edition
import hashlib
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, font as tkfont

import role_panel as rp
import scouting as s
import team_source as tm
import team_view as view
import tactics_advice as advisor
import team_plan as instructions
import instruction_view
import fm_instruction_catalog as real_catalog
import tactic_coach
import tactic_versions as versions
import zipper_theme as z
import pitch_ui
import source_status
import career_bus as bus

POS_KEYS={"TW":"gk","RV":"dr","LV":"dl","IV":"dc","LWB":"wbl","RWB":"wbr","SW":"sw",
          "DM":"dm","RM":"mr","LM":"ml","ZM":"mc","LA":"aml","RA":"amr","OM":"amc","ST":"stc"}
PHASE={"ip":"Mit Ball","oop":"Ohne Ball"}
CATEGORIES={
    "ip":("Spielaufbau","Angriff & letzte Zone","Umschalten nach Ballgewinn"),
    "oop":("Pressing & Block","Verteidigen der letzten Zone","Umschalten nach Ballverlust"),
}
UNSET="Nicht gesetzt"
MENTALITIES=(UNSET,*tm.MENTALITY.values())

def draft_key(origin,team_index,tac,source,*,boards=None):
    # A new formation is a new draft template; replacing a player never resets role edits.
    shape=[[(q["pick"],q["pos"]) for q in (boards[p] if boards is not None else tm.board(tac,p)[0])] for p in PHASE]
    identity=json.dumps([origin,team_index,source,tac["name"],tac["index"],shape],ensure_ascii=False)
    return "tactic-draft:"+hashlib.sha256(identity.encode()).hexdigest()

pitch_background=pitch_ui.paint

def source_for(d,*,save_only=False):
    row=d.db.execute("select stats from sources where id=?",(d.src,)).fetchone()
    cover=json.loads(row["stats"]) if row else {}
    d.cover=cover;d.base=cover.get("kind")=="fm27"
    data=tm.cached(d.db,d.src) if d.base else None
    if not data:
        if d.base:
            d.request_team(d.src,d.track)
        return None
    own=view.pick_team(data)
    team=data["teams"].get(own)
    if not team:
        return None
    live=d.tm_live[1] if d.tm_live and d.tm_live[0]==(d.src,own) else None
    if edition.WITH_LIVE_READER and not save_only and live and d.tm_live_enabled and (d.tm_live_on or not team["tactics"]):
        return cover,own,team,"live",live["date"],live["plans"]
    return cover,own,team,"save",cover.get("date"),sorted(team["tactics"],key=lambda x:x["index"])

def workbench_source(d):
    snapshot=source_for(d)
    if snapshot is None:return None
    cover,team_id,team,source,stamp,tactics=snapshot
    usable=[t for t in tactics if any(q["xy"] is not None for q in tm.board(t,"ip")[0])]
    return cover,team_id,team,source,stamp,usable

def mount(d,u):
    snapshot=workbench_source(d)
    top=u.frm(d.body,u.DEEP);top.pack(fill="x",pady=(0,8))
    actions=u.frm(top,u.DEEP);actions.pack(side="right",padx=12,pady=9)
    u.btn(actions,"Zur Aufstellung",lambda:d.show("Aufstellung")).pack(side="right")
    def open_lab():
        import tactic_lab
        tactic_lab.open_lab(d,u)
    u.btn(actions,"Taktik-Labor",open_lab).pack(side="right",padx=(0,5))
    identity=u.frm(top,u.DEEP);identity.pack(side="left",fill="x",expand=True,padx=14,pady=9)
    team=snapshot[2] if snapshot else None
    available=snapshot[5] if snapshot else []
    z.tag(identity,u,"TAKTIKZENTRALE  /  SPIELIDEE UND ROLLEN",accent=z.DEFENCE).pack(fill="x")
    u.lbl(identity,team["club"] if team else "Dein Taktikentwurf",18,u.FACE,bold=True).pack(fill="x")
    if not available:
        if snapshot:
            u.btn(actions,"Leo-Bericht",lambda:show_advice(d,u,snapshot[1],[],None)).pack(side="right",padx=(0,5))
        u.lbl(identity,"Aktive Formation nicht verfügbar",9,u.WARNING).pack(fill="x")
        box=z.border(u.frm(d.body,u.PANEL));box.pack(fill="x",pady=(6,0))
        u.lbl(box,"Keine Mit-/Ohne-Ball-Taktik im geladenen Stand lesbar",
              16,u.FACE,bold=True,padx=16,pady=6).pack(fill="x",pady=(8,0))
        u.lbl(box,"Die Startelf aus einem Spielbericht enthält Matchpositionen, aber keine beiden "
              "Phasen und keine Team- oder Rollenbefehle. LEO zeigt daher keine fremde Formation als deine.",
              10,u.MUTED,padx=16,pady=5,wraplength=650).pack(fill="x",pady=(0,7))
        return
    cover,team_id,team,source,stamp,tactics=snapshot
    dates,staleness,warning=source_status.labels(cover.get("date"),stamp if source=="live" else None)
    source_label={"live":"Live-Schnappschuss","save":"FM-Save"}[source]
    u.lbl(identity,dates+" · Änderungen nur im lokalen Entwurf",9,u.FACE,wraplength=620).pack(fill="x")
    if staleness and warning:u.lbl(identity,staleness,9,u.WARNING,wraplength=605).pack(fill="x")
    if not hasattr(d,"tactic_drafts"):d.tactic_drafts={}
    if not hasattr(d,"tactic_undo"):d.tactic_undo={}
    state={"phase":"ip","view":"Hinweis","idx":min(d.team_tactic,len(tactics)-1),"selected":None}
    goal=tk.StringVar(value=getattr(d,"tactical_goal",tactic_coach.GOALS[0]))
    boards={}
    draft={}
    modified=tk.StringVar()
    def load():
        tac=tactics[state["idx"]]
        key=draft_key(cover.get("loc") or d.src,team_id,tac,source)
        if key not in d.tactic_drafts:
            old=d.db.execute("select value from settings where key=?",(key,)).fetchone()
            d.tactic_drafts[key]=json.loads(old[0]) if old else {}
        state.update(tac=tac,key=key,selected=None)
        draft.clear();draft.update(d.tactic_drafts[key])
        boards.clear()
        for phase in PHASE:boards[phase]=tm.board(tac,phase)[0]
        changed()
    def changed(record=True):
        if record:d.tactic_undo.setdefault(state["key"],versions.History(draft)).add(draft)
        d.tactic_drafts[state["key"]]=dict(draft)
        modified.set(f'{len(draft)} Einträge im Entwurf' if draft else "Entwurf noch unverändert")
    source_at_open=d.src
    def save():
        if d.src!=source_at_open:
            modified.set("Spielstand gewechselt. Taktik bitte neu öffnen.");return
        with d.db:
            d.db.execute("insert or replace into settings values (?,?)",(state["key"],json.dumps(draft,ensure_ascii=False)))
        warning=bus.publish(d,bus.from_snapshot(d,source_at_open,cover,team),
                   ("Taktik","Taktikentwurf",state["key"],"Lokaler Entwurf · nicht in FM",
                    state["tac"]["name"] or "Taktikentwurf",{"Anzahl Einstellungen":len(draft),"Entwurf":dict(draft)}))
        modified.set(warning or f'Gespeichert · {len(draft)} Einträge im Entwurf')
    def instruction_put(key,val):
        if val is None:draft.pop(key,None)
        else:draft[key]=val
        changed()
    def open_catalog(level="team",q=None,linked=None):
        identities={}
        if q:
            for ph in PHASE:
                match=q if ph==state["phase"] else next((v for v in formation(ph)
                      if q["pick"] is not None and v["pick"]==q["pick"]),None)
                if match is not None:identities[ph]=(slot_key(ph,match),linked["tag"] if linked else None)
        instruction_view.open_view(d,u,team.get("game_id"),stamp,draft.get,instruction_put,save,level,state["phase"],
                                   identities=identities)
    def rewind(delta):
        target=d.tactic_undo.get(state["key"])
        value=target.move(delta) if target else None
        if value is not None:
            draft.clear();draft.update(value);changed(record=False);refresh()
            return True
        return False

    def version_window():
        key=state["key"];baseline_src=d.src
        w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO · Taktikvarianten");w.geometry("640x465")
        w.transient(d.r);w.bind("<Escape>",lambda _:w.destroy())
        u.lbl(w,"Taktikvarianten",18,bold=True,padx=12,pady=8).pack(fill="x")
        u.lbl(w,"Versionswechsel ändert nur den Entwurf. Die FM-Taktik bleibt unverändert.",
              9,u.MUTED,padx=12,pady=5).pack(fill="x")
        actions_row=u.frm(w);actions_row.pack(fill="x",padx=12,pady=6)
        name=ttk.Entry(actions_row);name.insert(0,"Neue Variante");name.pack(side="left",fill="x",expand=True,padx=4)
        notice=tk.StringVar()
        u.lbl(w,textvariable=notice,size=9,color=u.TEAL,padx=12,pady=4).pack(fill="x")
        holder=u.frm(w,u.PANEL);holder.pack(fill="both",expand=True,padx=12,pady=4)
        box=ttk.Combobox(holder,state="readonly");box.pack(fill="x",padx=6,pady=5)
        detail=tk.Text(holder,bg=u.PANEL,fg=u.INK,borderwidth=0,wrap="word",height=7)
        detail.pack(fill="both",expand=True,padx=6,pady=5)
        state2={"rows":[]}
        def put_text(message):
            detail.config(state="normal");detail.delete("1.0","end");detail.insert("end",message);detail.config(state="disabled")
        def same():
            if d.src==baseline_src and state["key"]==key:return True
            notice.set("FM-Stand gewechselt. Variantenfenster bitte neu öffnen.");return False
        def describe(k,v):
            if v is None:return "Nicht gesetzt"
            ph=k.split(":")[0]
            role=rp.catalog().get((ph,v)) if isinstance(v,str) else None
            if role:return rp.label(role)
            bits=k.split(":")
            if bits[0]=="catalog" and len(bits)>=4:
                g=next((x for x in real_catalog.groups("team" if bits[1]=="team" else "player",bits[2])
                        if x["group"]==bits[-1]),None)
                if g:
                    entry=next((x for x in g["choices"] if x["id"]==v),None)
                    if entry:return g["title"]+" · "+entry["title"]
            return str(v)
        def select(_=None):
            if not same():return
            i=box.current()
            if i<0:put_text("Noch keine Fassung gespeichert.");return
            old=json.loads(state2["rows"][i]["changes"])
            changes=versions.diff(draft,old)
            put_text("\n".join(f"{describe(k,a)} → {describe(k,b)}" for k,a,b in changes)
                     if changes else "Keine Unterschiede zum offenen Entwurf.")
        def load_versions():
            rows=versions.versions(d.db,key);state2["rows"]=rows
            box.configure(values=[f'{r["title"]} · {r["created"][:10]} · {r["id"]}' for r in rows])
            if rows:box.current(0)
            select()
        def mark():
            if not same():return
            try:versions.save(d.db,key,name.get(),draft)
            except ValueError as exc:notice.set(str(exc));return
            warning=bus.publish(d,bus.from_snapshot(d,baseline_src,cover,team),
                       ("Taktik","Taktikvariante",key+":"+name.get(),"Lokale Variante · nicht in FM",
                        name.get(),{"Anzahl Einstellungen":len(draft),"Entwurf":dict(draft)}))
            notice.set(warning or "Neue Fassung gespeichert. Vorherige Versionen bleiben erhalten.");load_versions()
        def restore_version():
            if not same() or box.current()<0:return
            old=json.loads(state2["rows"][box.current()]["changes"])
            draft.clear();draft.update(old);changed();refresh();select()
            notice.set("Version als lokaler Entwurf geöffnet.")
        def step(delta):
            if not same():return
            notice.set("Entwurf geändert." if rewind(delta) else "Keine weitere Änderung in dieser Richtung.")
            select()
        box.bind("<<ComboboxSelected>>",select)
        u.btn(actions_row,"Als neue Fassung speichern",mark,True).pack(side="right",padx=4)
        row=u.frm(w);row.pack(fill="x",padx=12,pady=6)
        u.btn(row,"Rückgängig",lambda:step(-1)).pack(side="left",padx=3)
        u.btn(row,"Wiederholen",lambda:step(1)).pack(side="left",padx=3)
        u.btn(row,"Version öffnen",restore_version,True).pack(side="right",padx=3)
        load_versions()

    u.btn(actions,"Entwurf speichern",save,True).pack(side="right",padx=(0,5))
    bar=u.frm(d.body,u.PANEL);bar.pack(fill="x",pady=(0,7))
    u.lbl(bar,"SPIELPLAN",8,z.DEFENCE,bold=True,padx=10).pack(side="left")
    sources=ttk.Combobox(bar,values=[f'{t["index"]+1:02d} · {t["name"] or "Unbenannt"}' for t in tactics],state="readonly",width=25)
    sources.pack(side="left",padx=(0,8),pady=6)
    sources.current(state["idx"])
    def switch_source(_):
        state["idx"]=sources.current();load();refresh()
    sources.bind("<<ComboboxSelected>>",switch_source)
    u.lbl(bar,textvariable=modified,size=8,color=u.MUTED).pack(side="right",padx=8)

    stage=u.frm(d.body);stage.pack(fill="both",expand=True)
    stage.rowconfigure(0,weight=1)
    stage.columnconfigure(0,minsize=142);stage.columnconfigure(1,weight=3,minsize=250)
    stage.columnconfigure(2,weight=3,minsize=270)
    navigation=z.border(u.frm(stage,u.PANEL));navigation.grid(row=0,column=0,sticky="nsew",padx=(0,7))
    center=z.border(u.frm(stage,u.PANEL));center.grid(row=0,column=1,sticky="nsew",padx=(0,7))
    side_host=z.border(u.frm(stage,u.PANEL,width=363));side_host.grid(row=0,column=2,sticky="nsew")
    side_host.pack_propagate(False)
    inspector=tk.Canvas(side_host,bg=u.PANEL,highlightthickness=0,width=258)
    scroller=ttk.Scrollbar(side_host,orient="vertical",command=inspector.yview)
    inspector.configure(yscrollcommand=scroller.set)
    scroller.pack(side="right",fill="y");inspector.pack(side="left",fill="both",expand=True)
    team_inline=u.frm(side_host,u.PANEL)
    side=u.frm(inspector,u.PANEL)
    inner=inspector.create_window(0,0,anchor="nw",window=side)
    inspector.bind("<Configure>",lambda e:inspector.itemconfigure(inner,width=e.width))
    side.bind("<Configure>",lambda _:inspector.configure(scrollregion=inspector.bbox("all")))
    def nav_caption(text):
        u.lbl(navigation,text,8,z.DEFENCE,bold=True,padx=9,pady=5).pack(fill="x")
    nav_caption("01  PLANEN")
    view_buttons={}
    u.btn(navigation,"Mannschaft",lambda:show_tab("Team"),anchor="w").pack(fill="x",padx=7,pady=(0,5))
    u.btn(navigation,"FM-Katalog",open_catalog,anchor="w").pack(fill="x",padx=7,pady=(0,5))
    u.btn(navigation,"Varianten & Verlauf",version_window,anchor="w").pack(fill="x",padx=7,pady=(0,5))
    nav_caption("02  ÜBERGABE")
    u.btn(navigation,"In FM übertragen",lambda:handoff(),anchor="w").pack(fill="x",padx=7,pady=(0,5))
    def poster():
        import tactic_poster
        fresh=cockpit_context()
        if fresh:tactic_poster.dialog(d.r,u,fresh)
    u.btn(navigation,"Whitepaper exportieren",poster,anchor="w").pack(fill="x",padx=7,pady=(0,5))
    nav_caption("03  SPIELER & ROLLEN")
    if edition.WITH_AI:
        u.btn(navigation,"Leo-Coach",lambda:coach(),True,anchor="w").pack(fill="x",padx=7,pady=(2,7))
    for name in ("Spieler","Rolle","Vergleich","Leo-Rat"):
        def mode(value=name):
            state["view"]=value;refresh()
        view_buttons[name]=u.btn(navigation,name,mode,anchor="w")
        view_buttons[name].pack(fill="x",padx=7,pady=(0,5))
    notes=u.frm(navigation,u.PANEL);notes.pack(fill="x",padx=8,pady=8)
    bb=u.frm(center,u.DEEP);bb.pack(fill="x",padx=7,pady=(7,0))
    phase_strip=u.frm(bb,u.DEEP);phase_strip.pack(fill="x",padx=6,pady=(5,2))
    sub_strip=u.frm(bb,u.DEEP);sub_strip.pack(fill="x",padx=6,pady=(0,5))
    phase_buttons={}
    for k,t in PHASE.items():
        def phase(p=k):
            state["phase"]=p;refresh()
        phase_buttons[k]=u.btn(phase_strip,t,phase)
        phase_buttons[k].pack(side="left",padx=(0,4))
    def show_tab(mode):
        state["view"]=mode
        refresh()
    section_buttons={}
    for label,mode in (("Formation","Hinweis"),("Teamanweisungen","Team")):
        b=u.btn(sub_strip,label,lambda v=mode:show_tab(v))
        b.pack(side="left",padx=(0,4));section_buttons[mode]=b
    caption=tk.StringVar()
    u.lbl(center,textvariable=caption,size=9,color=z.DEFENCE,bold=True,padx=9,pady=6).pack(fill="x")
    field=tk.Canvas(center,bg=u.DEEP,highlightthickness=0,height=225,width=230)
    field.pack(fill="both",expand=True,padx=8)
    field_hint=tk.StringVar(value="Trikot: Spieleranweisung · Position: Rolle & Slot")
    field_help=u.lbl(center,textvariable=field_hint,size=10,color=u.MUTED,padx=8,pady=6,wraplength=360,height=2)
    field_help.pack(fill="x")
    center.bind("<Configure>",lambda e:field_help.configure(wraplength=max(200,e.width-20)))
    paint_slots={}
    role_font=tkfont.Font(field,family=u.FONT,size=8,weight="bold")

    def formation(phase):
        return boards[phase]
    def pick_for(q):
        if q["pick"] is None:
            return None
        picks=state["tac"].get("live_picks",()) if source=="live" else team.get("picks",())
        matched=[p for p in picks if not p.get("bench") and q["pick"]==p["slot"]]
        return matched[0] if len(matched)==1 else None
    def slot_key(phase,q):
        # Both views must be linked by actual alignment; an unpaired OB slot is kept separately.
        return f'{phase}:{q["pick"]}' if q["pick"] is not None else f'{phase}:physical:{q["slot"]}'
    def long_role(q,phase):
        raw=q["role"]
        if not raw:return "Nicht lesbar"
        return rp.localized(phase,raw)
    def display_role(q,phase):
        chosen=draft.get(slot_key(phase,q))
        row=rp.catalog().get((phase,chosen)) if chosen else None
        return rp.label(row) if row else long_role(q,phase)
    def current_slot():
        phase=state["phase"];items=formation(phase)
        chosen=state["selected"]
        if chosen is not None:
            exact=next((q for q in items if q["pick"] is not None and ("pick",q["pick"])==chosen),None)
            if exact:return exact
            if len(chosen)==3 and chosen[1]==phase:
                return next((q for q in items if q["slot"]==chosen[2]),None)
            # If no cross-phase pairing is verified, force an explicit selection on the new pitch.
            return None
        return None
    def render_pitch(_=None):
        field.delete("all");paint_slots.clear()
        w,h=field.winfo_width(),field.winfo_height()
        if w<10 or h<10:return
        geometry=pitch_background(field,w,h)
        phase=state["phase"];sel=current_slot()
        missing=[q for q in formation(phase) if q["xy"] is None]
        if missing:
            names=[(pick_for(q) or {}).get("name") or f"Slot {q['slot']+1}" for q in missing]
            field.create_text(w/2,8,text="Position nicht übersetzt: "+", ".join(names),
                              width=max(100,w-20),anchor="n",fill=u.WARNING,font=(u.FONT,8),tags=("unknown-position",))
        if state["view"]=="Team":
            for i,text in enumerate(("ANGRIFFSDRITTEL","ÜBERGANGSDRITTEL","AUFBAUDRITTEL") if phase=="ip" else
                                     ("GEGNERISCHES DRITTEL","MITTELFELD","EIGENES DRITTEL")):
                if i:field.create_line(*geometry.xy(0,i/3),*geometry.xy(1,i/3),dash=(5,4),fill=z.MARK,tags=("zone",))
                x,y=geometry.xy(.02,i/3)
                field.create_text(x,y+7,text=text,anchor="nw",fill="#b9d1b3",font=(u.FONT,7,"bold"),tags=("zone",))
        for q in formation(phase):
            if not q["xy"]:continue
            x,y=geometry.xy(*q["xy"])
            y=min(max(22,y),h-31)
            p=pick_for(q);k=f"pos_{q['slot']}";kit=f"kit_{q['slot']}"
            paint_slots[k]=(q,"Rolle");paint_slots[kit]=(q,"Spieler")
            badge=q["pos"] or "–"
            label=p["name"].split()[-1] if p and p.get("name") and p["name"].split() else ""
            tint=z.position_color(q["pos"]) if p else z.KEEPER
            pitch_ui.player(field,x,y-10,tint,kit,selected=sel==q)
            field.create_text(x,y+7,text=label,fill=view.CREAM,font=(u.FONT,8),tags=(kit,))
            field.create_text(x,y+21,text=badge,fill=u.ACC if slot_key(phase,q) in draft else tint,
                              font=role_font,tags=(k,))
    def pitch_motion(e):
        hits=field.find_overlapping(e.x,e.y,e.x,e.y)
        active=next((paint_slots[tag] for obj in reversed(hits) for tag in field.gettags(obj) if tag in paint_slots),None)
        field.configure(cursor="hand2" if active else "")
        if active:
            q,kind=active
            field_hint.set(f'{PHASE[state["phase"]]} · {q["pos"]} · {display_role(q,state["phase"])}'
                           +(" · Spieleranweisung" if kind=="Spieler" else " · Slot"))
        else:field_hint.set("Trikot: Spieleranweisung · Position: Rolle & Slot")
    field.bind("<Motion>",pitch_motion)
    field.bind("<Leave>",lambda _:field_hint.set("Trikot: Spieleranweisung · Position: Rolle & Slot"))
    def click_pitch(e):
        hits=field.find_overlapping(e.x,e.y,e.x,e.y)
        item=next((paint_slots[tag] for obj in reversed(hits) for tag in field.gettags(obj) if tag in paint_slots),None)
        if item is None:return
        q,mode=item
        state["selected"]=("pick",q["pick"]) if q["pick"] is not None else ("physical",state["phase"],q["slot"])
        state["view"]=mode;refresh()
    field.bind("<ButtonRelease-1>",click_pitch)
    field.bind("<Configure>",render_pitch)

    def title(text):
        u.lbl(side,text,15,bold=True,padx=10,pady=6).pack(fill="x")
    def detail(text,color=None):
        u.lbl(side,text,9,color or u.MUTED,padx=10,pady=4,wraplength=267).pack(fill="x")
    def pane():
        if state["view"]=="Team":
            inspector.pack_forget();scroller.pack_forget()
            for child in team_inline.winfo_children():child.destroy()
            team_inline.pack(fill="both",expand=True)
            cockpit_instructions(team_inline,state["phase"],[],"team",compact=True)
            return
        team_inline.pack_forget()
        for child in team_inline.winfo_children():child.destroy()
        if not inspector.winfo_manager():
            scroller.pack(side="right",fill="y");inspector.pack(side="left",fill="both",expand=True)
        for w in side.winfo_children():w.destroy()
        inspector.yview_moveto(0)
        phase=state["phase"]
        mode=state["view"]
        if mode=="Leo-Rat":
            title("Was willst du erreichen?")
            pick=ttk.Combobox(side,textvariable=goal,values=tactic_coach.GOALS,state="readonly")
            pick.pack(fill="x",padx=10,pady=4)
            pick.bind("<<ComboboxSelected>>",lambda _:(setattr(d,"tactical_goal",goal.get()),pane()))
            cards=[]
            for ph in PHASE:
                for q in formation(ph):
                    # Prefer the chosen draft role, otherwise use the exact game role name if mapped.
                    k=draft.get(slot_key(ph,q))
                    r=rp.catalog().get((ph,k)) if k else next((v for (p,_),v in rp.catalog().items()
                         if p==ph and v["name"]==q["role"]),None)
                    if r:cards.append({"phase":ph,"tasks":r.get("tasks",())})
            memo=advisor.cached(d.db,d.src,team_id)
            measured=advisor.shooting(memo["own"]) if memo else None
            if measured and measured["n"]<2:measured=None
            for card in tactic_coach.suggest(goal.get(),cards,stats=measured):
                detail(card.title,u.TEAL)
                detail(card.evidence)
                detail("Ändern: "+card.change,u.INK)
                detail("Risiko: "+card.risk)
                detail("Prüfen: "+card.measure)
            detail("Das sind überprüfbare Varianten, keine nachgespielte FM-Engine.")
            return
        if mode=="Vergleich":
            title("FM-Stand ↔ Entwurf")
            if not draft:
                detail("Noch nichts geändert.")
            if "mentality" in draft:
                detail(f'Mentalität: {state["tac"]["mentality"] or "unbekannt"} → {draft["mentality"]}',u.TEAL)
            for ph in PHASE:
                for group in instructions.TEAM[ph].values():
                    for group_field,label,_ in group:
                        val=draft.get(f"team:{ph}:{group_field}")
                        if val:detail(f'{PHASE[ph]} · {label}: {val} (lokaler Entwurf)')
                for q in formation(ph):
                    ident=slot_key(ph,q)
                    if ident in draft:
                        detail(f'{PHASE[ph]} · {q["pos"]}: {long_role(q,ph)} → {display_role(q,ph)}')
                    p=pick_for(q);linked=s.player(d.db,d.src,p["n"]) if p and p.get("n") is not None else None
                    for k,label,_ in instructions.SLOT[ph]:
                        val=draft.get(instructions.role_key(ph,ident,k))
                        if val:detail(f'{PHASE[ph]} · {q["pos"]} · {label}: {val}')
                        if linked and linked["tag"]:
                            personal=draft.get(instructions.personal_key(ph,ident,linked["tag"],k))
                            if personal:detail(f'{PHASE[ph]} · {p["name"]} · {label}: {personal}')
            for k,val in draft.items():
                if not k.startswith("catalog:"):continue
                bits=k.split(":")
                family="team" if bits[1]=="team" else "player"
                entries=real_catalog.groups(family,bits[2])
                entry=next((g for g in entries if g["group"]==bits[-1]),None)
                if entry:
                    option=next((o["title"] for o in entry["choices"] if o["id"]==val),None)
                    if option:detail(f'{PHASE[bits[2]]} · {entry["title"]}: {option} ({bits[1]} · Entwurf)')
            return
        q=current_slot()
        if not q:
            z.tag(side,u,"TAKTISCHE IDENTITÄT  /  AKTUELLER STAND").pack(fill="x")
            title(state["tac"]["name"] or "Taktik ohne Namen")
            detail("Mentalität · "+(draft.get("mentality") or state["tac"].get("mentality") or "Nicht gelesen"),u.TEAL)
            for ph in PHASE:
                slots=formation(ph)
                detail(f"{PHASE[ph]} · {sum(bool(v['xy']) for v in slots)} Positionen · "
                       f"{sum(bool(v['role']) for v in slots)} Rollen lesbar")
            z.tag(side,u,"NÄCHSTER GEGNER  /  SAVE").pack(fill="x",pady=(10,0))
            try:
                match=(advisor.cached(d.db,d.src,team_id) or {}).get("next")
            except (ValueError,TypeError):
                match=None
            if match and match.get("name"):
                detail(match["name"],u.FACE)
                detail(("Heim" if match.get("home") else "Auswärts")+
                       " · "+str(match.get("date") or "Datum offen"))
            else:
                detail("Noch kein eindeutig zugeordneter Gegnerbericht.")
            z.tag(side,u,"SPIELER UND ROLLE").pack(fill="x",pady=(10,0))
            detail("Trikot: persönliche Anweisungen. Positionsplakette: Rolle und Anweisungen für den Slot.")
            detail("Formationen sind schematisch. Bewegungen und Passwege kommen nur aus einer getrennten, abgeschlossenen Aufnahme.")
            z.tag(side,u,"TAKTIK-TIPPS",accent=z.DEFENCE).pack(fill="x",pady=(12,0))
            u.btn(side,"Leo-Rat zur Taktik",lambda:(state.update(view="Leo-Rat"),refresh())).pack(anchor="w",padx=10,pady=5)
            return
        p=pick_for(q)
        linked=s.player(d.db,d.src,p["n"]) if p and p.get("n") is not None else None
        title(p["name"] if p else f'Slot {q["slot"]+1} · {q["pos"] or "?"}')
        detail(f'{PHASE[phase]} · {q["pos"] or "Position nicht lesbar"}',u.TEAL)
        detail("FM-Rolle: "+long_role(q,phase))
        if display_role(q,phase)!=long_role(q,phase):
            detail("Entwurfsrolle: "+display_role(q,phase),u.TEAL)
        ref=next((r for (ph,_),r in rp.catalog().items() if ph==phase and rp.label(r)==display_role(q,phase)),None)
        if ref and ref.get("leo_interpretation"):detail("Aufgabe: "+ref["leo_interpretation"],u.INK)
        if linked:
            u.btn(side,"Spielerprofil öffnen",lambda:d.full_attributes(linked)).pack(anchor="w",padx=10)
        identity=slot_key(phase,q)
        if mode=="Spieler":
            detail("PERSÖNLICHE SPIELERANWEISUNGEN",u.TEAL)
            u.btn(side,"Alle Spieleroptionen",lambda:open_catalog("personal",q,linked)).pack(anchor="w",padx=10,pady=3)
            if not linked or not linked["tag"]:
                detail("Kein eindeutig verknüpfter Spieler. Spieleranweisung bleibt aus; der Slot ist separat editierbar.")
                return
            detail("Nur für diesen Spieler auf diesem Slot. FM-Ausgangsanweisungen und Rollen-Sperren sind noch nicht ausgelesen.")
            return
        pos=POS_KEYS.get(q["pos"])
        options=rp.choices(phase,pos) if pos else {}
        var=tk.StringVar(value=display_role(q,phase))
        combo=ttk.Combobox(side,textvariable=var,values=list(options),state="readonly" if options else "disabled")
        combo.pack(fill="x",padx=10,pady=6)
        k=slot_key(phase,q)
        def apply_role(key):
            row=rp.catalog()[(phase,key)]
            if row["name"]==q["role"]:draft.pop(k,None)
            else:draft[k]=key
            changed();refresh()
        combo.bind("<<ComboboxSelected>>",lambda _:apply_role(options[var.get()]))
        if k in draft:
            def reset():
                draft.pop(k,None);changed();refresh()
            u.btn(side,"Rolle zurücksetzen",reset).pack(anchor="w",padx=10)
        if linked and options:
            attrs=rp.attributes(linked["raw"])
            candidates=[(v,label,key) for label,key in options.items()
                        if (v:=rp.fit(attrs,phase,key)) is not None]
            if candidates:
                score,label,key=max(candidates)
                winning=rp.catalog()[(phase,key)]
                detail(f'Leo: {label} · {score:.1f}/20',u.TEAL)
                detail(winning.get("leo_interpretation") or "Vorschlag nach den Attributen im Save, kein Matchnachweis.")
                if label!=var.get():
                    u.btn(side,"In Entwurf übernehmen",lambda:apply_role(key),True).pack(anchor="w",padx=10,pady=3)
                detail("Rollenfit aus Save-Attributen. Keine simulierte Wirkung.")
        detail("POSITIONSANWEISUNGEN · LOKALER ENTWURF",u.TEAL)
        u.btn(side,"Alle Positionsoptionen",lambda:open_catalog("position",q)).pack(anchor="w",padx=10,pady=3)
        detail("Gilt für den Slot, unabhängig vom Spieler. Rollen-Sperren aus dem Spiel sind nicht verifiziert.")

    def advise():
        context=[]
        for phase in PHASE:
            for q in formation(phase):
                p=pick_for(q)
                if not p or not p.get("name"):continue
                linked=s.player(d.db,d.src,p["n"]) if p.get("n") is not None else None
                change=rp.catalog().get((phase,draft.get(slot_key(phase,q))))
                context.append({"name":p["name"],"tag":linked["tag"] if linked else None,
                    "phase_label":PHASE[phase],"pos":q["pos"],"role":q["role"],
                    "draft":rp.label(change) if change else None,
                    "note":change.get("leo_interpretation") if change else None})
        setting_notes=[]
        for ph in PHASE:
            for fields in instructions.TEAM[ph].values():
                for field,label,_ in fields:
                    if value:=draft.get(f"team:{ph}:{field}"):
                        setting_notes.append(f"{PHASE[ph]} · {label}: {value}")
        show_advice(d,u,team_id,context,stamp,setting_notes)

    u.btn(actions,"Leo-Bericht",advise).pack(side="right",padx=(0,5))

    starting_source=d.src
    def cockpit_context():
        if d.src!=starting_source:
            return None
        context={"phases":{},"changes":[],
                 "club":team["club"],"name":state["tac"]["name"] or "Taktikentwurf",
                 "baseline_id":state["key"],"career":str(cover.get("loc") or d.src)+":"+str(team_id),
                 "source":source_label,
                 "date":stamp,"brief":advisor.cached(d.db,d.src,team_id)}
        stats=(context["brief"] or {}).get("players",{})
        for ph in PHASE:
            entries=[]
            for q in formation(ph):
                p=pick_for(q)
                linked=s.player(d.db,d.src,p["n"]) if p and p.get("n") is not None else None
                rec=next(((k,r) for (phase,k),r in rp.catalog().items() if phase==ph and r["name"]==q["role"]),None)
                draft_role=draft.get(slot_key(ph,q))
                effective=rp.catalog().get((ph,draft_role)) if draft_role else (rec[1] if rec else None)
                fitness=base_fit=None;recommendation=None
                if linked:
                    attributes=rp.attributes(linked["raw"])
                    current_key=draft_role or (rec[0] if rec else None)
                    if current_key:fitness=rp.fit(attributes,ph,current_key)
                    if rec:base_fit=rp.fit(attributes,ph,rec[0])
                    pos=POS_KEYS.get(q["pos"])
                    if pos:
                        candidates=[(v,label,k) for label,k in rp.choices(ph,pos).items()
                                    if (v:=rp.fit(attributes,ph,k)) is not None]
                        if candidates:
                            val,label,k=max(candidates)
                            if fitness is None or val>fitness+.2:
                                r=rp.catalog()[(ph,k)]
                                recommendation={"key":k,"label":label,"score":val,"why":r.get("leo_interpretation")}
                fm_role=long_role(q,ph) if q["role"] else None
                changed_role=rp.label(effective) if draft_role and effective else None
                league=stats.get(str(linked["tag"])) if linked else None
                if league and league["name"]!=linked["name"]:league=None
                entries.append({"slot":q["slot"],"pair":q["pick"],"xy":q["xy"],"pos":q["pos"],"name":p["name"] if p else None,
                                "fm_role":fm_role,"draft_role":changed_role,"changed":bool(changed_role),
                                "base_fit":base_fit,"new_fit":fitness,"recommendation":recommendation,
                                "league_stats":league,"tasks":list(effective.get("tasks",[])) if effective else []})
                if changed_role:
                    context["changes"].append(f'{PHASE[ph]} · {q["pos"]} / Slot {q["slot"]+1}: {fm_role or "unbekannt"} → {changed_role}')
                for field,label,_ in instructions.SLOT[ph]:
                    value=draft.get(instructions.role_key(ph,slot_key(ph,q),field))
                    if value:context["changes"].append(f'{PHASE[ph]} · {q["pos"]} / Slot {q["slot"]+1} · {label}: {value}')
                    if linked and linked["tag"]:
                        value=draft.get(instructions.personal_key(ph,slot_key(ph,q),linked["tag"],field))
                        if value:context["changes"].append(f'{PHASE[ph]} · {linked["name"]} · {label}: {value}')
            context["phases"][ph]=entries
            for fields in instructions.TEAM[ph].values():
                for field,label,_ in fields:
                    if value:=draft.get(f"team:{ph}:{field}"):
                        context["changes"].append(f"{PHASE[ph]} · {label}: {value}")
        if draft.get("mentality"):
            context["changes"].append(f'Mentalität: {state["tac"]["mentality"] or "unbekannt"} → {draft["mentality"]}')
        for k,value in draft.items():
            if not k.startswith("catalog:"):continue
            bits=k.split(":")
            if len(bits)<4:continue
            family="team" if bits[1]=="team" else "player"
            if bits[2] not in PHASE:continue
            entry=next((v for v in real_catalog.groups(family,bits[2]) if v["group"]==bits[-1]),None)
            if entry:
                option=next((v["title"] for v in entry["choices"] if v["id"]==value),None)
                if option:context["changes"].append(f'{PHASE[bits[2]]} · {entry["title"]}: {option} ({bits[1]})')
        return context
    def cockpit_change(ph,slot,key):
        q=next((q for q in formation(ph) if q["slot"]==slot),None)
        r=rp.catalog().get((ph,key))
        if not q or not r or POS_KEYS.get(q["pos"]) not in r["positions"]:return
        instruction_put(slot_key(ph,q),key if r["name"]!=q["role"] else None)
        if actions.winfo_exists():refresh()
    def cockpit_slot(ph,slot):
        if not actions.winfo_exists():
            d.show("Taktik")
            d.r.lift()
            return
        q=next((q for q in formation(ph) if q["slot"]==slot),None)
        if q:
            state["selected"]=("pick",q["pick"]) if q["pick"] is not None else ("physical",ph,slot)
            state["view"]="Rolle";state["phase"]=ph;d.r.lift();refresh()
    def cockpit_instructions(parent,phase,linked,scope,compact=False):
        baseline=state["key"]
        def usable():return d.src==starting_source and state["key"]==baseline
        identities={}
        for ph,entry in linked:
            slot=next((v for v in formation(ph) if v["slot"]==entry["slot"]),None)
            if slot is None:continue
            p=pick_for(slot)
            profile=s.player(d.db,d.src,p["n"]) if p and p.get("n") is not None else None
            identities[ph]=(slot_key(ph,slot),profile["tag"] if profile else None)
        def put(key,value):
            if usable():
                instruction_put(key,value)
                if actions.winfo_exists() and state["view"]!="Team":refresh()
        subject=next((q["name"] for _,q in linked if q["name"]),None)
        mental=(state["tac"]["mentality"],MENTALITIES)
        registry=getattr(d,"tactic_floaters",None)
        if registry is None:registry=d.tactic_floaters={}
        def persist():
            if usable():save()

        def floaters(request):
            specs=([request] if request else [(p,"team") for p in PHASE]+
                    ([(p,"personal") for p in PHASE] if identities else []))
            for p,level in specs:
                token=(baseline,p,level,identities.get(p) if level!="team" else None)
                old=registry.get(token)
                if old is not None and old.winfo_exists():
                    old.lift();continue
                popup=registry[token]=tk.Toplevel(d.r,bg=u.BG)
                title={"team":"Team","personal":"Spieler","position":"Position / Rolle"}[level]
                popup.title(f'LEO · {title} · {PHASE[p]}')
                sw,sh=popup.winfo_screenwidth(),popup.winfo_screenheight()
                width=max(375,min(600,(sw-36)//2))
                height=max(300,min(650,(sh-128)//2))
                x=12+(p=="oop")*(width+8);y=12+(level!="team")*(height+46)
                popup.geometry(f"{width}x{height}+{x}+{y}");popup.minsize(360,270)
                pin=tk.BooleanVar(value=False)
                toolbar=u.frm(popup,u.PANEL);toolbar.pack(fill="x",padx=8,pady=(4,0))
                ttk.Checkbutton(toolbar,text="Immer im Vordergrund",variable=pin,
                    command=lambda w=popup,v=pin:w.attributes("-topmost",bool(v.get()))).pack(side="left")
                def cleanup(event,key=token,w=popup):
                    if event.widget==w and registry.get(key)==w:registry.pop(key,None)
                popup.bind("<Destroy>",cleanup,add="+")
                popup.bind("<Escape>",lambda _,w=popup:w.destroy())
                instruction_view.open_view(d,u,team.get("game_id"),stamp,
                    lambda k:draft.get(k) if usable() else None,put,persist,level,p,parent=popup,
                    identities=identities,mental=mental,subject=subject if level!="team" else team["club"],
                    fixed=True)
        return instruction_view.open_view(d,u,team.get("game_id"),stamp,
                    lambda k:draft.get(k) if usable() else None,put,persist,scope,phase,parent=parent,
                    identities=identities,mental=mental,subject=subject if scope!="team" else None,detach=floaters,compact=compact)

    def handoff():
        import tactic_handoff
        phases={}
        for ph in PHASE:
            phases[ph]=[]
            for q in formation(ph):
                p=pick_for(q)
                player=s.player(d.db,d.src,p["n"]) if p and p.get("n") is not None else None
                phases[ph].append({"key":slot_key(ph,q),"slot":q["slot"],"pair":q["pick"],"pos":q["pos"],
                    "player":p["name"] if p else None,"tag":player["tag"] if player else None,
                    "fm_role":long_role(q,ph)})
        document=tactic_handoff.prepare({"name":state["tac"]["name"],"club":team["club"],"date":stamp,
                    "source":source_label,"phases":phases},draft)
        tactic_handoff.show(d,u,document)
    def coach():
        if not edition.WITH_AI:return
        import coach_studio,leo_ai
        def facts():
            fresh=cockpit_context()
            if not fresh:return coach_studio.chat_data(d,module="Taktik")
            focused=current_slot()
            notes={"Phase":PHASE[state["phase"]],"Ansicht":state["view"]}
            if focused:notes["Position"]=focused["pos"]
            return coach_studio.chat_data(d,module="Taktik",extra={"Taktik-Fokus":notes,
                "Änderungen im Entwurf":fresh["changes"][:12]})
        leo_ai.open_chat(d,u,facts,prompts=(("Eine Änderung prüfen","Welche eine taktische Änderung würdest du jetzt testen und woran erkenne ich die Wirkung?"),))
    def wide():
        import tactics_cockpit
        tactics_cockpit.open_cockpit(d,u,cockpit_context,pitch_background,cockpit_change,cockpit_slot,advise,save,cockpit_instructions)
    u.btn(actions,"Taktik-Cockpit",wide,True).pack(side="right",padx=(0,5))
    field.bind("<Double-Button-1>",lambda _:wide())

    def refresh():
        for k,b in phase_buttons.items():b.configure(bg=z.DEFENCE if k==state["phase"] else u.EDGE,fg=z.BG if k==state["phase"] else u.INK)
        for k,b in view_buttons.items():b.configure(bg=u.ACC if k==state["view"] else u.EDGE,fg=u.DARK if k==state["view"] else u.INK)
        for k,b in section_buttons.items():b.configure(bg=u.ACC if k==("Team" if state["view"]=="Team" else "Hinweis") else u.EDGE,fg=u.DARK if k==("Team" if state["view"]=="Team" else "Hinweis") else u.INK)
        for w in notes.winfo_children():w.destroy()
        u.lbl(notes,PHASE[state["phase"]].upper(),8,u.TEAL,bold=True).pack(fill="x")
        u.lbl(notes,"FM-Stand bleibt\nunverändert.",8,u.MUTED).pack(fill="x")
        caption.set(("ZONENÜBERSICHT" if state["view"]=="Team" else "FORMATION")+"  /  "+PHASE[state["phase"]].upper())
        render_pitch();pane()
    load();refresh()


def show_advice(d,u,team,slots,stamp,setting_notes=()):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / Taktikbericht");w.geometry("780x540");w.transient(d.r)
    w.bind("<Escape>",lambda _:w.destroy())
    u.lbl(w,"Leos Taktikbericht",21,bold=True,padx=15,pady=10).pack(fill="x")
    lead=tk.StringVar(value="Lese den Spielplan, Matchberichte und die aktuelle Liga-Leistung …")
    u.lbl(w,textvariable=lead,size=10,color=u.MUTED,padx=15,pady=5,wraplength=730).pack(fill="x")
    box=u.frm(w,u.PANEL);box.pack(fill="both",expand=True,padx=15,pady=(5,8))
    page=tk.Text(box,wrap="word",bg=u.PANEL,fg=u.INK,borderwidth=0,font=(u.FONT,11),padx=10,pady=8,state="disabled")
    scroll=ttk.Scrollbar(box,orient="vertical",command=page.yview);page.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");page.pack(side="left",fill="both",expand=True)
    page.tag_configure("section",foreground=u.TEAL,font=(u.FONT,11,"bold"),spacing1=7)
    def copy():
        d.r.clipboard_clear();d.r.clipboard_append(page.get("1.0","end-1c"));btn.configure(text="Kopiert ✓")
    btn=u.btn(w,"Bericht kopieren",copy,True,state="disabled")
    btn.pack(anchor="e",padx=15,pady=(0,10))
    source,path=d.src,d.track
    def render(data):
        result=advisor.briefing(data,slots,stamp)
        if setting_notes:
            result.insert(-1,("Teamplan im Entwurf","; ".join(setting_notes)+". Nicht als ausgelesene FM-Einstellung bestätigt."))
        lead.set("Befund und Empfehlung getrennt · Nur lokal")
        page.configure(state="normal");page.delete("1.0","end")
        for heading,text in result:
            page.insert("end",heading+"\n","section")
            page.insert("end",text+"\n\n")
        page.configure(state="disabled")
        btn.configure(state="normal")
    existing=advisor.cached(d.db,source,team)
    if existing is not None:
        render(existing);return
    if not path:
        lead.set("Die lokale .fm-Datei ist nicht erreichbar.");return
    if getattr(d,"advice_busy",False):
        lead.set("Ein Bericht wird bereits gelesen. Das laufende Fenster bleibt verfügbar.");return
    d.advice_busy=True
    result=queue.Queue()
    def work():
        try:result.put((advisor.collect(d.root,source,team,path),None))
        except Exception as exc:
            result.put((None,str(exc).replace(str(path),"[Spielstand]")[:180] if isinstance(exc,ValueError) else type(exc).__name__))
    threading.Thread(target=work,daemon=True).start()
    def poll():
        try:data,err=result.get_nowait()
        except queue.Empty:
            d.r.after(180,poll);return
        d.advice_busy=False
        if not w.winfo_exists():return
        if err:lead.set("Der Bericht konnte nicht gelesen werden: "+err)
        elif d.src!=source:lead.set("Der Spielstand hat gewechselt. Öffne den Bericht für den neuen Stand erneut.")
        else:render(data)
    d.r.after(180,poll)

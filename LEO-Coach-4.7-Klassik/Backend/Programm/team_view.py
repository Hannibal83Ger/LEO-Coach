"""Native matchboard. Positions are schematic and the original save stays read-only."""

import studio_edition as edition
import json
import tkinter as tk
import time
from tkinter import ttk, simpledialog

import role_panel as rp
import scouting as s
import team_source as tm
import lineup_pick
import career_bus as bus

import zipper_theme as z
import pitch_ui
import source_status
from zipper_theme import PITCH, GRASS, MARK, FACE as CREAM
LABELS={"managed_clubs":"Betreuter Verein","clubs":"Vereine","players":"Spieler",
        "tactics":"Taktiken","selections":"Auswahlen"}

def pick_team(data):
    owned=[k for k,t in data["teams"].items() if t["own"]]
    return owned[0] if len(owned)==1 else None

def mount(d, u, data):
    if d.team_selected not in data["teams"]:
        d.team_selected=pick_team(data)
    team=data["teams"].get(d.team_selected)
    page_src=d.src
    livekey=(d.src,d.team_selected)
    live=d.tm_live[1] if edition.WITH_LIVE_READER and d.tm_live_on and d.tm_live and d.tm_live[0]==livekey else None
    def rebuild():
        d.show("Aufstellung")
    def other():
        name=simpledialog.askstring("Verein ansehen","Vereinsname oder Teil davon",parent=d.r)
        if not name or not name.strip():
            return
        search=s.fold(name.strip())
        matches=sorted(((k,t) for k,t in data["teams"].items() if search in s.fold(t["club"])),
                       key=lambda item:(s.fold(item[1]["club"])!=search,s.fold(item[1]["club"])))
        win=tk.Toplevel(d.r,bg=u.BG);win.title("LEO / Mannschaft auswählen");win.geometry("510x380");win.transient(d.r)
        u.lbl(win,"Verein aus diesem Spielstand",17,bold=True).pack(fill="x",padx=15,pady=(12,5))
        u.lbl(win,f"{len(matches)} Treffer · Auswahl ist nur eine Ansicht in LEO",10,u.MUTED).pack(fill="x",padx=15)
        area=u.frm(win);area.pack(fill="both",expand=True,padx=15,pady=8)
        lb=tk.Listbox(area,bg=u.PANEL,fg=u.INK,borderwidth=0,highlightthickness=0,selectbackground=u.ACC,
                      selectforeground=u.DARK,font=(u.FONT,11),yscrollcommand=lambda a,b:scroll.set(a,b))
        scroll=ttk.Scrollbar(area,orient="vertical",command=lb.yview)
        scroll.pack(side="right",fill="y");lb.pack(side="left",fill="both",expand=True)
        for k,t in matches:
            lb.insert("end",t["club"]+(" · Eigener Verein" if t["own"] else "")+" · Team "+k)
        if matches:
            lb.selection_set(0)
        def select(*_):
            if d.src!=page_src:
                win.destroy();return
            if lb.curselection():
                d.team_selected=matches[lb.curselection()[0]][0]
                d.team_tactic=0;d.team_overlay=False;d.team_pick_mode=None;d.tm_live_on=False;d.tm_live_error=None
                win.destroy();rebuild()
        u.btn(win,"Ansehen",select,True,state="normal" if matches else "disabled").pack(anchor="e",padx=15,pady=(0,12))
        lb.bind("<Double-1>",select);lb.bind("<Return>",select);win.bind("<Escape>",lambda _:win.destroy())

    header=u.frm(d.body,u.DEEP);header.pack(fill="x",pady=(0,9))
    actions=u.frm(header,u.DEEP);actions.pack(side="right",padx=13,pady=8)
    u.btn(actions,"Verein ansehen",other,state="normal" if data["teams"] else "disabled").pack(side="right",padx=(5,0))
    u.btn(actions,"Daten prüfen",lambda:diagnostics(d,u,data,team)).pack(side="right")
    controls=u.frm(d.body);controls.pack(fill="x",pady=(0,7))
    if team and team["own"]:
        def save_mode():
            d.tm_live_on=False;d.tm_live_error=None;d.team_tactic=0;rebuild()
        if edition.WITH_LIVE_READER:
            u.btn(controls,"Aus laufendem FM lesen" if d.tm_live_busy is None else "FM wird gelesen …",
                  lambda:d.read_live_team(team),True,state="normal" if d.tm_live_busy is None else "disabled").pack(side="left")
        if live:
            u.btn(controls,"Zum Save",save_mode).pack(side="left",padx=(5,0))
        if edition.WITH_LIVE_READER:
            u.btn(controls,"Live pausieren" if d.tm_live_enabled else "Live fortsetzen",d.live_switch).pack(side="left",padx=(5,0))
        if d.tm_live_error:
            u.lbl(controls,d.tm_live_error,9,u.WARNING,wraplength=365).pack(side="left",padx=8)
        elif live:
            u.lbl(controls,"Live-Schnappschuss · Kaderattribute aus dem Save",8,u.MUTED).pack(side="left",padx=8)
        else:
            u.lbl(controls,"Nur lesen · keine Änderungen im Spiel",8,u.MUTED).pack(side="left",padx=8)
    identity=u.frm(header,u.DEEP);identity.pack(side="left",fill="x",expand=True,padx=15,pady=8)
    label=team["club"] if team else "Kein eigener Verein erkannt"
    z.tag(identity,u,"MATCHBOARD  /  KADER UND ROLLEN").pack(fill="x")
    u.lbl(identity,label,19,u.FACE,bold=True).pack(fill="x")
    subtitle=("Eigener Verein · " if team["own"] else "Vereinsansicht · ") if team else ""
    stamp,stand_note,warning=source_status.labels(d.cover.get("date"),live.get("date") if live else None)
    u.lbl(identity,subtitle+stamp,10,u.FACE,wraplength=730).pack(fill="x")
    if stand_note:
        u.lbl(identity,stand_note,9,u.WARNING if warning else u.MUTED,wraplength=690).pack(fill="x")
    if warning and live:
        u.btn(actions,"Neueren Save auswählen",d.choose).pack(side="right",padx=(4,0))
    if not team:
        msg=("Für diesen Save ist kein betreuter Verein lesbar. Über „Verein ansehen“ kannst du einen registrierten Kader öffnen."
             if not data["managed"] else "Der Save enthält keine eindeutige erste Mannschaft. Wähle einen Verein zur Ansicht.")
        u.lbl(d.body,msg,11,u.MUTED,bg=u.PANEL,padx=16,pady=18,wraplength=620).pack(fill="x")
        return

    rows={}
    if team["players"]:
        ids=tuple(dict.fromkeys(team["players"]))
        for offset in range(0,len(ids),500):
            batch=ids[offset:offset+500]
            for row in d.db.execute("select n,name,position,age,ca,raw from players where src=? and n in ("+
                                    ",".join("?" for _ in batch)+")",(d.src,*batch)):
                rows[row["n"]]=row
    start={p["slot"]:p for p in team["picks"] if not p["bench"]}
    bench={p["slot"]:p for p in team["picks"] if p["bench"]}
    tactics=live["plans"] if live else sorted(team["tactics"],key=lambda q:q["index"])
    # Do not silently attach historical players to a different formation.
    # An unreadable active tactic gets a standalone same-match schematic instead.
    if not live:
        tactics=[t for t in tactics if any(q["xy"] is not None for q in tm.board(t,"ip")[0])]
    history=None;history_board=[];history_players={};history_profiles={};history_wait=False
    if team["own"] and (not tactics or not start):
        import analysis_data
        from saved_lineup_view import latest,open_window,board as historical_board
        report=analysis_data.cache(d.db,d.src,d.team_selected)
        history=latest((report or {}).get("games",[]))
        history_wait=report is None and hasattr(d,"background_data_center")
        if history:
            u.btn(actions,"Letzte belegte Startelf",lambda:open_window(d,u,history)).pack(side="right",padx=5)
        u.btn(actions,"Zu den Spielberichten",lambda:d.show("Spielanalyse")).pack(side="right",padx=5)
        if history and not tactics:
            history_board,history_players=historical_board(history)
            ids=tuple(str(q["uid"]) for q in history_players.values())
            if ids:
                from collections import Counter
                candidates=list(d.db.execute(
                    "select n,name,tag from players where src=? and tag in ("+",".join("?" for _ in ids)+")",
                    (d.src,*ids)))
                hits=Counter(str(row["tag"]) for row in candidates)
                exact={(str(row["tag"]),row["name"]):row["n"] for row in candidates if hits[str(row["tag"])]==1}
                history_profiles={i:exact.get((str(q["uid"]),q["name"])) for i,q in history_players.items()}
    if live:
        bench={}
        active=min(d.team_tactic,len(tactics)-1)
        start={p["slot"]:p for p in tactics[active]["live_picks"]}
    proposal={};reserve={}
    if not hasattr(d,"lineup_rules"):d.lineup_rules={}
    pick_note=tk.StringVar()
    mode=tk.StringVar(value=next((k for k,v in lineup_pick.MODES.items() if v==d.team_pick_mode),"Beste Elf"))
    def live_health():
        newest=d.tm_live[1] if d.tm_live and d.tm_live[0]==livekey and d.tm_live_enabled else None
        if not newest or d.tm_live_error or time.time()-newest.get("at_epoch",0)>130:
            return {}
        return newest.get("fitness",{})
    def rule_key():
        index=d.team_tactic
        if d.src!=page_src or d.team_selected!=livekey[1] or not 0<=index<len(tactics):return None
        tactic=tactics[index]
        return (d.cover.get("loc") or page_src,team.get("game_id") or livekey[1],index,
                tuple((slot,tuple(fields)) for slot,fields in lineup_pick.requirements(tactic)[0]))
    def rule_setting(key):
        import hashlib
        return "lineup-rules:"+hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()
    def stored_rules(key):
        if key is None:return None
        if key not in d.lineup_rules:
            d.lineup_rules[key]=None
            row=d.db.execute("select value from settings where key=?",(rule_setting(key),)).fetchone()
            if row:
                try:
                    import lineup_constraints
                    raw=json.loads(row[0])
                    d.lineup_rules[key]=lineup_constraints.Rules({int(k):int(v) for k,v in raw["locks"].items()},
                        frozenset(raw["excluded"]),frozenset(raw["bank"]),int(raw["min_u21"]),
                        int(raw["bench_size"]),dict(raw["preferences"]))
                except (KeyError,ValueError,TypeError):
                    pass
        return d.lineup_rules[key]
    def compute(prospective=None):
        proposal.clear();reserve.clear()
        if not d.team_pick_mode or not tactics:return
        try:
            rules=prospective if prospective is not None else stored_rules(rule_key())
            got,paired=lineup_pick.choose(tactics[d.team_tactic],rows.values(),d.team_pick_mode,
                       live_health(),(p["n"] for p in start.values()),rules=rules,details=reserve)
        except ValueError as e:
            d.team_pick_mode=None
            if prospective is not None:raise
            pick_note.set(str(e))
            return
        proposal.update(got)
        caveats=[]
        if d.team_pick_mode=="young":
            caveats.append(f'{sum(p["age"] is not None and p["age"]<=23 for p in got.values())} U23; übrige Slots nach Fit')
        if d.team_pick_mode=="veteran":
            caveats.append(f'{sum(p["age"] is not None and p["age"]>=28 for p in got.values())} ab 28; Alter als Erfahrungsnähe')
        if d.team_pick_mode=="fresh":caveats.append("nur Spieler mit Live-Kondition")
        if rules:caveats.append(f"{reserve.get('u21',0)} U21 · {len(reserve.get('bank',[]))} Bank")
        if not paired:caveats.append("nur Mit-Ball-Zuordnung belastbar")
        elif any(not p.get("condition") for p in got.values()) and not live_health():
            caveats.append("Verfügbarkeit in FM prüfen")
        if any((p.get("bans") or 0)>0 for p in got.values()):
            caveats.append("mögliche Sperre im Wettbewerb prüfen")
        pick_note.set(f'{len(got)}/11 vorgeschlagen'+(" · "+" · ".join(caveats) if caveats else ""))
    def record_proposal():
        if not proposal or not d.team_pick_mode:return
        current=bus.from_snapshot(d,page_src,d.cover,team)
        if current is None:return
        board={q["slot"]:q["pos"] for q in tm.board(tactics[d.team_tactic],"ip")[0]}
        rows=[{"Slot":slot+1,"Spielername":p["name"],"Spielerindex im Save":p["n"],
               "Position mit Ball":board.get(slot)} for slot,p in sorted(proposal.items())]
        warning=bus.publish(d,current,("Aufstellung","Aufstellungsvorschlag","startelf",
                    "Lokale Berechnung · nicht in FM angewendet",pick_note.get(),
                    {"Modus":mode.get(),"Startelf":rows,"Bank besetzt":len(reserve.get("bank",[]))}))
        if warning:pick_note.set(pick_note.get()+" · "+warning)
    def select_mode():
        d.team_pick_mode=lineup_pick.MODES[mode.get()]
        compute()
        if d.team_pick_mode:d.team_tab="picks"
        record_proposal()
        update_pick_tab();fill(d.team_tab);paint()
    def rule_window():
        if not tactics:return
        import lineup_rules_view,lineup_constraints
        key=rule_key()
        def apply(value):
            if rule_key()!=key:raise ValueError("Die Formation hat gewechselt. Vorgaben dort neu öffnen.")
            old_mode=d.team_pick_mode
            d.team_pick_mode=lineup_pick.MODES[mode.get()]
            if value is not None:
                try:compute(value)
                except ValueError:
                    d.team_pick_mode=old_mode;compute()
                    raise
                d.lineup_rules[key]=value
                saved={"locks":value.locks,"excluded":sorted(value.excluded),"bank":sorted(value.bank),
                       "min_u21":value.min_u21,"bench_size":value.bench_size,"preferences":value.preferences}
                with d.db:d.db.execute("insert or replace into settings values (?,?)",(rule_setting(key),json.dumps(saved)))
            else:
                d.lineup_rules[key]=None
                with d.db:d.db.execute("delete from settings where key=?",(rule_setting(key),))
                compute()
            current=bus.from_snapshot(d,page_src,d.cover,team)
            warning=bus.publish(d,current,("Aufstellung","Aufstellungsregeln",rule_setting(key),
                         "Lokale Vorgaben · nicht in FM", "Vorgaben gespeichert" if value else "Vorgaben zurückgesetzt",
                         {"Regeln":saved if value is not None else {}, "Fixierungen":len(value.locks) if value else 0,
                          "U21-Mindestzahl":value.min_u21 if value else 0}))
            if warning:pick_note.set(warning)
            record_proposal()
            update_pick_tab();fill("picks");paint()
        lineup_rules_view.open_rules(d,u,rows.values(),lineup_pick.requirements(tactics[d.team_tactic])[0],
                 stored_rules(key) or lineup_constraints.Rules(),apply)
    def restore():
        d.team_pick_mode=None;proposal.clear();pick_note.set("")
        warning=bus.publish(d,bus.from_snapshot(d,page_src,d.cover,team),
                 ("Aufstellung","Aufstellungsvorschlag","startelf","Lokaler Reset",
                  "Vorschlag zurückgesetzt · Ansicht zeigt die FM-Auswahl",{"Startelf":[]}))
        if warning:pick_note.set(warning)
        update_pick_tab();fill("picks");paint()
    def visible():
        return proposal if d.team_pick_mode else start
    pitchlist={}
    pitchdetails={}
    role_lookup={}
    stage=u.frm(d.body);stage.pack(fill="both",expand=True)
    stage.columnconfigure(0,weight=6,minsize=405);stage.columnconfigure(1,weight=4,minsize=255)
    stage.rowconfigure(0,weight=1)
    left=z.border(u.frm(stage,u.PANEL));left.grid(row=0,column=0,sticky="nsew",padx=(0,8))
    right=z.border(u.frm(stage,u.PANEL));right.grid(row=0,column=1,sticky="nsew")

    def get_player(n):
        return s.player(d.db,d.src,n) if n is not None else None
    def open_player(n):
        d.clear_tip()
        d.full_attributes(get_player(n))
    def hover(n,x,y):
        key=("team",n) if n is not None else None
        if key==d.hover_id:
            return
        d.clear_tip()
        if key is None:
            return
        d.hover_id=key
        def delayed():
            d.tip_after=None
            if d.pname=="Aufstellung" and d.hover_id==key:
                p=get_player(n)
                if p:
                    d.preview_player(p,x,y)
        d.tip_after=d.r.after(365,delayed)

    z.tag(left,u,"FORMATION  /  STARTELF UND ROLLEN").pack(fill="x")
    chooser=u.frm(left,u.PANEL);chooser.pack(fill="x",padx=10,pady=(7,4))
    u.lbl(chooser,"FORMATION",8,u.TEAL,bold=True).pack(side="left",padx=(0,8))
    combo=ttk.Combobox(chooser,values=[f'{p["index"]+1:02d} · {p["name"] or "Unbenannt"}' for p in tactics],
                       state="readonly" if tactics else "disabled",width=28)
    combo.pack(side="left",fill="x",expand=True)
    if tactics:
        d.team_tactic=max(0,min(d.team_tactic,len(tactics)-1));combo.current(d.team_tactic)
    quick=u.frm(left,u.PANEL);quick.pack(fill="x",padx=10,pady=(0,4))
    pick_mode=ttk.Combobox(quick,values=list(lineup_pick.MODES),textvariable=mode,state="readonly" if tactics else "disabled",width=24)
    pick_mode.pack(side="left",padx=(0,4),fill="x",expand=True)
    u.btn(quick,"Elf vorschlagen",select_mode,True,state="normal" if tactics else "disabled").pack(side="left")
    back=u.btn(quick,"FM-Auswahl",restore)
    back.pack(side="left",padx=(4,0))
    u.btn(left,"Vorgaben & Bank",rule_window,state="normal" if tactics else "disabled").pack(anchor="w",padx=10,pady=(0,4))
    u.lbl(left,textvariable=pick_note,size=8,color=u.TEAL,wraplength=415).pack(fill="x",padx=10)
    tabs=u.frm(left,u.PANEL);tabs.pack(fill="x",padx=10,pady=(0,5))
    choices={}
    for phase,text in (("combined","Kombiniert"),("ip","Mit Ball"),("oop","Ohne Ball")):
        def change(p=phase):
            d.team_phase=p;paint()
        choices[phase]=u.btn(tabs,text,change,state="normal" if tactics else "disabled")
        choices[phase].pack(side="left",padx=(0,4))
    overlay=tk.BooleanVar(value=d.team_overlay)
    def toggle():
        d.team_overlay=overlay.get();paint()
    if not live and len(tactics)>1 and start:
        opt=tk.Checkbutton(tabs,text="Auswahl überlagern",variable=overlay,command=toggle,
                           bg=u.PANEL,fg=u.INK,activebackground=u.PANEL,font=(u.FONT,9),bd=0,highlightthickness=0)
        opt.pack(side="right")
    info=tk.StringVar()
    caveat=tk.StringVar()
    player_detail=tk.StringVar()
    combined_hint="Über eine Position fahren: vollständige Rollen im Klartext."
    u.lbl(left,textvariable=info,size=9,color=u.TEAL).pack(fill="x",padx=10,pady=(0,4))
    field=z.border(tk.Canvas(left,bg=PITCH,height=250,width=400),MARK)
    field.pack(fill="both",expand=True,padx=10)
    strip=u.lbl(left,textvariable=player_detail,size=10,color=u.TEAL,bold=True,wraplength=540,height=2)
    u.lbl(left,textvariable=caveat,size=8,color=u.MUTED,wraplength=400).pack(fill="x",padx=10,pady=(4,6))
    def selected(_):
        d.team_tactic=max(0,combo.current())
        if live:
            start.clear();start.update({p["slot"]:p for p in tactics[d.team_tactic]["live_picks"]})
        compute();update_pick_tab();fill(d.team_tab);paint()
    combo.bind("<<ComboboxSelected>>",selected)

    def paint(_=None):
        d.clear_tip()
        field.delete("all");pitchlist.clear();pitchdetails.clear();role_lookup.clear()
        if not strip.winfo_manager():strip.pack(fill="x",padx=10,pady=(0,5))
        player_detail.set(combined_hint)
        for phase,b in choices.items():
            b.configure(bg=u.ACC if phase==d.team_phase else u.EDGE,fg=u.DARK if phase==d.team_phase else u.INK)
        w,h=field.winfo_width(),field.winfo_height()
        if w<10 or h<10:
            return
        geometry=pitch_ui.paint(field,w,h)
        if history_board:
            name=f'{history.get("opponent") or "Gegner unbekannt"} · {history.get("date") or "Datum offen"}'
            info.set(f'Historische Startelf · {name} · {len(history_players)}/11 belegt')
            player_detail.set("Matchpositionen aus dem Bericht · Mauszeiger für den Namen")
            caveat.set("Schematisch · keine aktuelle Formation, Rollen oder MB/OB-Zuordnung.")
            for q in history_board:
                if q["xy"] is None:continue
                pick=history_players[q["slot"]]
                x,y=geometry.xy(*q["xy"]);y=max(24,min(y,h-31))
                tag=f'historical_{q["slot"]}'
                tint=z.position_color(q["pos"])
                pitch_ui.player(field,x,y,tint,tag)
                field.create_text(x,y+15,text=pick["name"].split()[-1],fill=u.FACE,
                                  font=(u.FONT,8,"bold"),tags=(tag,))
                field.create_text(x,y+28,text=pick["position"],fill=tint,font=(u.FONT,7,"bold"),tags=(tag,))
                mins=pick["minutes"]
                pitchdetails[tag]=f'{pick["name"]} · Matchposition {pick["position"]}'+(f" · {mins} Min." if mins is not None else "")
                n=history_profiles.get(q["slot"])
                if n is not None:pitchlist[tag]=n;role_lookup[n]=pitchdetails[tag]
            return
        if not tactics:
            msg="Spielberichte werden geprüft …" if history_wait else "Keine gespeicherte Taktik lesbar"
            field.create_text(w/2,h/2,text=msg,fill=CREAM,font=(u.FONT,13,"bold"))
            read_failed = (data.get("status",{}).get("tactics") or {}).get("error") and team["own"]
            info.set("Aktive Aufstellung und Taktik in diesem Save nicht lesbar." if read_failed else "Keine gespeicherte Formation belegt.")
            caveat.set("Der Kader und die Spielberichte bleiben verfügbar. Historische Startelf ≠ aktuelle Aufstellung.")
            return
        tac=tactics[d.team_tactic]
        combined=d.team_phase=="combined"
        phase="ip" if combined else d.team_phase
        board,permutation=tm.board(tac,phase)
        oop, _=tm.board(tac,"oop") if combined else ([],False)
        defending={q["pick"]:q for q in oop if q["pick"] is not None}
        active_start=visible()
        annotated=bool(active_start) and (d.team_pick_mode or live or len(tactics)==1 or overlay.get())
        def role_label(q,ph):
            r=q.get("role") if q else None
            return rp.localized(ph,r)
        if combined:
            info.set(f'Mit Ball auf dem Feld · ohne Ball direkt darunter · {len(defending)}/11 Slots verknüpft')
        else:
            info.set("  ·  ".join(filter(None,[tac["mentality"],f'{sum(bool(q["xy"]) for q in board)}/{len(board)} Positionen',
                                            f'{sum(bool(q["role"]) for q in board)}/{len(board)} Rollen lesbar'])))
        incomplete=sum(x["xy"] is None for x in board)
        note="Schematische Positionen, keine Laufwege."
        if combined and not permutation:
            note+=" Zuordnung ohne Ball nicht lesbar."
        if incomplete:
            note+=f" {incomplete} unbekannte Slots nicht eingezeichnet."
        if d.team_pick_mode:
            note+=" Leo-Vorschlag, nicht in FM übernommen."
        elif live:
            note+=" Aus dem laufenden FM gelesen. Keine Bankdaten, keine Match-Telemetrie."
        elif start:
            if phase=="oop" and not permutation:
                note+=" Zuordnung ohne Ball nicht lesbar."
            elif annotated:
                note+=" Spieler nach Save-Slots zugeordnet; aktive Taktik unbekannt."
            else:
                note+=" Auswahl separat: aktive Taktik unbekannt."
        caveat.set(note)
        for slot in board:
            if slot["xy"] is None:continue
            x,y=geometry.xy(*slot["xy"])
            y=min(max(24,y),h-44 if combined else h-30)
            pick=active_start.get(slot["pick"]) if annotated else None
            role=role_label(slot,phase) or "Rolle nicht lesbar"
            name=(pick["name"] or "").split()[-1] if pick and (pick["name"] or "").split() else slot["pos"]
            k=f'pitch_{slot["slot"]}'
            if pick and pick["n"] is not None:pitchlist[k]=pick["n"]
            tint=z.position_color(slot["pos"]) if pick else z.KEEPER
            pitch_ui.player(field,x,y,tint,k)
            field.create_text(x,y+15,text=name,fill=u.FACE,font=(u.FONT,8,"bold"),tags=(k,))
            other=defending.get(slot["pick"]) if combined else None
            no_ball=role_label(other,"oop") or "Rolle nicht lesbar"
            other_pos=(other.get("pos") if other else None) or "?"
            phase_label="MB" if combined or phase=="ip" else "OB"
            badge=f'{phase_label} {slot["pos"]}'+(f"  /  OB {other_pos}" if combined else "")
            field.create_text(x,y+28,text=badge,fill=tint,font=(u.FONT,7,"bold"),tags=(k,))
            detail=f'{name}   |   '+("Mit Ball" if phase_label=="MB" else "Ohne Ball")+f': {slot["pos"]} · {role}'
            if combined:detail+=f'   |   Ohne Ball: {other_pos} · {no_ball}'
            pitchdetails[k]=detail
            if pick and pick["n"] is not None:
                role_lookup[pick["n"]]=detail
    def pitch_id(e):
        hits=field.find_overlapping(e.x,e.y,e.x,e.y)
        return next((pitchlist[t] for item in reversed(hits) for t in field.gettags(item) if t in pitchlist),None)
    field.bind("<Configure>",paint)
    def motion(e):
        n=pitch_id(e);field.configure(cursor="hand2" if n is not None else "")
        hint=next((pitchdetails[t] for item in reversed(field.find_overlapping(e.x,e.y,e.x,e.y))
                   for t in field.gettags(item) if t in pitchdetails),combined_hint)
        if player_detail.get()!=hint:player_detail.set(hint)
        hover(n,e.x_root,e.y_root)
    def leave(_):
        d.clear_tip()
        player_detail.set("Matchpositionen aus dem Bericht" if history_board else combined_hint)
    field.bind("<Motion>",motion);field.bind("<Leave>",leave)
    def open_player_overlay(event):
        n=pitch_id(event)
        if n is None:return
        d.clear_tip()
        import analysis_data
        from fm_retained_maps import load as map_load
        from analysis_actor_overlay import open_overlay
        doc=analysis_data.cache(d.db,d.src,d.team_selected)
        if not doc or not doc.get("games"):
            from tkinter import messagebox
            messagebox.showinfo("Spieler-Overlay","Zuerst im Data Center gespeicherte Spielberichte lesen.",parent=d.r)
            return
        pin=getattr(d,"analysis_fixture_pin",None)
        games=doc["games"]
        if history_board:
            game=next((m for m in games if m.get("key")==history.get("key")),None)
            if game is None:return
        else:
            game=next((m for m in games if pin==(d.src,tuple(m["key"]))),
                      next((m for m in games if m.get("retained_events")),games[0]))
        try:packet=map_load(d.root,d.src,game)
        except (OSError,ValueError,TypeError,KeyError):packet=None
        p=dict(get_player(n) or {})
        aliases=[int(k) for k,v in team.get("live_players",{}).items()
                 if str(k).isdecimal() and isinstance(v,(list,tuple)) and len(v)==2
                 and v[0]==n and v[1]==p.get("name")]
        uid=aliases[0] if len(aliases)==1 else None
        if uid is None:
            raw=str(p.get("tag") or "")
            if raw.isdecimal():uid=int(raw)
        def ask(study):
            if not edition.WITH_AI:return
            from coach_studio import chat_data
            import leo_ai
            leo_ai.open_chat(d,u,lambda:chat_data(d,module="Spielanalyse",extra=study))
        open_overlay(d,u,game,packet,coach=ask if edition.WITH_AI else None,preferred=(uid,p.get("name")))
    field.bind("<ButtonRelease-1>",lambda e:open_player(pitch_id(e)))
    field.bind("<ButtonRelease-3>",open_player_overlay)
    u.lbl(chooser,"Rechtsklick aufs Trikot: Match-Overlay",8,u.MUTED,padx=5).pack(side="right")
    field.after_idle(lambda:paint() if field.winfo_exists() else None)

    z.tag(right,u,"KADER  /  AUSWAHL UND ERSATZBANK").pack(fill="x")
    role_box=u.frm(right,u.DEEP);role_box.pack(side="bottom",fill="x",padx=8,pady=(2,8))
    z.tag(role_box,u,"ROLLEN IM KLARTEXT").pack(fill="x")
    roles_text=tk.StringVar(value="Feld oder Kaderzeile auswählen, um vollständige Rollen zu lesen.")
    role_label=u.lbl(role_box,textvariable=roles_text,size=10,color=u.FACE,padx=10,pady=8,wraplength=330)
    role_label.pack(fill="x")
    role_box.bind("<Configure>",lambda e:role_label.configure(wraplength=max(180,e.width-20)))
    player_detail.trace_add("write",lambda *_:roles_text.set(player_detail.get()))
    tools=u.frm(right,u.PANEL);tools.pack(fill="x",padx=8,pady=(7,4))
    toggles={}
    if history_board:d.team_tab="picks"
    for key,text in (("squad",f"Kader {len(rows)}"),("picks",f"Auswahl {len(start)}/11")):
        toggles[key]=u.btn(tools,text,lambda k=key:fill(k));toggles[key].pack(side="left",padx=(0,4))
    def update_pick_tab():
        prefix="Vorschlag" if d.team_pick_mode else "Auswahl"
        toggles["picks"].configure(text=(f"Historisch {len(history_players)}/11" if history_board
                                          else f"{prefix} {len(visible())}/11"))
        back.configure(state="normal" if d.team_pick_mode else "disabled")
    right_info=tk.StringVar()
    u.lbl(right,textvariable=right_info,size=8,color=u.MUTED,wraplength=245).pack(fill="x",padx=8,pady=(0,5))
    table_area=u.frm(right,u.PANEL);table_area.pack(fill="both",expand=True,padx=8,pady=(0,8))
    tr=ttk.Treeview(table_area,columns=("name","code","role","value"),show="headings",selectmode="browse",height=6)
    scroll=ttk.Scrollbar(table_area,orient="vertical",command=tr.yview)
    tr.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");tr.pack(side="left",fill="both",expand=True)
    for k,w,stretch in (("name",166,True),("code",75,False),("role",220,True),("value",69,False)):
        tr.column(k,width=w,minwidth=43,stretch=stretch,anchor="e" if k=="value" else "w")
    tr.heading("role",text="Rolle · Mit Ball")
    def table_width(e):
        columns=("name","code","role","value") if e.width>=520 else ("name","code","value")
        if tuple(tr.cget("displaycolumns"))!=columns:tr.configure(displaycolumns=columns)
    tr.bind("<Configure>",table_width)
    tablelist={}
    def tr_id(e):
        if tr.identify_region(e.x,e.y)=="cell":
            return tablelist.get(tr.identify_row(e.y))
    def roster_hover(e):
        n=tr_id(e)
        if n in role_lookup:roles_text.set(role_lookup[n])
        hover(n,e.x_root,e.y_root)
    tr.bind("<Motion>",roster_hover)
    tr.bind("<Leave>",lambda _:d.clear_tip())
    tr.bind("<MouseWheel>",lambda _:d.clear_tip())
    tr.bind("<ButtonRelease-1>",lambda e:open_player(tr_id(e)))
    tr.bind("<Return>",lambda _:open_player(tablelist.get(tr.focus())))
    tr.bind("<<TreeviewSelect>>",lambda _:roles_text.set(role_lookup.get(tablelist.get(tr.focus()),combined_hint)))
    tr.tag_configure("section",background=u.EDGE,foreground=u.TEAL)
    tr.tag_configure("zebra",background=u.DEEP)
    def insert(name,code="",value="",n=None,note=False,role=""):
        row=tr.insert("","end",values=(name,code,role,value),tags=("section",) if note else ("zebra",) if len(tablelist)%2 else ())
        if n is not None:
            tablelist[row]=n
    def fill(key):
        d.clear_tip()
        d.team_tab=key
        for k,b in toggles.items():
            b.configure(bg=u.ACC if k==key else u.EDGE,fg=u.DARK if k==key else u.INK)
        tr.delete(*tr.get_children());tablelist.clear()
        tr.heading("name",text="Spieler")
        tr.heading("code",text="Pos." if key=="squad" else "Slot")
        tr.heading("value",text="CA" if key=="squad" else ("Fit" if d.team_pick_mode else ""))
        formation=tm.board(tactics[d.team_tactic],"ip")[0] if tactics else []
        roles={q["slot"]:rp.localized("ip",q["role"]) for q in formation}
        can_link=bool(d.team_pick_mode or live or len(tactics)==1 or overlay.get())
        picks_by_player={q["n"]:roles.get(i) for i,q in visible().items() if q.get("n") is not None} if can_link else {}
        if key=="squad":
            right_info.set("Im Save für die erste Mannschaft registriert.")
            if not rows:
                insert("Kein Kader lesbar",note=True)
            for row in sorted(rows.values(),key=lambda r:r["name"].casefold()):
                order=[k for k in rp.POSITIONS if k in rp.natural(row["position"])]
                pos=rp.POSITIONS[order[0]].split(" · ")[0]+(" +" if len(order)>1 else "") if order else "—"
                insert(row["name"],pos,u.display(row["ca"]),row["n"],role=picks_by_player.get(row["n"]) or "—")
        else:
            if history_board:
                right_info.set("Historische Starter aus demselben Spielbericht. Keine aktive FM-Auswahl.")
                tr.heading("code",text="Matchpos.")
                tr.heading("value",text="Min.")
                for i,p in history_players.items():
                    insert(p["name"],p["position"],u.display(p["minutes"]),history_profiles.get(i))
                return
            if d.team_pick_mode:
                right_info.set("Lokaler Vorschlag · Rollenfit /20 · keine Übernahme ins Spiel.")
                for i in range(11):
                    p=proposal.get(i)
                    insert(p["name"] if p else "Position offen",i+1,round(p["fit"],1) if p else "",
                           p["n"] if p else None,role=roles.get(i) or "—")
                if reserve:
                    insert("VORGESCHLAGENE BANK",note=True)
                    for p in reserve["bank"]:
                        insert(p["name"],"Bank","/".join(str(k+1) for k in p["covers"]),p["n"])
                    if reserve["uncovered"]:
                        insert("Auf der Bank nicht abgedeckt: "+", ".join(str(k+1) for k in reserve["uncovered"]),note=True)
                return
            right_info.set("Auswahl im Live-Schnappschuss · Bank nicht ausgelesen." if live else
                           "Gespeicherte Picks · nicht die bestätigte Elf des nächsten Spiels.")
            if not start and not bench:
                insert("Keine Auswahl lesbar",note=True)
                return
            insert("STARTELF",note=True)
            for i in range(11):
                p=start.get(i)
                insert((p["name"] or "Spieler nicht aufgelöst") if p else "—",i+1,n=p["n"] if p else None,
                       role=(roles.get(i) or "—") if live or len(tactics)==1 or overlay.get() else "—")
            if not live:
                insert("GESPEICHERTE BANK",note=True)
                for i,p in sorted(bench.items()):
                    insert(p["name"] or "Spieler nicht aufgelöst",i+1,n=p["n"])
    compute();update_pick_tab();fill(d.team_tab)
    if history_wait:
        d.background_data_center(livekey,team,d.cover)
        def pending():
            if d.pname!="Aufstellung" or (d.src,d.team_selected)!=livekey:return
            if getattr(d,"dc_done",None)==livekey:
                rebuild()
            elif getattr(d,"dc_loading",None) is not None:
                stage.after(500,pending)
        if getattr(d,"dc_done",None)!=livekey and getattr(d,"dc_loading",None) is not None:
            stage.after(500,pending)

def diagnostics(d,u,data,team):
    text=[f"LEO FM27 Studio {s.VERSION} / Aufstellung",
          f"Build: {d.cover.get('build') or 'unbekannt'} · Save-Datum: {d.cover.get('date') or 'unbekannt'}"]
    if data.get("schemas"):
        text.append("Save-Formate: "+", ".join(f"{key}={value}" for key,value in data["schemas"].items()))
    for k,item in data["status"].items():
        failure = " · ".join(item[field] for field in ("error","reason","where") if item.get(field))
        text.append(LABELS[k]+": "+(failure if failure else f'{item["rows"]} Datensätze · {item["warnings"]} Warnungen'))
    if team:
        text.append(f'Erste Mannschaft: {len(team["players"])} registrierte Spieler · {len(team["tactics"])} Taktiken')
        text.append(f'Auswahl: {sum(not p["bench"] for p in team["picks"])} Starter · '
                    f'{sum(p["bench"] for p in team["picks"])} Bank · '
                    f'{sum(p["n"] is not None for p in team["picks"])} Spielerprofile verknüpft')
        for q in team["tactics"]:
            ip,valid=tm.board(q,"ip");oop,_=tm.board(q,"oop")
            text.append(f'Taktik {q["index"]+1}: Positionen MB {sum(bool(v["xy"]) for v in ip)}/{len(ip)}, '
                        f'OB {sum(bool(v["xy"]) for v in oop)}/{len(oop)} · '
                        f'Rollen MB {sum(bool(v["role"]) for v in ip)}, OB {sum(bool(v["role"]) for v in oop)} · '
                        f'OB-Zuordnung {"lesbar" if valid else "nicht lesbar"}')
    text.append("Keine Dateipfade oder Personennamen enthalten.")
    value="\n".join(text)
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / Aufstellung / Datenprüfung");w.geometry("640x425");w.transient(d.r)
    u.lbl(w,"Was steckt im Save?",19,bold=True).pack(fill="x",padx=14,pady=(13,5))
    out=tk.Text(w,wrap="word",bg=u.PANEL,fg=u.INK,font=(u.FONT,10),relief="flat",padx=10,pady=8)
    out.pack(fill="both",expand=True,padx=14,pady=(0,8));out.insert("1.0",value);out.configure(state="disabled")
    def copy():
        d.r.clipboard_clear();d.r.clipboard_append(value);button.configure(text="Kopiert ✓")
    button=u.btn(w,"Diagnose kopieren",copy,True);button.pack(anchor="e",padx=14,pady=(0,10))

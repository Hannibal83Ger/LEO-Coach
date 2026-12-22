"""Shared source panel for tactic and lineup pages; no silent cache fallback."""
import tkinter as tk
from tkinter import ttk
from classic_data41 import context
import tactic_save_fallback as sf
import manual_tactics as mt
import astra_tactic_candidates as astra
from datetime import datetime
def pitch_area(parent,u,positions):
    c=tk.Canvas(parent,bg="#0B141D",width=480,height=350,highlightthickness=0)
    c.pack(fill="both",expand=True,padx=10,pady=(8,10))
    def paint(event):
        w,h=event.width,event.height
        c.delete("all")
        ph=min(h-34,(w-32)*105/68);pw=ph*68/105
        if min(ph,pw)<22:return
        x=(w-pw)/2;y=(h-ph)/2
        p=lambda px,py:(x+pw*px,y+ph*py)
        field="#15352B";stripe="#173A2E";chalk="#83A99C"
        c.create_rectangle(*p(0,0),*p(1,1),fill=field,width=0,tags="pitch")
        for i in range(0,10,2):
            c.create_rectangle(*p(0,i/10),*p(1,(i+1)/10),fill=stripe,width=0,tags="pitch")
        def rect(a,b,cx,dy):
            c.create_rectangle(*p(a,b),*p(cx,dy),outline=chalk,width=1,tags="pitch")
        rect(0,0,1,1)
        c.create_line(*p(0,.5),*p(1,.5),fill=chalk,width=1,tags="pitch")
        radius=ph*.087
        cx,cy=p(.5,.5)
        c.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,outline=chalk,tags="pitch")
        c.create_oval(cx-2,cy-2,cx+2,cy+2,fill=chalk,outline="",tags="pitch")
        for a,b,lo,hi,g0,g1 in ((0,.157,0,.052,-.015,0),(.843,1,.948,1,1,1.015)):
            rect(.204,a,.796,b);rect(.365,lo,.635,hi);rect(.446,g0,.554,g1)
        for z in positions:
            xx,yy=p(z["x"],z["y"])
            name=z.get("name") or ""
            role=z.get("role") or z.get("position") or ""
            shirt=z.get("number")
            width=min(113,max(48,pw*.24))
            right=min(w-5,max(width+5,xx+width/2));left=right-width
            top=min(h-38,max(3,yy-13));mid=(left+right)/2
            c.create_oval(xx-3,yy-3,xx+3,yy+3,fill="#7FE3CC",outline="",tags="player")
            c.create_rectangle(left,top,right,top+34,fill="#172833",outline="#5EA496",tags="player")
            c.create_rectangle(left,top,right,top+3,fill="#62E6CD",outline="",tags="player")
            name_text=((str(shirt)+"  ") if shirt else "")+name
            if len(name_text)>17:name_text=name_text[:16]+"…"
            if len(role)>19:role=role[:18]+"…"
            c.create_text(mid,top+13,text=name_text or role or "Position",fill="#F0FCFA",font=("Segoe UI",8,"bold"),tags="player")
            if name_text and role:
                c.create_text(mid,top+26,text=role,fill="#9CC9BE",font=("Segoe UI",7),tags="player")
    c.bind("<Configure>",paint)
    return c

TACTIC_TABS=(("Taktik: Mit Ball","Mit Ball","Angriffsformation und Rollen"),
             ("Taktik: Ohne Ball","Ohne Ball","Defensivformation und Rollen"),
             ("Taktik: Teamanweisungen","Team","Mentalität und Mannschaftsanweisungen"),
             ("Taktik: Spieleranweisungen","Spieler","Individuelle Anweisungen"),
             ("Taktik: Standards","Standards","Ecken, Freistöße und Einwürfe"))

def mount(d,u,page):
    is_tactic=page=="Taktik"
    head=u.frm(d.body,u.DEEP);head.pack(fill="x",pady=(0,8))
    def refresh():d.show(page)
    u.lbl(head,"TAKTIK  /  MIT & OHNE BALL" if is_tactic else "AUFSTELLUNG  /  STARTELF & BANK",
          12,u.TEAL,bold=True,padx=12,pady=9).pack(side="left")
    from role_synergy41 import popup_for_snapshot
    u.btn(head,"Rollen-Synergien",lambda:popup_for_snapshot(d,u,"tactics"),True).pack(side="right",padx=8)
    banner=u.frm(d.body,u.PANEL);banner.pack(fill="x",padx=8,pady=(0,4))
    historical=True
    snapshot=None
    rows={}
    ctx=context(d,allow_unindexed=True)
    doc=ctx[0] if ctx else None
    club=(ctx[3] or "Betreuter Verein") if ctx else None
    cached=doc is not None
    error=None if cached else "Kein bestätigter Save-Puffer. Speicher in FM und aktualisiere in LEO; kein Live-Abgleich."
    if historical:
        if doc:
            label=f"{club}  ·  Save vom {doc['source']['game_date']}  ·  FM {doc['source']['build']}  ·  nicht aktuell"
            if cached:
                captured=datetime.fromisoformat(doc["source"]["captured_at"]).astimezone().strftime("%d.%m.%Y %H:%M:%S")
                label=f"{club}  ·  Save vom {doc['source']['game_date']}  ·  übernommen {captured}  ·  kein Live-Stand"
            tactics=doc["tactics"]
            writable_root=getattr(d,"root",None)
            marked=mt.selected(writable_root,doc) if writable_root else None
            if is_tactic and tactics:
                default_index=tactics.index(marked) if marked is not None else 0
                same_archive=getattr(d,"archive_tactic_key",None)==mt.snapshot_id(doc)
                i=min(getattr(d,"archive_tactic_index",default_index) if same_archive else default_index,len(tactics)-1)
                k=ttk.Combobox(banner,state="readonly",values=tuple(t["identity"]["native_name"] for t in tactics),width=62)
                k.current(i);k.pack(fill="x",padx=10,pady=4)
                def choose(event):
                    d.archive_tactic_key=mt.snapshot_id(doc)
                    d.archive_tactic_index=event.widget.current()
                    refresh()
                k.bind("<<ComboboxSelected>>",choose)
                tactic=tactics[i]
                is_marked=marked is not None and mt.tactic_id(marked)==mt.tactic_id(tactic)
                if writable_root and len(tactics)>1:
                    manual=tk.BooleanVar(master=banner,value=is_marked)
                    def set_active():
                        mt.choose(writable_root,doc,tactic,manual.get())
                        d.archive_tactic_key=mt.snapshot_id(doc)
                        d.archive_tactic_index=i
                        refresh()
                    tk.Checkbutton(banner,text="Diese Taktik ist aktiv (meine Auswahl)",variable=manual,
                                   command=set_active,bg=u.PANEL,fg=u.INK,selectcolor=u.DEEP,
                                   activebackground=u.PANEL,activeforeground=u.INK).pack(anchor="w",padx=8)
                active_label=f"{marked['identity']['native_name']} (manuell markiert)" if marked else "Nicht bestätigt"
                from astra_roles.adapter import individual_candidates,position_roles
                decoded=individual_candidates(tactic,doc["source"],doc["team"])
                rows=sf.tactics_rows(tactic)
                line=mt.lineup(tactic,doc) if is_marked else {}
                for name,phase in (("Taktik: Mit Ball","mb"),("Taktik: Ohne Ball","ob")):
                    info=rows[name]
                    translated=position_roles(decoded,phase,mt.visible_roles(tactic,doc["source"]["build"],phase))
                    source_slots={x[phase+"_slot"]+1:x["mb_slot"]+1 for x in tactic["display"]["slots_by_mb_identity"]}
                    raw_roles={x[phase+"_slot"]+1:x[phase]["role_raw"] for x in tactic["display"]["slots_by_mb_identity"]}
                    for slot in info["slots"]:
                        k0=slot["slot"]
                        role,evidence=translated[k0]
                        slot["role"]=role or f"Unübersetzt (Rohwert {raw_roles[k0]})"
                        native=next(x[phase] for x in tactic["display"]["slots_by_mb_identity"] if x[phase+"_slot"]+1==k0)
                        flags=[str(n) for n in (20,21) if native["position_mask_raw"] & (1<<n)]
                        notes=[evidence] if evidence else []
                        if flags:notes.append("Separates Flag: "+", ".join(flags)+" (Deutung offen)")
                        if not native["positions"] or not any(x.get("de") for x in native["positions"]):
                            codes=", ".join(str(x["code"]) for x in native["positions"])
                            if codes:slot["position"]="Position roh "+codes
                        if notes:slot["notes"]=" · ".join(notes)
                        if n:=line.get(source_slots[k0]):slot["name"]=n
                    info["values"]["Aktive Taktik"]=active_label
                    info["values"]["Startelf in dieser Taktik"]="Gespeicherte Picks · manuelle Taktikzuordnung" if line else "Nicht zugeordnet"
                teamview=rows["Taktik: Teamanweisungen"]["values"]
                style=tactic["native_record"]["unknown"].get("style_code")
                if style==0x4E554C4C:
                    teamview["Stilcode"]="0x4E554C4C (NULL); wahrscheinlich individuell, nicht bestätigt"
                guesses=astra.hypotheses(tactic,doc["source"]["build"])
                if guesses:
                    teamview["Testzuordnung"]="Astra / FMMatchLens. Rohwerte und bestätigte Werte bleiben getrennt."
                    for candidate in guesses:
                        if candidate["candidates"]:
                            phase_label="MB" if candidate["phase"]=="ip" else "OB"
                            bits=", ".join(str(bit) for bit in candidate["bits"])
                            teamview[f"⚑ {phase_label}: {candidate['title']}"]=f"{astra.display_label(candidate)} (Bits {bits})"
                player_view=rows["Taktik: Spieleranweisungen"]["values"]
                if any(r["anweisungen_hypothese"] for r in decoded["slots"]):
                    player_view["Testzuordnung"]="Slotwerte und vermutete Rollenvorgaben; keine belegte persönliche Spieleranweisung."
                for r in decoded["slots"]:
                    phase_label=r["phase"].upper()
                    for group, value in r["anweisungen_hypothese"].items():
                        player_view[f"⚑ {phase_label} Slot {r['slot']+1}: {group}"]=f"{' / '.join(value['kandidaten'])} ({value['art']})"
                if cached:
                    t=tactics[i]
                    rows["Taktik: Teamanweisungen"]["values"].update({
                        f"Anweisung {x['offset']:02} (Rohwert)": x["value"]
                        for x in t["display"]["team_instruction_values_by_offset"] if x["offset"]!=2})
                    rows["Taktik: Spieleranweisungen"]["values"].update({
                        f"Slot {x['mb_slot']+1}, {phase.upper()}": str(x[phase]["individual_instruction_units_raw"])
                        for x in t["display"]["slots_by_mb_identity"] for phase in ("mb","ob")})
                    rows["Taktik: Standards"]={"heading":"Gespeicherte Teamstandards","values":{
                        "Datensätze":len(doc["standards"]),
                        "Zuordnung":"Nicht einer aktiven Taktik zugeordnet",
                        "Lesestatus":doc["standards_error"] or "Rohdaten gespeichert"}}
            elif not is_tactic:
                rows=sf.team_rows(doc)
                rows["Aufstellung"]["values"]["Aktive Taktik"]=(marked["identity"]["native_name"]+" (manuell markiert)") if marked else "Nicht bestätigt"
            else:
                error="Keine gespeicherten Taktiken in dieser Revision."
        else:
            label=(club or "Verein nicht erkannt")+"  ·  Save-Puffer nicht verbunden"
            rows={}
    u.lbl(banner,label,10,u.TEAL if doc or snapshot else u.MUTED,bold=True,padx=10,pady=4).pack(fill="x")
    if error:u.lbl(banner,error,9,u.MUTED,padx=10,pady=3,wraplength=950).pack(fill="x")
    if historical and not doc:return
    notebook=ttk.Notebook(d.body);notebook.pack(fill="both",expand=True,padx=8,pady=(6,8))
    for screen,title,desc in (TACTIC_TABS if is_tactic else (("Aufstellung","Kader","Startelf, Bank, Fitness und Verfügbarkeit"),)):
        row=rows.get(screen,{})
        panel=u.frm(notebook);notebook.add(panel,text=title)
        u.lbl(panel,row.get("heading") or desc,15,u.FACE,bold=True,padx=12,pady=4).pack(fill="x")
        area=u.frm(panel);area.pack(fill="both",expand=True,padx=8,pady=(4,8))
        people=tuple(row.get("slots",row.get("starters",())))
        known=[x for x in people if "x" in x and "y" in x]
        field=u.frm(area,u.DEEP);field.pack(side="left",fill="both",expand=True,padx=(0,8))
        subtitle=(("Save: schematische Positionen, manuelle Taktikzuordnung" if any(x.get("name") for x in known) else "Save: schematische Positionen, ohne Spielerzuordnung") if historical and known else f"{len(known)} bestätigte Spielfeldpositionen") if known else "Keine bestätigten Spielfeldpositionen"
        u.lbl(field,subtitle,9,u.MUTED,padx=10,pady=5).pack(fill="x")
        pitch_area(field,u,known)
        details=u.frm(area,u.PANEL);details.pack(side="left",fill="both",expand=True)
        u.lbl(details,"ANGABEN AUS DEM SAVE",9,u.TEAL,bold=True,padx=8,pady=6).pack(fill="x")
        if not row:
            u.lbl(details,"Für diesen Bereich liegen keine bestätigten Save-Daten vor.",10,u.MUTED,
                  padx=8,pady=5,wraplength=280).pack(fill="x")
        table=ttk.Treeview(details,columns=("wert","details"),show="headings",height=11)
        table.heading("wert",text="Bereich");table.heading("details",text="Beobachtung")
        table.column("wert",width=114,minwidth=90);table.column("details",width=220,minwidth=140)
        sc=ttk.Scrollbar(details,orient="vertical",command=table.yview);sc.pack(side="right",fill="y")
        table.configure(yscrollcommand=sc.set);table.pack(side="left",fill="both",expand=True)
        if not is_tactic and not people:
            table.insert("","end",values=("Startelf","Nicht bestätigt"))
        if not is_tactic and not row.get("bench"):
            table.insert("","end",values=("Bank","Nicht bestätigt"))
        if not is_tactic and not row.get("values"):
            for name in ("Fitness","Verfügbarkeit"):table.insert("","end",values=(name,"Nicht bestätigt"))
        for group,listed in (("Taktikslot" if is_tactic else "Startelf",people),("Bank",row.get("bench",()))):
            for x in listed:
                desc=" · ".join(y for y in (x.get("name"),x.get("position"),x.get("role"),x.get("notes")) if y)
                table.insert("","end",values=(f"{group} {x['slot']}",desc or "Weitere Details fehlen"))
        table.tag_configure("experimental",foreground="#C48722")
        for k,v in row.get("values",{}).items():
            table.insert("","end",values=(k,"Nicht ablesbar" if v is None else str(v)),
                         tags=("experimental",) if k.startswith("⚑") or k=="Testzuordnung" else ())
    return notebook

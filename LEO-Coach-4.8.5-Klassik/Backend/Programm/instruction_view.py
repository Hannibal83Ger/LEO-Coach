"""Native view of option catalog, verified in-match values, and local alternatives."""
import queue
import threading
import tkinter as tk
from tkinter import ttk

import fm_instruction_catalog as real
import tactic_help as helptext

def open_view(d,u,club,stamp,get,put,save,mode="team",phase="ip",slot=None,tag=None,
              *,parent=None,identities=None,mental=None,subject=None,detach=None,fixed=False,compact=False):
    if parent is None:
        old=getattr(d,"instructions_window",None)
        if old is not None and old.winfo_exists():old.destroy()
        w=d.instructions_window=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / FM-Anweisungskatalog")
        w.geometry("1020x710");w.minsize(720,440);w.transient(d.r);w.bind("<Escape>",lambda _:w.destroy())
    else:
        w=u.frm(parent,u.PANEL);w.pack(fill="both",expand=True)
    if identities is None:
        identities={phase:(slot,tag)} if slot is not None else {}
    h=u.frm(w,u.DEEP);h.pack(fill="x",padx=8,pady=(8,5))
    l=u.frm(h,u.DEEP);l.pack(side="left",fill="x",expand=True,padx=10,pady=7)
    heading=({"team":"Team","personal":"Spieler","position":"Position / Rolle"}[mode]+" · "+
             ("Mit Ball" if phase=="ip" else "Ohne Ball")) if fixed else ("Teamanweisungen" if compact and mode=="team" else "Taktische Anweisungen")
    u.lbl(l,heading,17,u.FACE,bold=True).pack(fill="x")
    u.lbl(l,subject or "FM-Iststand · lokaler Entwurf",9,"#cae0c3").pack(fill="x")
    if parent is None:u.btn(h,"Entwurf speichern",save,True).pack(side="right",padx=8)
    phase_var=tk.StringVar(value="Mit Ball" if phase=="ip" else "Ohne Ball")
    scope=tk.StringVar(value={"team":"Mannschaft","position":"Position / Rolle","personal":"Persönlich"}.get(mode,"Mannschaft"))
    status=tk.StringVar(value="FM-Istwerte noch nicht bestätigt." if compact else
                         "Kein verknüpfter Match-Iststand. Optionen sind sichtbar; übrige FM-Werte bleiben unbekannt.")
    observed={"data":None}
    only=tk.BooleanVar(value=False)
    bar=u.frm(w)
    if not compact:bar.pack(fill="x",padx=12,pady=(0,5))
    def select_control(var,values,width):
        box=ttk.Combobox(bar,textvariable=var,values=values,state="readonly",width=width)
        if not fixed:box.pack(side="left",padx=(0,4))
        return box
    p=select_control(phase_var,("Mit Ball","Ohne Ball"),11)
    sc=select_control(scope,("Mannschaft","Position / Rolle","Persönlich") if identities else ("Mannschaft",),14)
    if detach and not compact:
        u.btn(bar,"Separat öffnen",lambda:detach(form())).pack(side="left",padx=(4,0))
        u.btn(bar,"Alle vier Fenster" if identities else "Beide Teamfenster",
              lambda:detach(None)).pack(side="left",padx=(4,0))
    tools=u.frm(w);tools.pack(fill="x",padx=12,pady=2) if compact else None
    follow=u.btn(tools if compact else bar,"Iststand lesen",lambda:refresh_capture(),state="normal" if club else "disabled")
    follow.pack(side="right")
    if compact and detach:u.btn(tools,"Extra öffnen",lambda:detach(form())).pack(side="left")
    if compact:
        def coverage():
            from tkinter import messagebox
            team_n=sum(len(real.groups("team",ph)) for ph in ("ip","oop"))
            player_n=sum(len(real.groups("player",ph)) for ph in ("ip","oop"))
            messagebox.showinfo("FM-Datenstand",
                f"Katalog: {team_n} Mannschaftsgruppen, {player_n} Positions-/Spielergruppen.\n"
                "Die Gruppen und Options-IDs stammen aus FMMatchLens; deutsche Bezeichnungen sind Studio-Übersetzungen.\n\n"
                "Noch nicht 1:1 gegen deinen Game-Pass-Build geprüft: exakte deutsche Menütexte, rollen- und positionsabhängige Sperren sowie persönliche FM-Istwerte. "
                "Gegneranweisungen, Standards, Schnelländerungen im Spiel und native FMF-Ausgabe sind nicht enthalten.",
                parent=w.winfo_toplevel())
        u.btn(tools,"Datenstand",coverage).pack(side="left",padx=4)

    if fixed:
        sub=u.frm(w);sub.pack(fill="x",padx=12)
        ttk.Checkbutton(sub,text="Nur geänderte Werte",variable=only,command=lambda:draw()).pack(side="left")
        u.btn(sub,"Neu anzeigen",lambda:draw()).pack(side="left",padx=5)
        u.btn(sub,"Entwurf speichern",save,True).pack(side="right")
    status_label=u.lbl(w,textvariable=status,size=9,color=u.TEAL,padx=12,pady=5,wraplength=278 if compact else (455 if fixed else 840))
    status_label.pack(fill="x")
    groups_bar=u.frm(w,u.PANEL);groups_bar.pack(fill="x",padx=12,pady=(0,5))
    group_choice=tk.StringVar(value="Alle Bereiche")
    group_box=ttk.Combobox(groups_bar,textvariable=group_choice,state="readonly",width=25)
    if not compact:
        group_box.pack(side="left",padx=(0,6))
        u.lbl(groups_bar,"BEREICH",8,u.TEAL,bold=True,padx=4).pack(side="left")
    chips=u.frm(groups_bar,u.PANEL)
    if compact:chips.pack(fill="x")
    space=u.frm(w,u.PANEL);space.pack(fill="both",expand=True,padx=12,pady=(0,10))
    cv=tk.Canvas(space,bg=u.PANEL,highlightthickness=0)
    scr=ttk.Scrollbar(space,orient="vertical",command=cv.yview);scr.pack(side="right",fill="y")
    cv.configure(yscrollcommand=scr.set);cv.pack(side="left",fill="both",expand=True)
    table=u.frm(cv,u.PANEL);inner=cv.create_window(0,0,anchor="nw",window=table)
    cv.bind("<Configure>",lambda e:cv.itemconfigure(inner,width=e.width))
    table.bind("<Configure>",lambda _:cv.configure(scrollregion=cv.bbox("all")))
    def wheel(e):
        cv.yview_scroll(-int(e.delta/120),"units")
    cv.bind("<MouseWheel>",wheel)
    def form():
        ph="ip" if phase_var.get()=="Mit Ball" else "oop"
        level={"Mannschaft":"team","Position / Rolle":"position","Persönlich":"personal"}[scope.get()]
        return ph,level
    def draftkey(phase,level,group):
        if level=="team":return f"catalog:team:{phase}:{group}"
        slot,tag=identities.get(phase,(None,None))
        if level=="position":return f"catalog:slot:{phase}:{slot}:{group}"
        return f"catalog:personal:{phase}:{slot}:{tag}:{group}"
    def read_more(title,data,value):
        if not data:return
        top=w.winfo_toplevel()
        old=getattr(top,"leo_instruction_help",None)
        if old is not None and old.winfo_exists():old.destroy()
        guide=top.leo_instruction_help=tk.Toplevel(top,bg=u.BG);guide.title("LEO · "+title)
        guide.geometry("555x340");guide.minsize(425,270);guide.transient(top)
        guide.bind("<Escape>",lambda _:guide.destroy())
        lead=u.frm(guide,u.DEEP);lead.pack(fill="x",padx=9,pady=9)
        u.lbl(lead,title,17,u.FACE,bold=True,padx=10,pady=5).pack(fill="x")
        u.lbl(lead,phase_var.get()+" · "+value,9,"#cae0c3",padx=10,pady=4,wraplength=485).pack(fill="x")
        for heading,body in zip(("WIRKUNG","PASST, WENN","RISIKO ODER PRÜFPUNKT"),data):
            card=u.frm(guide,u.PANEL);card.pack(fill="x",padx=9,pady=3)
            u.lbl(card,heading,8,u.TEAL,bold=True,padx=9,pady=3).pack(fill="x")
            line=u.lbl(card,body,10,u.INK,padx=9,pady=3,wraplength=485);line.pack(fill="x")
        u.lbl(guide,"Leo-Einschätzung · keine simulierte Bewegung",8,u.MUTED,padx=10,pady=3).pack(fill="x")

    def draw(_=None):
        for ch in table.winfo_children():ch.destroy()
        cv.yview_moveto(0)
        ph,level=form()
        gdata=real.groups("team" if level=="team" else "player",ph)
        slot,tag=identities.get(ph,(None,None))
        total=len(gdata)
        labels=("Alle Bereiche",*dict.fromkeys(helptext.section(g["family"],g["group"]) for g in gdata))
        group_box.config(values=labels)
        if group_choice.get() not in labels:group_choice.set(labels[0])
        if compact:
            for child in chips.winfo_children():child.destroy()
            def select_group(name):
                group_choice.set(name);draw()
            for index,name in enumerate(labels):
                row,col=divmod(index,2)
                chips.columnconfigure(col,weight=1)
                u.btn(chips,name,lambda n=name:select_group(n),name==group_choice.get(),
                      anchor="w").grid(row=row,column=col,sticky="ew",padx=(0,3),pady=2)
        if only.get():gdata=[g for g in gdata if get(draftkey(ph,level,g["group"])) is not None]
        if group_choice.get()!=labels[0]:gdata=[g for g in gdata if helptext.section(g["family"],g["group"])==group_choice.get()]
        if level=="team" and mental and group_choice.get()==labels[0] and (not only.get() or get("mentality") is not None):
            base,choices=mental
            card=u.frm(table,u.DEEP);card.pack(fill="x",padx=12,pady=5)
            info=u.frm(card,u.DEEP);info.pack(side="left",fill="x",expand=True)
            u.lbl(info,"Mentalität · gilt für beide Phasen",10,bold=True,padx=7).pack(fill="x",pady=(4,0))
            u.lbl(info,"FM: "+(base or "nicht bestätigt"),8,u.MUTED,padx=7).pack(fill="x",pady=(0,4))
            f=ttk.Combobox(card,values=choices,state="readonly",width=18)
            f.set(get("mentality") or choices[0])
            f.pack(side="right",padx=7,pady=5)
            u.btn(card,"?",lambda:read_more("Mentalität",helptext.MENTAL,f.get())).pack(side="right",padx=3)
            f.bind("<<ComboboxSelected>>",lambda _:put("mentality",None if f.get() in (base,choices[0]) else f.get()))
        u.lbl(table,f"{total} Gruppen · {phase_var.get()} · {scope.get()}",9,u.TEAL,bold=True,
              padx=12,pady=4).pack(fill="x")
        if level!="team" and (slot is None or level=="personal" and not tag):
            u.lbl(table,"Kein eindeutig verknüpfter "+("Spieler" if level=="personal" else "Slot")+" in dieser Phase.",
                  9,u.MUTED,padx=12,pady=4).pack(fill="x")
        current=observed["data"]
        # A match's raw slot index is not implicitly the workbench's selection index.
        # Only team data may be shown in place. The detailed frame viewer is explicit.
        active=current["team"] if current and level=="team" else {}
        category_order=list(dict.fromkeys(helptext.section(g["family"],g["group"]) for g in gdata))
        columns=1 if compact else 2
        for category in category_order:
          cat=u.frm(table,u.PANEL);cat.pack(fill="x",padx=9,pady=(4,0))
          band=u.frm(cat,u.EDGE);band.pack(fill="x",padx=3,pady=(4,1))
          u.lbl(band,category.upper(),8,u.TEAL,bold=True,padx=7,pady=5).pack(fill="x")
          for column in range(columns):cat.columnconfigure(column,weight=1)
          group=[g for g in gdata if helptext.section(g["family"],g["group"])==category]
          for idx,g in enumerate(group):
            if idx%columns==0:
                row=u.frm(cat,u.PANEL);row.pack(fill="x",pady=(2,0))
                for col in range(columns):row.columnconfigure(col,weight=1,uniform="help")
            cell=u.frm(row,u.DEEP);cell.grid(row=0,column=idx%columns,sticky="nsew",padx=3,pady=2)
            line=u.frm(cell,u.DEEP);line.pack(fill="x")
            u.lbl(line,g["title"],10,bold=True,padx=7,pady=4).pack(side="left",fill="x",expand=True)
            advice=helptext.explain(g["family"],g["group"])
            a=active.get(g["group"])
            u.lbl(cell,(f'FM: {a["label"]} · {a["state"]}' if a else "FM: nicht bestätigt"),
                  8,u.MUTED,padx=7,pady=1,wraplength=320).pack(fill="x")
            vals={"Kein eigener Entwurf":None}
            for c in g["choices"]:
                label=c["title"]
                if label in vals:label+=f' · #{c["id"]}'
                vals[label]=c["id"]
            k=draftkey(ph,level,g["group"])
            old=get(k)
            field=ttk.Combobox(cell,values=list(vals),state="disabled" if level!="team" and (slot is None or level=="personal" and not tag) else "readonly")
            field.set(next((label for label,v in vals.items() if old==v),"Kein eigener Entwurf"))
            field.pack(fill="x",padx=7,pady=(4,5))
            if advice:
                u.btn(line,"?",lambda body=advice,title=g["title"],f=field:read_more(title,body,f.get())).pack(side="right",padx=4)
                if not fixed:
                    lead=u.lbl(cell,advice[0],8,u.MUTED,padx=7,pady=3,wraplength=220)
                    lead.pack(fill="x")
            def set_value(_,key=k,f=field,values=vals):put(key,values[f.get()])
            field.bind("<<ComboboxSelected>>",set_value)
            for item in (cell,*cell.winfo_children()):
                item.bind("<MouseWheel>",wheel,add="+")
    def refresh_capture():
        follow.configure(state="disabled")
        status.set("Lese den lokalen Match-Iststand …")
        result=queue.Queue()
        def run():
            try:result.put((real.capture(club,stamp),None))
            except Exception as e:result.put((None,str(e) if isinstance(e,ValueError) else "Match-Iststand nicht lesbar."))
        def poll():
            if not w.winfo_exists():return
            try:data,error=result.get_nowait()
            except queue.Empty:w.after(120,poll);return
            follow.configure(state="normal")
            if error:
                observed["data"]=None;status.set(error);draw()
            else:
                observed["data"]=data
                status.set(f'Iststand aus dem Match · Tick {data["tick"]} · {data["date"] or "Datum nicht bestätigt"}')
                draw()
                frame_window(d,u,w.winfo_toplevel(),data)
        threading.Thread(target=run,daemon=True).start();w.after(120,poll)
    def switch(_=None):
        group_choice.set("Alle Bereiche");draw()
    p.bind("<<ComboboxSelected>>",switch);sc.bind("<<ComboboxSelected>>",switch)
    group_box.bind("<<ComboboxSelected>>",draw)
    draw()
    return w

def frame_window(d,u,parent,data):
    win=tk.Toplevel(parent,bg=u.BG);win.title("LEO / Beobachtete Slot-Anweisungen im Match");win.geometry("710x515");win.transient(parent)
    win.bind("<Escape>",lambda _:win.destroy())
    u.lbl(win,"Aktive Slot-Anweisungen im Match",17,bold=True,padx=12,pady=8).pack(fill="x")
    u.lbl(win,"Quell-Slot des laufenden Spiels, nicht Entwurf. Persönliche Overrides werden ohne geprüfte Personen-ID nicht zugeordnet.",
          9,u.MUTED,padx=12,pady=6,wraplength=655).pack(fill="x")
    top=u.frm(win);top.pack(fill="x",padx=12)
    ph=ttk.Combobox(top,values=("Mit Ball","Ohne Ball"),state="readonly",width=12);ph.current(0);ph.pack(side="left")
    sl=ttk.Combobox(top,values=[str(i+1) for i in range(11)],state="readonly",width=5);sl.current(0);sl.pack(side="left",padx=6)
    body=tk.Text(win,bg=u.PANEL,fg=u.INK,borderwidth=0,wrap="word",font=(u.FONT,10),padx=9,pady=8)
    body.pack(fill="both",expand=True,padx=12,pady=8)
    def draw(_=None):
        phase="ip" if ph.current()==0 else "oop"
        vals=data["slots"].get(phase,[])
        ix=sl.current()
        a=vals[ix] if ix<len(vals) else None
        text=[]
        if a:
            for g in real.groups("player",phase):
                v=a["groups"].get(g["group"])
                if v and v["labels"]:
                    text.append(f'{g["title"]}: {", ".join(v["labels"])} ({v["status"]})')
                else:text.append(g["title"]+": nicht bestätigt")
        else:text.append("Kein eindeutig dekodierter Slot in dieser Phase.")
        if data["personal"].get(phase):
            text.append("\nPersönliche Overrides vorhanden, aber nicht mit Spielernamen verknüpft.")
        body.configure(state="normal");body.delete("1.0","end");body.insert("end","\n".join(text));body.configure(state="disabled")
    ph.bind("<<ComboboxSelected>>",draw);sl.bind("<<ComboboxSelected>>",draw);draw()

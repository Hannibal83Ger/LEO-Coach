"""One real journal page for the shared career data."""

import studio_edition as edition
import json
import sqlite3
import tkinter as tk
from tkinter import simpledialog, ttk
import uuid

import career_bus as bus


def mount(d,u):
    current=bus.active(d)
    top=u.frm(d.body,u.PANEL);top.pack(fill="x",pady=(0,8))
    if current is None:
        u.lbl(top,"Kein eindeutig betreuter Verein. Öffne zuerst den zugehörigen Spielstand.",
              11,padx=12,pady=12).pack(fill="x")
        return
    u.lbl(top,current.club,16,u.TEAL,bold=True,padx=12,pady=6).pack(fill="x")
    u.lbl(top,str(current.csv),9,u.MUTED,padx=12,pady=4).pack(fill="x")
    bar=u.frm(d.body);bar.pack(fill="x",pady=4)
    state=tk.StringVar()
    mode=ttk.Combobox(bar,state="readonly",values=("Alle Stände","Nur geladener Save"),width=19)
    mode.current(0);mode.pack(side="left",padx=(0,6))
    filters=ttk.Combobox(bar,state="readonly",values=("Alle Module",*sorted(bus.WRITE_MODULES)),width=16)
    filters.current(0);filters.pack(side="left",padx=(0,6))
    pane=u.frm(d.body,u.PANEL);pane.pack(fill="both",expand=True)
    tb=ttk.Treeview(pane,columns=("day","module","kind","note"),show="headings",height=10)
    for k,name,width in (("day","FM-Datum",105),("module","Modul",135),("kind","Eintragstyp",175),("note","Eintrag",430)):
        tb.heading(k,text=name);tb.column(k,width=width,stretch=k=="note")
    scroll=ttk.Scrollbar(pane,orient="vertical",command=tb.yview);tb.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");tb.pack(side="left",fill="both",expand=True)
    detail=tk.Text(d.body,height=7,bg=u.PANEL,fg=u.INK,wrap="word",state="disabled")
    detail.pack(fill="x",pady=(6,0))
    u.lbl(d.body,textvariable=state,size=9,color=u.MUTED).pack(fill="x",pady=5)
    rows={}
    def refresh(_=None):
        tb.delete(*tb.get_children());rows.clear()
        for r in bus.visible(d.db,current,same_save=bool(mode.current()),limit=500):
            if filters.current() and r["module"]!=filters.get():continue
            i=str(r["id"])
            rows[i]=r
            tb.insert("","end",iid=i,values=(r["game_day"] or "—",r["module"],r["kind"],r["note"]))
        state.set(f"{len(rows)} Einträge in der Ansicht · Frühere Stände bleiben erhalten.")
    def select(_=None):
        selection=tb.selection()
        if not selection:return
        r=rows[selection[0]]
        text=f'{r["source"]} · erfasst {r["recorded"]}\n\n'+json.dumps(json.loads(r["data"]),ensure_ascii=False,indent=2)
        detail.configure(state="normal");detail.delete("1.0","end");detail.insert("end",text);detail.configure(state="disabled")
    def add():
        if bus.active(d)!=current:return
        value=simpledialog.askstring("Leo · Vereinsverlauf","Beobachtung oder Erfahrung:",parent=d.r)
        if value and bus.active(d)==current:
            value=value.strip()[:1200]
            if not value:return
            warning=bus.publish(d,current,("Verlauf","Bestätigte Erfahrung",uuid.uuid4().hex,
                             "Manuelle Beobachtung von Trainer",value,{"Beobachtung":value}))
            refresh()
            if warning:state.set(warning)
    def rebuild():
        try:path=bus.export(d.db,current)
        except (OSError,sqlite3.Error):state.set("CSV nicht beschreibbar. Datei schließen und erneut aktualisieren.")
        else:state.set(f"CSV aktualisiert · {path.name}")
    u.btn(bar,"CSV aktualisieren",rebuild).pack(side="right")
    u.btn(bar,"Erfahrung speichern",add,True).pack(side="right",padx=6)
    if edition.WITH_AI:
        u.btn(bar,"Mit Leo besprechen",lambda:d.launch_coach()).pack(side="right",padx=6)
    mode.bind("<<ComboboxSelected>>",refresh)
    filters.bind("<<ComboboxSelected>>",refresh)
    tb.bind("<<TreeviewSelect>>",select)
    refresh()

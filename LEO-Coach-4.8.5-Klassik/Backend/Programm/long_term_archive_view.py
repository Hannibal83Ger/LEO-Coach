"""Separate retrospective viewer; choose career branch and exact source snapshot."""
from contextlib import closing
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import sqlite3
import post_match_archive as a
import post_match_view
def open_archive(d,u,*,scope=None,branch=None):
    p=Path(d.root)/"LEO-Nachspiel.sqlite"
    if not p.is_file():
        d.status.set("Das Langzeitarchiv füllt sich nach dem ersten erfolgreich eingelesenen FM-Save.")
        return
    top=tk.Toplevel(d.r,bg=u.BG);top.title("LEO Studio 3.0 / Langzeitarchiv");top.geometry("1100x670");top.minsize(830,490)
    top.bind("<Escape>",lambda _:top.destroy())
    u.lbl(top,"LANGZEITARCHIV   /   NACH DEM ABPFIFF",15,u.TEAL,bold=True,padx=12,pady=8).pack(fill="x")
    bar=u.frm(top);bar.pack(fill="x",padx=12)
    status=tk.StringVar(master=top)
    u.lbl(top,textvariable=status,wraplength=790,padx=12,pady=5).pack(side="bottom",fill="x")
    middle=u.frm(top);middle.pack(fill="both",expand=True,padx=12,pady=6)
    table=ttk.Treeview(middle,columns=("date","opp","score","source","events"),show="headings",selectmode="browse")
    for col,name,w in (("date","Partiedatum",115),("opp","Gegner",265),("score","Ergebnis",75),("source","Save-Stände",95),("events","Einzelereignisse",150)):
        table.heading(col,text=name);table.column(col,width=w)
    sc=ttk.Scrollbar(middle,orient="vertical",command=table.yview);sc.pack(side="right",fill="y")
    table.configure(yscrollcommand=sc.set);table.pack(fill="both",expand=True)
    with closing(a.open_readonly(p)) as db:
        where=" where scope=?" if scope is not None else ""
        args=(scope,) if scope is not None else ()
        b=[(f"Zweig {bid}  •  {stamp[:10]}  •  {reason}",bid,scope) for bid,scope,reason,stamp in
           db.execute('select id,scope,reason,created from branch'+where+' order by id desc',args)]
    branches={row[0]:row[1:] for row in b}
    choice=ttk.Combobox(bar,state="readonly",values=tuple(branches),width=53)
    choice.pack(side="left",padx=(0,8))
    seek=tk.StringVar(master=top);ttk.Entry(bar,textvariable=seek,width=23).pack(side="left")
    visible={}
    def reload(*_):
        table.delete(*table.get_children());visible.clear()
        if choice.get() not in branches:return
        branch,scope=branches[choice.get()]
        with closing(a.open_readonly(p)) as db:
            total=db.execute("select count(*) from match where branch=?",(branch,)).fetchone()[0]
            kept=0
            for row in a.catalog(db,scope,branch,limit=500):
                versions=a.snapshots(db,branch,row["id"])
                if not versions:continue
                g=a.view_match(db,branch,row["id"],versions[0]["digest"])
                if seek.get().strip().casefold() not in (str(g.get("opponent"))+" "+g["date"]).casefold():continue
                has=", ".join(k for k in ("Pässe","Flanken","Schüsse","Aktionen","Pfade")
                             if {"Pässe":"passes","Flanken":"crosses","Schüsse":"shots","Aktionen":"actions","Pfade":"positionspfade"}[k] in row["kinds"]) or "Nur Bericht"
                visible[str(row["id"])]=(branch,row["id"],versions)
                table.insert("","end",iid=str(row["id"]),values=(g["date"],g.get("opponent"),f"{g['gf']}:{g['ga']}",len(versions),has));kept+=1
        status.set(f"{kept} sichtbar / {total} Partien im Zweig. Doppelklick öffnet die vorhandenen Save-Stände.")
    def detail(*_):
        selection=table.selection()
        if not selection:return
        branch,mid,versions=visible[selection[0]]
        v=tk.Toplevel(top,bg=u.BG);v.title("LEO 3.0 / Historische Partie");v.geometry("1400x870");v.minsize(850,610)
        v.bind("<Escape>",lambda _:v.destroy())
        row=u.frm(v);row.pack(fill="x",padx=8,pady=6)
        options={f"{x['save_day']}  •  {x['build']}  •  "+("Einzelereignisse" if any(k in x["kinds"] for k in a.CATEGORIES) else "Spielbericht")+"  •  "+(x.get("reader_version") or "Altstand")+":"+ (x.get("schema_version") or "unversioniert")+"  •  "+x["digest"][:8]:x for x in versions}
        pick=ttk.Combobox(row,state="readonly",values=tuple(options),width=113);pick.pack(side="left")
        content=u.frm(v);content.pack(fill="both",expand=True,padx=8,pady=6)
        def paint(*_):
            for widget in content.winfo_children():widget.destroy()
            with closing(a.open_readonly(p)) as db:
                g=a.view_match(db,branch,mid,options[pick.get()]["digest"])
            post_match_view.render(content,g,"Eigenes Team",{})
        default=next((k for k,x in options.items() if any(t in x["kinds"] for t in a.CATEGORIES)),next(iter(options)))
        pick.set(default);pick.bind("<<ComboboxSelected>>",paint);paint()
    choice.bind("<<ComboboxSelected>>",reload)
    seek.trace_add("write",reload)
    table.bind("<Double-1>",detail);table.bind("<Return>",detail)
    u.btn(bar,"Partie öffnen",detail,True).pack(side="right")
    if b:choice.set(next((x[0] for x in b if x[1]==branch),b[0][0]));reload()
    return top



"""Offline local catalogue UI; links are text, no automatic network requests."""
import tkinter as tk
import sqlite3,json
from tkinter import ttk,filedialog
from pathlib import Path
import reference_library as lib
def open_library(d,u,category="Training"):
    p=tk.Toplevel(d.r,bg=u.BG);p.title("LEO 3.0 / Vorlagen & Lehrmaterial");p.geometry("1120x665")
    p.bind("<Escape>",lambda _:p.destroy())
    head=u.frm(p,u.DEEP);head.pack(fill="x",padx=8,pady=7)
    u.lbl(head,"VORLAGEN  /  FM26 UND FM27 GETRENNT",14,u.TEAL,bold=True,padx=10,pady=4).pack(fill="x")
    bar=u.frm(p);bar.pack(fill="x",padx=8,pady=5)
    edition=tk.StringVar(master=p,value="FM27");cat=tk.StringVar(master=p,value=category)
    q=tk.StringVar(master=p);message=tk.StringVar(master=p)
    for var,opts,w in ((edition,("FM27","FM26"),8),(cat,lib.CATEGORIES,12)):
        cb=ttk.Combobox(bar,textvariable=var,values=opts,state="readonly",width=w);cb.pack(side="left",padx=3)
    ttk.Entry(bar,textvariable=q,width=32).pack(side="left",padx=6)
    body=u.frm(p);body.pack(fill="both",expand=True,padx=8,pady=5)
    t=ttk.Treeview(body,columns=("name","reference","status"),show="headings",selectmode="browse")
    for col,name,w in (("name","Name",345),("reference","Herkunft",200),("status","Verwendung",330)):
        t.heading(col,text=name);t.column(col,width=w)
    sc=ttk.Scrollbar(body,orient="vertical",command=t.yview);sc.pack(side="right",fill="y");t.configure(yscrollcommand=sc.set)
    t.pack(fill="both",expand=True)
    u.lbl(p,textvariable=message,wraplength=975,padx=10,pady=7).pack(fill="x")
    mapping={}
    def refresh(*_):
        mapping.clear();t.delete(*t.get_children())
        for i,row in enumerate(lib.entries(d.db,int(edition.get()[2:]),cat.get(),q.get())):
            mapping[str(i)]=row;t.insert("","end",iid=str(i),values=(row[2],row[3],row[5]))
        message.set(f"{len(mapping)} Referenzen. Kein Eintrag gilt als aktueller FM-Menüstand.")
    def details(_=None):
        sel=t.selection()
        if sel:
            r=mapping[sel[0]]
            message.set(r[4]+"\n"+r[7])
    def add():
        pth=filedialog.askopenfilename(parent=p,title=f"Original als {edition.get()} / {cat.get()} archivieren")
        if not pth:return
        try:lib.file(d.db,int(edition.get()[2:]),cat.get(),pth);refresh()
        except (OSError,ValueError) as e:message.set(str(e))
    def export():
        sel=t.selection()
        if not sel:return
        entry=mapping[sel[0]]
        if entry[6]=="-":message.set("Quellenhinweis, keine Datei.");return
        file=filedialog.asksaveasfilename(parent=p,title="Original unverändert speichern",initialfile=entry[2],
                                          defaultextension=Path(entry[2]).suffix,confirmoverwrite=False)
        if file:
            try:lib.save_as(d.db,entry,file);message.set("Unveränderte Vorlage gespeichert. Nichts in FM geändert.")
            except (OSError,ValueError) as e:message.set(str(e))
    u.btn(bar,"Save-Auswertung",lambda:open_saves(d,u,int(edition.get()[2:]))).pack(side="right",padx=4)
    u.btn(bar,"Original archivieren",add).pack(side="right",padx=4)
    u.btn(bar,"Original ausgeben",export).pack(side="right",padx=4)
    for x in (edition,cat,q):x.trace_add("write",refresh)
    t.bind("<<TreeviewSelect>>",details)
    lib.seed(d.db);refresh();return p

def open_saves(d,u,edition):
    p=tk.Toplevel(d.r,bg=u.BG);p.title(f"LEO / FM{edition} Entwicklungsarchiv");p.geometry("1120x665")
    p.bind("<Escape>",lambda _:p.destroy())
    u.lbl(p,f"FM{edition} / AUSGESCHLOSSEN VOM AKTUELLEN FM-MENÜSTAND",13,u.TEAL,bold=True,padx=10,pady=8).pack(fill="x")
    try:
        # Keep the latest decoder result per save; earlier revisions are preserved.
        rows=d.db.execute("""select a.sha,a.reader,a.name,a.build,a.game_date,a.clubs
          from leo_reference_saves_v1 a where a.edition=? and
          a.reader=(select max(b.reader) from leo_reference_saves_v1 b where b.edition=a.edition and b.sha=a.sha)
          order by a.game_date desc,a.name""",(edition,)).fetchall()
    except sqlite3.OperationalError:rows=[]
    if not rows:
        u.lbl(p,"Noch keine ausgelesenen Spielstände in dieser Ausgabe.",13,u.MUTED,padx=10).pack(fill="x");return p
    idx=tk.StringVar(master=p)
    labels=[f"{(r[4] or 'unbekannt')}  |  {r[2]}  ·  {i+1}" for i,r in enumerate(rows)]
    sel=ttk.Combobox(p,textvariable=idx,values=labels,state="readonly");sel.pack(fill="x",padx=10,pady=7)
    line=tk.StringVar(master=p);u.lbl(p,textvariable=line,wraplength=1050,padx=10,pady=8).pack(fill="x")
    view=ttk.Treeview(p,columns=("section","count","status"),show="headings",selectmode="browse")
    for col,name,width in (("section","Datenbereich",300),("count","Zeilen",100),("status","Lesestatus",440)):
        view.heading(col,text=name);view.column(col,width=width)
    view.pack(fill="both",expand=True,padx=10,pady=8)
    def refresh(_=None):
        row=rows[sel.current()];view.delete(*view.get_children())
        names=", ".join(x["club_name"] for x in json.loads(row[5]))
        line.set(f"FM-Build {row[3] or 'unbekannt'}  |  {names or 'Verein nicht belegt'}  |  {row[1]}  |  Kein Nachweis einer aktiven Taktik.")
        for section,status,n in d.db.execute("""select part,status,row_count from leo_reference_save_parts_v1
          where edition=? and sha=? and reader=? order by part""",(edition,row[0],row[1])):
            view.insert("","end",values=(section,n,status))
    sel.current(0);sel.bind("<<ComboboxSelected>>",refresh);refresh()
    return p

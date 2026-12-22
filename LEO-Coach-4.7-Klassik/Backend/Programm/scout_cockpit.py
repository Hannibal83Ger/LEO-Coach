"""Opt-in visual overview of the existing Scout table; no new query or scoring."""
import tkinter as tk
from tkinter import ttk
import zipper_theme as z
COLS=("name","club","pos","age","price","ca","pa","fit","gem")
MISSING="—"
def view_value(v):
    return MISSING if v is None or str(v).strip() in ("","-","—","?","None") else str(v)
def view_rows(table):
    columns=tuple(table["columns"])
    if any(n not in columns for n in COLS):return {}
    return {i:{k:view_value(v) for k,v in zip(columns,table.item(i,"values"))}
            for i in table.get_children() if str(i).isdigit()}
def rating(val):
    try:
        n=int(val)
        return n if 0<=n<=200 else None
    except (ValueError,TypeError):return None
def show(d,u):
    original=d.table;src=d.src;items=view_rows(original)
    win=tk.Toplevel(d.r,bg=z.BG);win.title("LEO 3.0 / Scout-Cockpit");win.geometry("1190x700");win.minsize(890,520)
    win.transient(d.r);win.bind("<Escape>",lambda _:win.destroy())
    pins=[]
    header=u.frm(win,z.DEEP);header.pack(fill="x",padx=12,pady=10)
    u.lbl(header,"LEO 3.0 / SCOUTING",9,z.ACC,bold=True,padx=12,pady=4).pack(fill="x")
    u.lbl(header,"Scout-Cockpit",21,z.FACE,bold=True,padx=12).pack(fill="x")
    subtitle=u.lbl(header,"",10,z.MUTED,padx=12,pady=5,wraplength=1050);subtitle.pack(fill="x")
    body=u.frm(win,z.BG);body.pack(fill="both",expand=True,padx=12,pady=(0,8))
    page=u.frm(body,z.PANEL);page.pack(side="left",fill="both",expand=True,padx=(0,9))
    summary=u.frm(body,z.PANEL,width=390);summary.pack(side="right",fill="y");summary.pack_propagate(False)
    rows=ttk.Treeview(page,columns=("name","club","pos","fit","gem"),show="headings",selectmode="browse")
    for k,n,text,width in (("name",0,"Spieler",166),("club",1,"Verein",140),("pos",2,"Pos.",80),("fit",3,"Rollenfit",75),("gem",4,"GEM",60)):
        rows.heading(k,text=text);rows.column(k,width=width,minwidth=56,stretch=n<2)
    scroll=ttk.Scrollbar(page,orient="vertical",command=rows.yview);rows.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");rows.pack(fill="both",expand=True)
    foot=u.frm(win,z.BG);foot.pack(fill="x",padx=12,pady=(0,8))
    state=u.lbl(foot,"",9,z.MUTED);state.pack(side="left")
    def current():return rows.selection()[0] if rows.selection() else None
    def resolve(i):
        if d.src!=src or getattr(d,"table",None)!=original or not original.winfo_exists():
            state.configure(text="Datenstand gewechselt. Cockpit aus der Trefferliste erneut öffnen.")
            return
        if i and i in items:d.open_profile(int(i),src)
    def reload():
        if d.src!=src or getattr(d,"table",None)!=original or not original.winfo_exists():
            state.configure(text="Datenstand gewechselt. Cockpit aus der Trefferliste erneut öffnen.");return
        sel=current()
        items.clear();items.update(view_rows(original))
        rows.delete(*rows.get_children())
        for i,r in items.items():rows.insert("","end",iid=i,values=tuple(r[k] for k in ("name","club","pos","fit","gem")))
        pins[:]=[i for i in pins if i in items]
        if sel in items:rows.selection_set(sel)
        else:
            active=original.selection()[0] if original.selection() else None
            if active in items:rows.selection_set(active)
            elif items:rows.selection_set(next(iter(items)))
        filters=getattr(d,"scout_filters",()) or ()
        chips="  ·  ".join(f"{n}: {filters[i]}" for i,n in ((0,"Suche"),(2,"Wert ab"),(3,"Wert bis"),(4,"Alter bis")) if i<len(filters) and filters[i])
        subtitle.configure(text=f"{len(items)} Treffer auf dieser Seite  |  {chips or 'Aktuelle Auswahl'}  |  Kein neues Ranking")
        repaint()
    def pin():
        i=current()
        if not i:return
        if i in pins:pins.remove(i)
        elif len(pins)<3:pins.append(i)
        else:state.configure(text="Maximal drei Spieler. Erst einen Vergleichsplatz freigeben.");return
        repaint()
    def repaint(_=None):
        for ch in summary.winfo_children():ch.destroy()
        i=current()
        u.lbl(summary,"KURZPROFIL",9,z.ACC,bold=True,padx=10,pady=5).pack(fill="x")
        if i in items:
            r=items[i]
            u.lbl(summary,r["name"],16,z.FACE,bold=True,padx=10,wraplength=365).pack(fill="x")
            u.lbl(summary," · ".join((r["club"],r["pos"],r["age"]+" J." if r["age"]!=MISSING else MISSING)),9,z.MUTED,padx=10).pack(fill="x")
            tkc=tk.Canvas(summary,height=87,bg=z.PANEL,highlightthickness=0);tkc.pack(fill="x",padx=8)
            def bars(_=None):
                tkc.delete("all");w=max(100,tkc.winfo_width())
                for j,(k,t,col) in enumerate((("ca","CA",z.TEAL),("pa","PA",z.BLUE))):
                    y=15+j*28;val=rating(r[k])
                    tkc.create_text(4,y,text=t,fill=z.FACE,anchor="w",font=("Segoe UI",9,"bold"))
                    tkc.create_rectangle(35,y-3,w-42,y+3,fill=z.EDGE,outline="")
                    if val is not None:tkc.create_rectangle(35,y-3,35+(w-77)*val/200,y+3,fill=col,outline="")
                    tkc.create_text(w-4,y,text=r[k],fill=col,anchor="e",font=("Segoe UI",10,"bold"))
                tkc.create_text(4,70,text=f"Save-Wert: {r['price']}  ·  Rollenfit: {r['fit']}  ·  GEM: {r['gem']}",fill=z.MUTED,anchor="w",font=("Segoe UI",9))
            tkc.bind("<Configure>",bars)
            controls=u.frm(summary,z.PANEL);controls.pack(fill="x",padx=8,pady=2)
            u.btn(controls,"Profil öffnen",lambda:resolve(i),True).pack(side="left")
            u.btn(controls,"Aus Vergleich" if i in pins else "Zum Vergleich",pin).pack(side="left",padx=5)
        else:u.lbl(summary,"Kein Spieler auf dieser Seite.",10,z.MUTED,padx=10,pady=5).pack(fill="x")
        u.lbl(summary,"VERGLEICH  /  BIS ZU 3 SPIELER",9,z.ACC,bold=True,padx=10,pady=8).pack(fill="x")
        for idx in pins:
            r=items[idx];card=u.frm(summary,z.DEEP);card.pack(fill="x",padx=8,pady=3)
            u.lbl(card,r["name"],11,z.FACE,bold=True,padx=8,pady=3).pack(fill="x")
            u.lbl(card,f"CA {r['ca']}   PA {r['pa']}   Fit {r['fit']}   GEM {r['gem']}   {r['price']}",9,z.MUTED,padx=8,pady=3,wraplength=350).pack(fill="x")
        u.lbl(summary,"Marktwert ist keine Ablöse. Werte und Reihenfolge stammen unverändert aus der Scout-Liste.",8,z.MUTED,padx=10,pady=6,wraplength=355).pack(fill="x")
        state.configure(text=f"{len(pins)}/3 Spieler im Vergleich  •  Kein Eingriff in Scouting oder GEM")
    rows.bind("<<TreeviewSelect>>",repaint)
    rows.bind("<Double-1>",lambda _:resolve(current()))
    u.btn(foot,"Trefferseite neu übernehmen",reload).pack(side="right",padx=5)
    u.btn(foot,"Schließen",win.destroy).pack(side="right")
    reload()
    return win


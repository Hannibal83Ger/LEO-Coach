"""Non-destructive lineup constraints and local reserve size."""
import tkinter as tk
from tkinter import ttk
from lineup_constraints import Rules

def open_rules(d,u,players,requirements,active,apply):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO · Vorgaben & Ersatzbank");w.geometry("710x635")
    w.bind("<Escape>",lambda _:w.destroy())
    u.lbl(w,"Vorgaben für Leos Elf",20,bold=True,padx=12,pady=8).pack(fill="x")
    u.lbl(w,"Fixierungen, Ausschlüsse und die U21-Mindestzahl sind verbindlich. Die Bankgröße ist dein Planwert, keine bestätigte Wettbewerbsregel.",
          9,u.MUTED,padx=12,pady=5,wraplength=665).pack(fill="x")
    roster=sorted(players,key=lambda p:(p["name"].casefold(),p["n"]))
    labels={f'{p["name"]} · #{p["n"]}':p["n"] for p in roster}
    names={n:k for k,n in labels.items()}
    picks={};locks=dict(active.locks)
    upper=u.frm(w,u.PANEL);upper.pack(fill="x",padx=12,pady=3)
    tk.Label(upper,text="Mindestzahl U21 (<21)",bg=u.PANEL).pack(side="left",padx=6)
    young=ttk.Spinbox(upper,from_=0,to=11,width=4);young.set(str(active.min_u21));young.pack(side="left")
    tk.Label(upper,text="Bankplätze",bg=u.PANEL).pack(side="left",padx=6)
    bench=ttk.Spinbox(upper,from_=0,to=15,width=4);bench.set(str(active.bench_size));bench.pack(side="left")
    weights=u.frm(w,u.PANEL);weights.pack(fill="x",padx=12,pady=4)
    for k,title in (("Speed","Tempo höher gewichten"),("Technical","Technik höher gewichten")):
        v=tk.DoubleVar(value=active.preferences.get(k,0))
        slider=tk.Scale(weights,label=title,from_=0,to=2,resolution=.25,orient="horizontal",variable=v,
                        highlightthickness=0,bg=u.PANEL,length=192)
        slider.pack(side="left",padx=6);picks[k]=v
    top=u.frm(w,u.PANEL);top.pack(fill="x",padx=12,pady=3)
    slots={f'{i+1} · '+"/".join(phase+" "+pos.upper() for phase,pos,_ in req):i for i,req in requirements}
    slot=ttk.Combobox(top,values=list(slots),state="readonly",width=22)
    if slots:slot.current(0)
    slot.pack(side="left",padx=4)
    player=ttk.Combobox(top,values=list(labels),state="readonly")
    if labels:player.current(0)
    player.pack(side="left",padx=4)
    locklist=tk.StringVar()
    def redraw():
        locklist.set(" · ".join(f'{i+1}: {names.get(n,"Spieler fehlt")}' for i,n in sorted(locks.items())) or "Keine Position fixiert.")
    def add():
        if slot.get() in slots and player.get() in labels:locks[slots[slot.get()]]=labels[player.get()];redraw()
    def remove():
        if slot.get() in slots:locks.pop(slots[slot.get()],None);redraw()
    u.btn(top,"Fixieren",add,True).pack(side="left",padx=3)
    u.btn(top,"Lösen",remove).pack(side="left",padx=3)
    u.lbl(w,textvariable=locklist,size=9,color=u.TEAL,padx=12,wraplength=650).pack(fill="x");redraw()
    lists=u.frm(w);lists.pack(fill="both",expand=True,padx=12,pady=4)
    def choices(title,saved):
        frame=u.frm(lists,u.PANEL);frame.pack(side="left",fill="both",expand=True,padx=3)
        u.lbl(frame,title,10,bold=True,padx=7,pady=3).pack(fill="x")
        box=tk.Listbox(frame,selectmode="multiple",exportselection=False,bg=u.PANEL,borderwidth=0,height=8,font=(u.FONT,9))
        box.pack(fill="both",expand=True,padx=6)
        for i,k in enumerate(labels):
            box.insert("end",k)
            if labels[k] in saved:box.selection_set(i)
        return box
    excluded=choices("Vollständig ausschließen",active.excluded)
    fixed_bench=choices("Fest auf die Bank",active.bank)
    status=tk.StringVar()
    u.lbl(w,textvariable=status,size=9,color=u.TEAL,padx=12,pady=4,wraplength=665).pack(fill="x")
    bar=u.frm(w);bar.pack(fill="x",padx=12,pady=7)
    def run():
        try:
            a,b=int(young.get()),int(bench.get())
            if not (0<=a<=11 and 0<=b<=15):raise ValueError("U21: 0–11. Bankplätze: 0–15.")
            selected=lambda box:frozenset(labels[box.get(i)] for i in box.curselection())
            rule=Rules(dict(locks),selected(excluded),selected(fixed_bench),a,b,{key:v.get() for key,v in picks.items()})
            apply(rule)
        except ValueError as exc:status.set(str(exc));return
        w.destroy()
    def reset():
        try:apply(None)
        except ValueError as exc:
            status.set(str(exc));return
        w.destroy()
    u.btn(bar,"Vorgaben anwenden",run,True).pack(side="right")
    u.btn(bar,"Alle Vorgaben entfernen",reset).pack(side="left")

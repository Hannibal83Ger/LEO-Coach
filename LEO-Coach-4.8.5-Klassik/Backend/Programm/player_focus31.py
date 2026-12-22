
"""Small searchable player list for the saved-match workspace."""
import tkinter as tk
from tkinter import ttk

def mount(parent, people, records, current, on_player, *, labels, bg, panel, text, muted, accent):
    block=tk.Frame(parent,bg=bg,width=210)
    block.grid_propagate(False);block.pack_propagate(False)
    block.columnconfigure(0,weight=1);block.rowconfigure(4,weight=1)
    def line(s,fg=muted,bold=False,size=9):
        return tk.Label(block,text=s,anchor="w",bg=bg,fg=fg,
                        font=("Segoe UI",size,"bold" if bold else "normal"))
    line("DATA CENTER  /  SPIELER",accent,True).grid(row=0,column=0,columnspan=2,sticky="ew",pady=(9,2),padx=9)
    line(people.get(current,"Alle Spieler"),text,True,12).grid(row=1,column=0,columnspan=2,sticky="ew",padx=9)
    search=tk.StringVar(master=block)
    e=ttk.Entry(block,textvariable=search)
    e.grid(row=2,column=0,columnspan=2,sticky="ew",padx=9,pady=(8,0))
    line("Name oder Team suchen").grid(row=3,column=0,columnspan=2,sticky="ew",padx=9,pady=(2,6))
    sty=ttk.Style(block)
    sty.configure("Focus31.Treeview",background=panel,fieldbackground=panel,foreground=text,
                  rowheight=31,borderwidth=0,font=("Segoe UI",10))
    sty.map("Focus31.Treeview",background=[("selected",accent)],foreground=[("selected",bg)])
    view=ttk.Treeview(block,show="tree",selectmode="browse",style="Focus31.Treeview",height=7)
    view.column("#0",width=175,minwidth=100,stretch=True)
    view.grid(row=4,column=0,sticky="nsew",padx=(8,0),pady=(0,5))
    scrollbar=ttk.Scrollbar(block,orient="vertical",command=view.yview)
    view.configure(yscrollcommand=scrollbar.set)
    scrollbar.grid(row=4,column=1,sticky="ns",padx=(0,4))
    ordered=sorted(people,key=lambda k:(k[0]!="own",not bool((records[k][1] or {}).get("match_starter")),people[k].casefold()))
    idx={str(i):k for i,k in enumerate(ordered)}
    def redraw(*_):
        children=view.get_children()
        if children:view.delete(*children)
        for i,k in idx.items():
            name=people[k]
            team=labels.get(k[0],"Gegner")
            if search.get().strip().casefold() not in f"{name} {team}".casefold():continue
            prefix="●" if k[0]=="own" else "◇"
            view.insert("","end",iid=i,text=f"{prefix}  {name}")
            if k==current:view.selection_set(i);view.see(i)
    def select(_=None):
        sel=view.selection()
        if sel and (key:=idx.get(sel[0])) is not None and key!=current:on_player(key)
    view.bind("<<TreeviewSelect>>",select)
    view.bind("<Return>",select)
    search.trace_add("write",redraw);redraw()
    btn=tk.Button(block,text="Alle Spieler",command=lambda:on_player(None),relief="flat",bd=0,pady=6,
                  bg=panel,fg=text,activebackground=accent,activeforeground=bg,font=("Segoe UI",10,"bold"))
    btn.grid(row=5,column=0,columnspan=2,sticky="ew",padx=9,pady=(0,8))
    return block

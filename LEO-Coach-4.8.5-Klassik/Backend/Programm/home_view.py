"""Trainerbüro cards, never substituting demo figures for missing career evidence."""
import threading
import tkinter as tk
from queue import Queue

import zipper_theme as z
from home_tools import StudioTools,ToolError

def mount(parent,d,u):
    """The small tiles and briefing use the same local tools as the chat."""
    pane=u.frm(parent,u.DEEP);pane.pack(fill="x",pady=(0,8))
    owner=tk.StringVar(value="Dein Trainerbüro")
    context=tk.StringVar(value="Prüfe den lokalen Spielstand …" if d.src else "Noch kein Spielstand ausgewählt.")
    u.lbl(pane,textvariable=owner,size=18,color=z.INK,bold=True,padx=12,pady=4).pack(fill="x")
    u.lbl(pane,textvariable=context,size=9,color=z.MUTED,padx=12,pady=3).pack(fill="x")
    shelf=u.frm(pane,u.DEEP);shelf.pack(fill="x",padx=8,pady=(0,7))
    values={}
    for title in ("Tabellenplatz","Punkte","Tore","Form · letzte 5"):
        tile=u.frm(shelf,u.PANEL);tile.pack(side="left",fill="both",expand=True,padx=3)
        u.lbl(tile,title,size=9,color=z.MUTED,padx=8,pady=3).pack(fill="x")
        v=values[title]=tk.StringVar(value="—")
        u.lbl(tile,textvariable=v,size=16,bold=True,padx=8,pady=3).pack(fill="x")
    agenda=u.frm(pane,u.PANEL);agenda.pack(fill="x",padx=10,pady=(0,7))
    last=tk.StringVar(value="Letztes Spiel: —")
    next0=tk.StringVar(value="Nächster Gegner: —")
    u.lbl(agenda,textvariable=last,wraplength=390,size=9,padx=8,pady=5).pack(side="left",expand=True,fill="x")
    u.lbl(agenda,textvariable=next0,wraplength=390,size=9,padx=8,pady=5).pack(side="left",expand=True,fill="x")
    clue=tk.StringVar()
    label=u.lbl(pane,textvariable=clue,size=9,color=z.AI,wraplength=700,padx=10,pady=4)
    label.pack(fill="x")
    label.bind("<Configure>",lambda e:label.configure(wraplength=max(140,e.width-20)))
    state={"token":0,"after":None,"revision":None}
    out=Queue()
    def read(force=False):
        rev=d.src
        if not force and rev==state["revision"]:return
        state["revision"]=rev;state["token"]+=1
        token=state["token"]
        for v in values.values():v.set("—")
        clue.set("");last.set("Letztes Spiel: —");next0.set("Nächster Gegner: —")
        if not rev:
            context.set("Noch kein Spielstand ausgewählt.")
            return
        doc=None
        if d.api:
            with d.api.lock:
                version,facts,_=d.api.analysis
                if version==rev:doc=facts
        ctx=StudioTools(d.root,rev,save_doc=doc)
        def work():
            result={}
            for n,a in (("get_current_career",{}),("get_league_table",{}),("get_fixtures",{"limit":5}),("analyze_opponent",{})):
                try:result[n]=ctx.invoke(n,a)
                except ToolError as exc:
                    result[n]={"status":exc.code}
            out.put((token,rev,result))
        threading.Thread(target=work,daemon=True,name="LEO Home Karten").start()
    def receive():
        while not out.empty():
            token,rev,f=out.get_nowait()
            if token!=state["token"] or rev!=d.src:continue
            base=f["get_current_career"]
            club=base.get("club") or {}
            context.set((club.get("club") or "Kein betreuter Verein bestätigt")+" · FM-Datum: "+(base.get("date") or "offen"))
            table=f["get_league_table"]
            if table.get("unique"):
                r=table["tables"][0]
                p=r.get("own",{})
                context.set(context.get()+" · "+str(r.get("competition") or "Wettbewerb offen"))
                for title,k in (("Tabellenplatz","position"),("Punkte","points")):
                    if p.get(k) is not None:values[title].set(str(p[k]))
                if p.get("goals_for") is not None and p.get("goals_against") is not None:
                    values["Tore"].set(f'{p["goals_for"]} : {p["goals_against"]}')
            if fixtures:=f["get_fixtures"].get("rows"):
                r=fixtures[0]
                last.set(f'Letztes Spiel: {r["score"]["own"]}:{r["score"]["other"]} gegen {r["opponent"]}')
                def form(m):
                    a,b=m["score"]["own"],m["score"]["other"]
                    return "S" if a>b else "U" if a==b else "N"
                values["Form · letzte 5"].set(" ".join(form(r) for r in reversed(fixtures)))
                n=sum(r["reports"]["own"] and r["reports"]["other"] for r in fixtures)
                clue.set(f"LEO · {n} von {len(fixtures)} jüngsten Spielen mit Berichten für beide Seiten. Fehlende Kennzahlen bleiben offen.")
            if n:=f["analyze_opponent"].get("next"):
                next0.set(f'Nächster Gegner: {n["name"]} · {n["date"]}')
        if pane.winfo_exists():
            read()
            state["after"]=pane.after(300,receive)
    def cancel(event):
        if event.widget is pane and state["after"] is not None:
            pane.after_cancel(state["after"]);state["after"]=None
    pane.bind("<Destroy>",cancel,add="+")
    receive()
    return lambda:read(force=True) if pane.winfo_exists() else None

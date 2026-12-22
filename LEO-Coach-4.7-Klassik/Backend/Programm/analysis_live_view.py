"""Live dashboard for the opted-in loopback match source."""

import studio_edition as edition
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

import analysis_live as live
import zipper_theme as z
from fm_map_hover import get as hover


def open_live(d,u,club,coach,parent=None,back=None):
    from analysis_view import popup,canvas,tree,pitch,num
    source=d.src
    if parent is None:
        w=popup(d,u,"Live-Spieltag","Momentaufnahme aus FMMatchLens · keine gespeicherten Werte als live ausgegeben")
    else:
        w=u.frm(parent,u.BG);w.grid(row=0,column=0,columnspan=3,rowspan=3,sticky="nsew")
    status=tk.StringVar(value="Suche nach dem lokalen Live-Leser …")
    bar=z.border(u.frm(w,z.PANEL));bar.pack(fill="x",padx=12,pady=4)
    intro=u.frm(bar,z.PANEL);intro.pack(side="left",fill="x",expand=True)
    z.tag(intro,u,"QUELLE  /  LOKALER FM-SPIELTAG").pack(fill="x")
    header=u.lbl(intro,textvariable=status,size=12,color=u.TEAL,padx=8,pady=5,wraplength=1050)
    header.pack(fill="x")
    u.lbl(intro,"Verbindet sich automatisch im Hintergrund. Spielberichte aus dem Save bleiben separat.",9,
          color=u.MUTED,padx=8,pady=3).pack(fill="x")
    if back:u.btn(bar,"Zu gespeicherten Berichten",back).pack(side="right",padx=7)

    rail=u.frm(w);rail.pack(fill="x",padx=12)
    who=ttk.Combobox(rail,state="readonly",values=("Eigene Mannschaft","Gegner"),width=19)
    who.pack(side="left",padx=3);who.current(0)
    people=ttk.Combobox(rail,state="readonly",width=28)
    people.pack(side="left",padx=3)
    phase=ttk.Combobox(rail,state="readonly",values=("Alle Phasen","Mit Ball","Ohne Ball"),width=16)
    phase.pack(side="left",padx=3);phase.current(0)
    tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=12,pady=5)
    def tab(title):
        f=u.frm(tabs);tabs.add(f,text=title);return f
    panel,act,spatial,heat,players,duos=map(tab,("Mannschaft","Aktionsstrom","Live-Feld / Passkarte","Positions-Heatmap","Spieler","Duos live"))
    teamtab=tree(panel,u,(("metric","Kennzahl"),("value","Eigene"),("other","Gegner")),[],height=12)
    events=tree(act,u,(("min","Tick"),("name","Aktion"),("value","Spieler"),("other","Empfänger")),[],height=12)
    playertab=tree(players,u,(("metric","Spieler-Kennzahl"),("value","Wert")),[],height=12)
    duotab=tree(duos,u,(("name","Abspieler → Annehmer"),("a","Pässe"),("b","Flanken"),("value","Angekommen")),[],height=12)
    u.lbl(duos,"Nur vom Feed gemeldete Verbindungen. Keine Assist- oder Chancenqualität ohne Schussverknüpfung.",
          9,u.MUTED,padx=10,pady=4).pack(fill="x",before=duotab.master)
    u.lbl(heat,"Seit Öffnen dieses Fensters erfasste Positionen, keine vollständige FM-Heatmap der Partie. Mit/ohne Ball nur bei bekannter Ballbesitzseite.",
          9,u.MUTED,padx=10,pady=4,wraplength=820).pack(fill="x")
    state={"snap":None,"options":[],"same_since":0.0};sample=live.Samples();responses=queue.Queue()
    pending=False
    def scope(s):
        return s["own"] if who.current()==0 else "away" if s["own"]=="home" else "home"
    def prepare(c):
        c.delete("all");tip=hover(c);tip.set("")
        w,h=c.winfo_width(),c.winfo_height()
        if min(w,h)<60 or state["snap"] is None:return None,tip
        xy,_,_=pitch(c,w,h)
        return lambda pt:xy((pt[0]+1)/2,(pt[1]+1)/2),tip
    def field(c):
        screen,tip=prepare(c)
        if screen is None:return
        s=state["snap"];side=scope(s);hints={}
        for e in s["events"][-700:]:
            if e["side"]!=side or e["type"] not in (7,8,9,10,11,12,13,14,15,16) or not e["xy"] or not e["end"]:continue
            k=c.create_line(*screen(e["xy"]),*screen(e["end"]),fill=z.TEAL if e["type"] in (7,12) else z.OPPONENT,
                            width=1,activewidth=3,arrow="last")
            hints[k]=f'Tick {e["tick"]} · {e["event"]} · gemeldete XY-Endpunkte'
        for p in s["players"]:
            if not p["xy"]:continue
            x,y=screen(p["xy"]);k=c.create_oval(x-5,y-5,x+5,y+5,fill=z.INK if p["side"]==side else z.OPPONENT,outline="")
            hints[k]=p["name"]
        tip.set("Aktuelle Positionen und Pässe/Flanken aus dem lokalen Feed · native Achsen",hints)
    def heatmap(c):
        screen,_=prepare(c)
        if screen is None:return
        side=scope(state["snap"])
        selected=state["options"][people.current()] if 0<=people.current()<len(state["options"]) else None
        wanted=(None,"MB","OB")[phase.current()]
        from collections import Counter
        out=Counter()
        for (tm,id,phase0,cell),n in sample.grids.items():
            if tm==side and (selected is None or selected==id) and (wanted is None or phase0==wanted):out[cell]+=n
        peak=max(out.values(),default=1)
        for (x,y),n in out.items():
            a=(n/peak)**.55; color=f"#{int(25+180*a):02x}{int(59+157*a):02x}{int(44+49*a):02x}"
            c.create_rectangle(*screen((x/6.5-1,y/10-1)),*screen(((x+1)/6.5-1,(y+1)/10-1)),fill=color,outline="")
        c.create_text(8,7,text=f"{sum(out.values())} Live-Positionsproben · native Achsen",fill=z.INK,anchor="nw")
    pitchview=canvas(spatial,field);heatview=canvas(heat,heatmap)
    def replace(t,rows):
        t.delete(*t.get_children())
        for row in rows:t.insert("","end",values=row)
    def paint(_=None):
        s=state["snap"]
        if not s:
            for t in (teamtab,events,playertab,duotab):replace(t,[])
            field(pitchview);heatmap(heatview);return
        a,b=s["own"],"away" if s["own"]=="home" else "home"
        own,opp=s["team"][a],s["team"][b]
        replace(teamtab,[(text,num(own.get(k),2),num(opp.get(k),2)) for k,text in live.TEAM_FIELDS.items()])
        side=scope(s)
        ids=[p for p in s["players"] if p["side"]==side]
        idx=people.current()
        old=state["options"][idx] if 0<=idx<len(state["options"]) else None
        options=[None,*[p["id"] for p in ids]]
        people.configure(values=("Gesamte Mannschaft",*[p["name"] for p in ids]));people.current(options.index(old) if old in options else 0)
        state["options"]=options
        p=next((x for x in ids if x["id"]==old),None)
        replace(playertab,[(text,num(p["stats"].get(k),2)) for k,text in live.PLAYER_FIELDS.items()] if p else [])
        names={p["id"]:p["name"] for p in ids}
        rows=[e for e in s["events"] if e["side"]==side and (old is None or old in (e["actor"],e["recipient"]))]
        replace(events,[(e["tick"],e["event"],names.get(e["actor"],"—"),names.get(e["recipient"],"—"))
                        for e in reversed(rows[-300:])])
        from collections import Counter
        pairs=Counter((e["actor"],e["recipient"],e["type"]) for e in rows if e["actor"] in names and e["recipient"] in names)
        matches={(a,b) for a,b,k in pairs}
        ranked=sorted(matches,key=lambda k:-(pairs[*k,7]+pairs[*k,12]))
        replace(duotab,[(f"{names[a]} → {names[b]}",pairs[a,b,7],pairs[a,b,12],pairs[a,b,7]+pairs[a,b,12]) for a,b in ranked])
        field(pitchview);heatmap(heatview)
    def worker():
        try:responses.put((live.capture(club),None))
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            responses.put((None,str(e)[:165] if isinstance(e,ValueError) else "Live-Format vom FM-Build unbekannt."))
    def poll():
        nonlocal pending
        if not w.winfo_exists():return
        if d.src!=source:
            if getattr(d,"api",None):d.api.publish_live(None)
            status.set("Save gewechselt. Live-Ansicht neu öffnen.");return
        try:s,err=responses.get_nowait()
        except queue.Empty:
            if pending:w.after(180,poll);return
        else:
            pending=False
            old=state["snap"]
            now=time.monotonic()
            if s:
                if not old or (old["match"],old["tick"])!=(s["match"],s["tick"]):state["same_since"]=now
                s["frozen"]=now-state["same_since"]>5
                d.live_match_snapshot=(source,s)
                if getattr(d,"api",None):d.api.publish_live(s)
                sample.feed(s)
                status.set(("LIVE · Tick unverändert (Pause möglich)" if s["frozen"] else "LIVE")+
                           f' · {s["names"]["home"]} / {s["names"]["away"]} · Tick {s["tick"]}'+
                           (" · Ereignisse nicht verfügbar" if not s["events_available"] else ""))
            else:
                d.live_match_snapshot=None;sample.__init__()
                if getattr(d,"api",None):d.api.publish_live(None)
                status.set((err or "Live-Quelle nicht verfügbar.")+" · Gespeicherte Berichte separat")
            state["snap"]=s
            if s is not None or old is not None:paint()
            w.after(1050 if s else 2600,poll);return
        pending=True
        threading.Thread(target=worker,daemon=True,name="LEO Live Match").start()
        w.after(165,poll)
    def ask():
        s=state["snap"]
        if d.src!=source or not s or time.monotonic()-s["at"]>5:return
        coach({"Live-Spieltag":{"Partie":s["names"],"Tick":s["tick"],"Unverändert":s["frozen"],
              "Seiten":s["team"],"Ereignisse":s["events"][-18:],"Quelle":s["source"],
              "Grenze":"Live-Teilstand; keine gespeicherten Daten als gegenwärtig und kein xG pro Einzelschuss in dieser Abfrage."}})
    if edition.WITH_AI:
        u.btn(w,"Live mit Leo besprechen",ask,True).pack(anchor="e",padx=12,pady=4)
    for box in (who,people,phase):box.bind("<<ComboboxSelected>>",paint)
    def stopped(e):
        if e.widget is w and state["snap"] is not None and getattr(d,"live_match_snapshot",None)==(source,state["snap"]):
            d.live_match_snapshot=None
            if getattr(d,"api",None):d.api.publish_live(None)
    w.bind("<Destroy>",stopped,add="+")
    pending=False;poll()
    return w

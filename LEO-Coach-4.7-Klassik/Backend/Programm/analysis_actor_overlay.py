"""Historical player map: event positions and genuine native heat remain separate."""

import studio_edition as edition
from collections import Counter, defaultdict
from math import isfinite
import tkinter as tk
from tkinter import ttk
import zipper_theme as z
import fm_retained_maps as maps
import fm_retained_view as native
from fm_map_hover import get as hover

GROUPS=("Alle","Offensiv","Defensiv","Mit Ball","Ohne Ball")


def actor_events(game,side):
    data=game.get("retained_events") or {}
    result=defaultdict(list)
    for bucket,name in ((data.get("passes"),"Pass"),(game.get("retained_crosses"),"Flanke"),
                        (data.get("shots"),"Schuss"),(data.get("actions"),"Aktion")):
        for r in (bucket or {}).get(side,()):
            a=r.get("actor")
            if type(a) is not int or not 0<=a<255 or (name=="Pass" and not r.get("counted",True)):continue
            kind=("Tor" if r.get("result")=="Tor" else "Schuss") if name=="Schuss" else r.get("type") or name
            active=name!="Aktion" or kind=="Dribbling"
            defensive=kind.startswith(("Tackling","Ball fest","Ball abge","Ball zur")) or kind=="Ballgewinn"
            orientation="Offensiv" if active or kind=="Ballverlust" else "Defensiv" if defensive else None
            # An individual touch confirms possession at that action, not the team's shape.
            phase="Mit Ball" if active else "Ohne Ball" if kind.startswith(("Ball fest","Ball abge","Ball zur")) else None
            result[a].append((r,kind,orientation,phase))
    return {i:sorted(rows,key=lambda x:(x[0].get("clock",-1),x[0].get("id",x[0].get("event",-1)))) for i,rows in result.items()}


def player_choices(game,packet,side):
    from analysis_duos import match_study, bridge_for
    by_actor=actor_events(game,side)
    team=game.get("opponent_id" if side=="other" else "team_id")
    report=native.selected_report(packet,team);edges=maps.edges(report)
    names={p.get("canonical_person_id"):p.get("person_name") for p in (report or {}).get("average_positions",[])}
    for a,b,x,y,_ in edges:names[a]=x;names[b]=y
    study=match_study(game,side)
    linked={}
    if study and edges:
        for (a,b),rows in bridge_for(study,edges).items():
            for r in rows:linked[r["actor"]]=a;linked[r["receiver"]]=b
    confirmed = (study or {}).get("confirmed",{})
    # History UIDs and native packet IDs are separate namespaces.
    linked = {slot:uid for slot,uid in linked.items()
              if slot not in confirmed or names.get(uid)==confirmed[slot]}
    by_uid={uid:i for i,uid in linked.items() if i in by_actor}
    native_people=set(maps.average_xy(report))|{i for t,i in (packet or {}).get("reports",{}) if t==team and i is not None}
    options=[(uid,by_uid.get(uid),names.get(uid) or f"Spieler-ID {uid}") for uid in sorted(native_people|set(by_uid),key=lambda i:(str(names.get(i) or ""),i))]
    from analysis_save_maps import participants
    save_roster=participants(game,side)
    options.extend((None,i,save_roster.get(i,(confirmed.get(i) or f"Slot {i+1} · Name nicht bestätigt",None))[0])
                   for i in save_roster if isinstance(i,int) and i not in linked)
    represented={label.casefold() for _,_,label in options}
    for _,(label,row) in save_roster.items():
        if row and row["name"].casefold() not in represented:
            options.append((("match",str(row["id"])),None,row["name"]+" · nur Spielbericht"))
            represented.add(row["name"].casefold())
    return team,report,by_actor,options


def open_overlay(d,u,game,packet,side="own",coach=None,preferred=None):
    from analysis_view import popup,canvas,tree,pitch,num
    origin=d.src
    team,report,by_actor,choices=player_choices(game,packet,side)
    title=f'{game["date"]} · {game["gf"]}:{game["ga"]} {game["opponent"]}'
    w=popup(d,u,"Spieler-Overlay",title+" · gespeicherte Partie")
    toolbar=u.frm(w);toolbar.pack(fill="x",padx=12)
    picker=ttk.Combobox(toolbar,state="readonly" if choices else "disabled",values=[n for _,_,n in choices],width=31)
    picker.pack(side="left",padx=4)
    if choices and preferred is None:picker.current(0)
    elif preferred is not None:
        p=next((i for i,(uid,_,label) in enumerate(choices) if uid==preferred[0] and label==preferred[1]),None)
        if p is None:
            same=[i for i,(uid,_,label) in enumerate(choices) if uid==("match",str(preferred[0])) and label.startswith(str(preferred[1])+" · ")]
            if len(same)==1:p=same[0]
        if p is None:picker.set("Name für diese Partie nicht bestätigt")
        else:picker.current(p)
    scope=ttk.Combobox(toolbar,state="readonly",values=GROUPS,width=16);scope.pack(side="left");scope.current(0)
    layer=ttk.Combobox(toolbar,state="readonly",values=("Ø-Positionen: Spieler wählen","Heatmap des Spielers"),width=29)
    layer.pack(side="right");layer.current(1 if preferred or not maps.average_xy(report) else 0)
    note=tk.StringVar()
    u.lbl(w,textvariable=note,size=9,padx=12,pady=4,wraplength=1050).pack(fill="x")
    panels=u.frm(w);panels.pack(fill="both",expand=True,padx=12)
    for i in (0,1):panels.columnconfigure(i,weight=1,uniform="actor_pitch")
    panels.rowconfigure(0,weight=1)
    left=z.border(u.frm(panels,z.PANEL));left.grid(row=0,column=0,padx=(0,5),sticky="nsew")
    right=z.border(u.frm(panels,z.PANEL));right.grid(row=0,column=1,padx=(5,0),sticky="nsew")
    z.tag(left,u,"AKTIONSORTE · ANGRIFF ↑").pack(fill="x")
    z.tag(right,u,"FM-HEATMAP / Ø-POSITIONEN · NATIVE ACHSEN").pack(fill="x")
    state={"visible":[],"ids":{}}
    def chosen():
        i=picker.current()
        return choices[i] if 0<=i<len(choices) else (None,None,picker.get() or "Kein Spieler belegt")
    def select(i):
        picker.current(i);layer.current(1);update()
    def draw_native(c):
        person,_,_=chosen()
        if layer.current()==1:
            native.paint(c,native.selected_report(packet,team,person) if person is not None else None,"Heatmap")
            return
        c.delete("all");tip=hover(c);tip.set("")
        sw,sh=c.winfo_width(),c.winfo_height()
        if min(sw,sh)<80:return
        xy,_,_=pitch(c,sw,sh);positions=maps.average_xy(report);hints={}
        for i,(uid,_,label) in enumerate(choices):
            if uid not in positions:continue
            x,y=xy(*positions[uid]);tag=f"player_{i}"
            mark=c.create_oval(x-7,y-7,x+7,y+7,fill=z.TEAL if i==picker.current() else z.INK,outline=z.DARK,tags=tag)
            text=c.create_text(x,y+15,text=label[:22],fill=z.INK,font=("Segoe UI",8),tags=tag)
            for k in (mark,text):hints[k]=label+" · gespeicherte Ø-Position"
            c.tag_bind(tag,"<Button-1>",lambda _,i=i:select(i))
        if not hints:c.create_text(sw/2,sh/2,text="Keine belegten Ø-Positionen",fill=z.MUTED)
        tip.set("Ø-Positionen der Partie, keine Startelf",hints)
    def draw_events(c):
        c.delete("all");tip=hover(c);tip.set("")
        sw,sh=c.winfo_width(),c.winfo_height()
        if min(sw,sh)<80:return
        xy,_,_=pitch(c,sw,sh);hints={}
        for i,(r,kind,orientation,phase) in enumerate(state["visible"]):
            pt=r.get("start")
            if not isinstance(pt,(list,tuple)) or len(pt)!=2 or not all(type(v) in (float,int) and isfinite(v) and abs(v)<=1.2 for v in pt):continue
            fx,fy=(max(-1,min(1,q)) for q in pt)
            x,y=xy((1+fx)/2,(1-fy)/2)
            tag=f"event_{i}"
            mark=c.create_oval(x-4,y-4,x+4,y+4,fill=z.NEUTRAL if kind=="Tor" else z.DEFENCE if orientation=="Defensiv" else z.TEAL,outline=z.BG,tags=("actor-event",tag))
            hints[mark]=f'{r.get("minute",0)}:{r.get("second",0):02d} · {kind}\n{r.get("result") or r.get("outcome") or phase or "Ereignisort"}'
            c.tag_bind(tag,"<Button-1>",lambda _,i=i:jump(i))
        if not hints:c.create_text(sw/2,sh/2,text="Keine belegten Aktionsorte für diese Auswahl",fill=z.MUTED,width=sw-20)
        tip.set("Türkis: offensiv · Blau: defensiv · Gold: Tor",hints)
    cp=canvas(left,draw_events);cn=canvas(right,draw_native)
    grid=u.frm(w);grid.pack(fill="x")
    table=tree(grid,u,(("min","Zeit"),("name","Aktion"),("phase","Ballbezug der Aktion"),("other","Ergebnis"),("value","xG")),[],height=5)
    def jump(i):
        if k:=state["ids"].get(i):table.selection_set(k);table.see(k)
    def update(_=None):
        person,slot,label=chosen();group=scope.get()
        rows=by_actor.get(slot,[])
        state["visible"]=[v for v in rows if group=="Alle" or group in v[2:]]
        table.delete(*table.get_children());state["ids"].clear()
        for i,(r,kind,orientation,phase) in enumerate(state["visible"]):
            shot=r.get("shot") or {}
            state["ids"][i]=table.insert("","end",values=(f'{r.get("minute",0)}:{r.get("second",0):02d}',kind,
                phase or "Nicht belegt",r.get("outcome") or r.get("result") or "—",num(r.get("xg",shot.get("xg")),3)))
        heat=maps.heat(native.selected_report(packet,team,person)) if person is not None else None
        note.set(f'{label} · {len(state["visible"])}/{len(rows)} Aktionen · Spieler-Heatmap '+("belegt" if heat else "nicht belegt")+
                 ". Die Karten haben verschiedene Achsen und werden nicht übereinandergelegt.")
        if slot is not None:
            from analysis_save_maps import pass_text
            passrows=[r for r,kind,_,_ in state["visible"] if kind=="Pass"]
            if passrows:note.set(note.get()+" · "+pass_text(passrows))
        draw_events(cp);draw_native(cn)
    def ask():
        if d.src!=origin:return
        _,slot,label=chosen();selected=table.selection()
        match=next((i for i,j in state["ids"].items() if selected and j==selected[0]),None)
        coach({"Spieler-Overlay":{"Partie":title,"Spieler":label,"Filter":scope.get(),
               "Aktionszahlen":dict(Counter(v[1] for v in state["visible"])),
               "Markierte Aktion":state["visible"][match] if match is not None else None,
               "Grenze":"Gespeicherte Aktionsorte. Keine Laufspur oder Heatmap aus Ereignissen abgeleitet."}})
    if edition.WITH_AI:
        if coach:u.btn(w,"Spieler mit Leo besprechen",ask,True).pack(anchor="e",padx=12,pady=4)
    for b in (picker,scope,layer):b.bind("<<ComboboxSelected>>",update)
    update();return w

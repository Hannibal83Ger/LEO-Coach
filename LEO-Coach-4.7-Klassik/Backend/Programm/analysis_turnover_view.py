"""Interactive offline turnovers: map, window and recorded neighbouring events."""

import studio_edition as edition
import tkinter as tk

import analysis_turnovers as logic
import analysis_defense as defense
import zipper_theme as z
import career_bus as bus


def open_studio(d,u,record,journal,coach):
    from analysis_view import popup,pitch,canvas,tree,num
    from analysis_advanced_view import _combo
    src=d.src
    w=popup(d,u,"Ballwechsel & Folgeaktionen",f'{record["date"]} · {record["home"]} – {record["away"]} · abgeschlossene Aufzeichnung')
    bar=u.frm(w);bar.pack(fill="x",padx=12,pady=4)
    who=_combo(bar,("Eigene Mannschaft","Gegner"),21);who.pack(side="left")
    kind=_combo(bar,("Ballverluste","Ballgewinne"),16);kind.pack(side="left",padx=5)
    span=_combo(bar,[f"{s} Sekunden" for s in logic.WINDOWS],15);span.current(2);span.pack(side="left")
    phases=_combo(bar,("Alle Halbzeiten","1. Halbzeit","2. Halbzeit","Zeit offen"),18)
    phases.pack(side="left",padx=5)
    u.lbl(w,"Nur explizit aufgezeichnete Ballwechsel. Fehlpass allein zählt nicht. Folgeaktion bedeutet nicht Ursache.",
          9,z.MUTED,padx=12,pady=4).pack(fill="x")
    status=tk.StringVar()
    u.lbl(w,textvariable=status,size=10,color=z.TEAL,padx=12,pady=4,wraplength=1050).pack(fill="x")
    stage=u.frm(w);stage.pack(fill="both",expand=True)
    left=z.border(u.frm(stage,z.PANEL));left.pack(side="left",fill="both",expand=True,padx=(12,5))
    right=z.border(u.frm(stage,z.PANEL));right.pack(side="right",fill="both",expand=True,padx=(5,12))
    z.tag(left,u,"01  /  BALLWECHSEL AUF DEM FELD").pack(fill="x")
    z.tag(right,u,"02  /  BELEGTE EREIGNISSE").pack(fill="x")
    listing=tree(right,u,(("min","Uhr"),("name","Spieler / Zone"),("value","Folgeabschluss"),("other","Folgewechsel")),[],height=6)
    listing.column("name",width=240)
    label=tk.StringVar(value="Keine Auswahl")
    u.lbl(right,textvariable=label,size=9,color=z.AI,padx=10,pady=3,wraplength=450).pack(fill="x")
    timeline=tree(right,u,(("min","± Sekunden"),("action","Aktion"),("name","Spieler / Team")),[],height=6)
    timeline.column("action",width=170)
    count=tk.StringVar()
    u.lbl(left,textvariable=count,size=9,color=z.MUTED,padx=10,wraplength=440,pady=4).pack(fill="x")
    current={};hits={};cache={};display=[];state={"zone":None,"selected":None}
    def team():return record["own"] if who.current()==0 else ("away" if record["own"]=="home" else "home")
    def choice():return team(),("loss" if kind.current()==0 else "gain"),logic.WINDOWS[span.current()]
    def paint(c):
        c.delete("all");hits.clear()
        ww,hh=c.winfo_width(),c.winfo_height()
        if ww<80 or hh<80:return
        xy,_,_=pitch(c,ww,hh)
        current["corners"]=(xy(0,0),xy(1,1))
        for i in (1,2):
            c.create_line(*xy(i/3,0),*xy(i/3,1),fill=z.MARK,dash=(4,3))
            c.create_line(*xy(0,i/3),*xy(1,i/3),fill=z.MARK,dash=(4,3))
        if state["zone"] is not None:
            xx,yy=state["zone"]
            c.create_rectangle(*xy(xx/3,yy/3),*xy((xx+1)/3,(yy+1)/3),outline=z.NEUTRAL,width=2)
        for ix,r in enumerate(display[-400:]):
            p=r["event"].get("start")
            if not p:continue
            x,y=xy(*p);selected=r is state["selected"];rad=7 if selected else 4
            i=c.create_oval(x-rad,y-rad,x+rad,y+rad,fill=z.AI if selected else
                            z.OPPONENT if r["kind"]=="loss" else z.POSITIVE,outline=z.FACE if selected else "")
            hits[i]=str(ix)
        selected=state["selected"]
        if selected:
            for e,dt in selected["after"]:
                if dt is None or not e["start"] or e["type"] not in logic.SAMPLE_SHOTS:continue
                xx,yy=e["start"]
                if e["team"]!=team():xx,yy=1-xx,1-yy
                x,y=xy(xx,yy);accent=z.NEUTRAL
                c.create_polygon(x,y-6,x+6,y,x,y+6,x-6,y,outline=accent,fill="")
        elif not display:
            c.create_text(ww/2,hh/2,text="Keine aufgezeichneten Wechsel in der Auswahl",fill=z.MUTED)
    c=canvas(left,paint)
    def fill_events(r):
        timeline.delete(*timeline.get_children())
        if not r:
            label.set("Kein Ereignis gewählt");return
        for e,delta in [*r["before"],(r["event"],0),*r["after"]]:
            desc=logic.description(record,e)
            timeline.insert("","end",values=("Anker" if e is r["event"] else num(delta,2),
                            desc["Aktion"],desc["Spieler"]+" · "+desc["Team"]))
        label.set(r["stop"]+" · — = Zeit oder Folge nicht belegt")
    def select(_=None):
        found=listing.selection()
        if not found:return
        r=display[-400:][int(found[0])]
        state["selected"]=r
        fill_events(r);paint(c)
    def redraw(_=None,reset=True):
        if reset:state["zone"]=None
        key=choice()
        if key not in cache:cache[key]=logic.build(record,*key)
        result=cache[key]
        active=phases.current()
        display[:]=[r for r in result if ((active==0) or (active in (1,2) and r["clock"] and r["clock"][1]==active)
                           or (active==3 and r["clock"] is None)) and
                           (state["zone"] is None or r["zone"]==state["zone"])]
        state["selected"]=None;listing.delete(*listing.get_children())
        for i,r in enumerate(display[-400:]):
            desc=logic.description(record,r["event"])
            zone=defense.zone_name(r["zone"]) if r["zone"] is not None else "Ort offen"
            listing.insert("","end",iid=str(i),values=(logic.time_label(r["clock"]),desc["Spieler"]+" · "+zone,
                           num(r["outcome"]["shot"],2),num(r["outcome"]["next_turn"],2)))
        fill_events(None)
        brief=logic.brief(display)
        status.set(f'{len(display)} Ballwechsel · {brief["Mit zuordenbarer Uhr"]} mit Uhr · '
                   f'{brief["Mit belegtem Folgeabschluss"]} mit belegtem Folgeabschluss · '
                   f'{brief["Mit belegtem erneutem Wechsel"]} mit erneutem Wechsel')
        count.set(("Zonenfilter: "+defense.zone_name(state["zone"]) if state["zone"] is not None else "Klick auf einen Punkt oder eine Startzone.")+
                  (" · letzte 400 sichtbare Wechsel" if len(display)>400 else ""))
        paint(c)
    def click(e):
        hit=next((hits[i] for i in reversed(c.find_overlapping(e.x-3,e.y-3,e.x+3,e.y+3)) if i in hits),None)
        if hit is not None:
            listing.selection_set(hit);listing.see(hit);select();return
        bounds=current.get("corners")
        if not bounds:return
        (x0,y0),(x1,y1)=bounds
        if not (x0<=e.x<=x1 and y0<=e.y<=y1):return
        zone=defense.zone(((e.x-x0)/(x1-x0),(e.y-y0)/(y1-y0)))
        state["zone"]=None if state["zone"]==zone else zone
        redraw(reset=False)
    def payload():
        r=state["selected"]
        context={"Datum":record["date"],"Paarung":[record["home"],record["away"]],"Seite":who.get(),
            "Auswahl":kind.get(),"Suchfenster (s)":choice()[2],"Halbzeit":phases.get(),
            "Quelle":"Abgeschlossene Match-Aufzeichnung; unvollständige Abdeckung möglich",
            "Beobachtung":logic.brief(display)}
        if r:
            context["Markierter Ballwechsel"]={**logic.description(record,r["event"]),
                "Uhr":logic.time_label(r["clock"]),"Zeitlich belegte Folgen (s)":r["outcome"],
                "Folgeereignisse":[{**logic.description(record,e),"Sekunden danach":dt} for e,dt in r["after"][:8]],
                "Grenze":r["stop"]}
        return context
    def persist():
        r=state["selected"]
        if r is None:status.set("Zum Merken einen Ballwechsel anklicken.");return
        if journal is None or d.src!=src:status.set("Der ursprüngliche Vereinsstand ist nicht mehr aktiv.");return
        e=r["event"]
        warning=bus.publish(d,journal,("Spielanalyse","Ballwechsel-Auswertung",
            f'{record["match"]}:{e.get("sequence",e["tick"])}:{choice()[2]}',"Abgeschlossene Aufzeichnung · keine Ursachenaussage",
            f'{record["date"]} · {kind.get()} · {logic.time_label(r["clock"])}',payload()))
        status.set(warning or "Auswahl im gemeinsamen Vereinsverlauf gespeichert.")
    controls=u.frm(w);controls.pack(fill="x",padx=12,pady=7)
    if edition.WITH_AI:
        u.btn(controls,"Auswahl mit Leo",lambda:coach({"Ballwechsel-Auswahl":payload()}),True).pack(side="right")
    u.btn(controls,"Ballwechsel im Verlauf merken",persist,state="normal" if journal else "disabled").pack(side="right",padx=5)
    u.lbl(controls,"Gelbe Raute: belegter Folgeschuss.",9,z.MUTED).pack(side="left")
    for x in (who,kind,span,phases):x.bind("<<ComboboxSelected>>",redraw)
    c.bind("<Button-1>",click);listing.bind("<<TreeviewSelect>>",select)
    redraw()
    return w

"""Match-scoped evidence desk and explicitly name-linked series."""

import studio_edition as edition
from collections import Counter
import tkinter as tk
from tkinter import ttk

import analysis_duos as model
import fm_retained_maps as native
import zipper_theme as z


def open_studio(d,u,game,games,packet,source_for,coach):
    from analysis_view import popup, tree, canvas, num, pitch
    from analysis_save_view import plot
    w=popup(d,u,"Duo & Szenenwirkung","Gespeicherte Einzelevents · Mit Ball / Ohne Ball nach belegter Aktion, nicht nach geschätzter Position")
    origin=d.src
    src_label=u.frm(w);src_label.pack(fill="x",padx=10)
    side=ttk.Combobox(src_label,state="readonly",values=("Eigene Mannschaft","Gegner"),width=19)
    side.pack(side="left",padx=3,pady=4);side.current(0)
    from role_synergy41 import popup_for_snapshot
    u.btn(src_label,"Rollenplan separat",lambda:popup_for_snapshot(d,u,"match"),False).pack(side="right",padx=5)
    caption=tk.StringVar()
    label=u.lbl(src_label,textvariable=caption,size=9,padx=10,pady=4,wraplength=920)
    label.pack(side="left",fill="x",expand=True)
    tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=10,pady=4)
    def tab(title):
        host=u.frm(tabs);tabs.add(host,text=title);return host
    match,people,linked,mb,ob,rec=map(tab,("Duos dieser Partie","Spielerwirkung","Über mehrere Partien","Mit Ball · Offensive",
                                        "Ohne Ball · Defensive","Torrezepte & Umschalten"))
    state={};selection={}
    team_old={};last_graph=[]
    def chart(c,k):
        items=state.get(k) or []
        plot(c,items,unit="Anzahl belegter Aktionen")
    chart_a=canvas(mb,lambda c:chart(c,"off_graph"))
    chart_d=canvas(ob,lambda c:chart(c,"def_graph"))
    def table(frame,cols):
        return tree(frame,u,cols,[],height=9)
    duo_table=table(match,(("name","Abspieler → Annehmer"),("a","Zuspiele"),("b","Flanken"),("c","Szenen"),
                           ("d","Szenen / 100"),("e","Kopf / Fuß"),("value","Anschluss-xG")))
    player_table=table(people,(("name","Spieler"),("a","Ballaktionen"),("b","Abspiel-Szenen"),("c","Annahme-Szenen"),
                                ("d","Szenen / 100 Abspiele"),("e","Schüsse"),("f","xG"),("g","Ballgewinn / -verlust")))
    series_table=table(linked,(("name","Namentliches Duo"),("a","Spiele im Netz"),("b","Pässe im Netz"),("c","Spiele mit Wirkung"),
                              ("d","Spiele mit Szenen"),("e","Wiederkehrender Hinweis"),("value","Anschluss-xG")))
    peer_label=tk.StringVar()
    message=u.lbl(people,textvariable=peer_label,size=9,padx=12,pady=4,wraplength=1050)
    message.pack(fill="x",before=player_table.master)
    repeated_label=tk.StringVar()
    u.lbl(rec,textvariable=repeated_label,size=9,padx=12,pady=4,wraplength=1050).pack(fill="x")
    off_table=table(mb,(("metric","Kennzahl"),("value","Belegt")))
    def_table=table(ob,(("metric","Kennzahl"),("value","Belegt")))
    scenes_table=table(rec,(("min","Zeit"),("name","Szene"),("a","Abspieler / Aktion"),("b","Empfänger / Folge"),
                             ("value","xG"),("c","Ergebnis")))
    views=(duo_table,player_table,series_table,off_table,def_table,scenes_table)
    def insert(table,row,proof=None):
        iid=table.insert("","end",values=row)
        if proof is not None: selection[table,iid]=proof
    def load(_=None):
        key="own" if side.current()==0 else "other"
        opp="other" if key=="own" else "own"
        state.clear();selection.clear()
        peer_label.set("Wirkung je 100 belegte Zuspiele. Frühe kleine Stichproben sind keine Einstufung des Spielers.")
        repeated_label.set("")
        for v in views:v.delete(*v.get_children())
        study=model.match_study(game,key)
        official=(packet or {}).get("reports",{}).get((game["team_id" if key=="own" else "opponent_id"],None))
        edges=native.edges(official)
        known=model.names_for(study,edges) if study else {}
        name=lambda k:known.get(k,"Slot "+str(k+1))
        if study:
            caption.set("Namen nur bei eindeutigem Netzabgleich, sonst Slots dieser Partie. Szene = FM-Marker oder unmittelbarer Nahabschluss; keine Rollenchemie.")
            ds=[(a,b,model.evidence(rows),rows) for (a,b),rows in study["pairs"].items()]
            # Volume and production side by side. Do not rank 1/1 above 5/20.
            for a,b,v,rows in sorted(ds,key=lambda r:(-r[2]["Szenen"],-r[2]["Zuspiele"],r[0],r[1])):
                title=name(a)+" → "+name(b)
                insert(duo_table,(title,v["Zuspiele"],v["Flanken"],v["Szenen"],num(v["Szenen je 100"]),
                    f'{v["Kopf"]}/{v["Fuß"]}',num(v["Anschluss-xG"],3)),
                    {"Duo":title,**v,"Einzelbelege":[{"Minute":r["minute"],"Sekunde":r["second"],"Art":r["kind"],
                                                      "Abschluss":r["shot"]} for r in rows if model.tags(r)][:15]})
            for i,v in sorted(study["players"].items(),key=lambda item:(-item[1]["Abspiel"]["Szenen"],-item[1]["Abspiel"]["Zuspiele"])):
                a,b=v["Abspiel"],v["Annahme"];n=v["Aktionen"]
                insert(player_table,(name(i),a["Zuspiele"],a["Szenen"],b["Szenen"],num(a["Szenen je 100"]),
                     v["Schüsse"],num(v["Eigene Schuss-xG"],3),f'{n.get("Ballgewinn",0)} / {n.get("Ballverlust",0)}'),
                     {"Spieler":name(i),**v})
            samples=[(i,r["Abspiel"]) for i,r in study["players"].items() if r["Abspiel"]["Zuspiele"]>=12]
            if len(samples)>=3:
                eligible=sorted(samples,key=lambda obj:-obj[1]["Vorsichtige Untergrenze"])
                i,v=eligible[0]
                peer_label.set(f'{name(i)}: {v["Szenen"]}/{v["Zuspiele"]} Abspiele mit Szene. Untergrenze am höchsten '
                               f'unter {len(samples)} Spielern mit ≥12 belegten Zuspielen. Rollen und Spielzeit sind nicht kontrolliert.')
            recovered=Counter(e["type"] for e in study["actions"])
            attack={"Pässe":len([p for p in study["passes"] if p["counted"]]), "Flanken":len(study["crosses"]),
                    "Schlüsselpässe":sum(r["key_pass"] for r in study["passes"]+study["crosses"]),
                    "Schüsse":len(study["shots"]),"Tore":sum(r["result"]=="Tor" for r in study["shots"]),
                    "Dribblings":recovered["Dribbling"],"Ballverluste":recovered["Ballverlust"]}
            defence={label:recovered[label] for label in model_actions if label not in ("Dribbling","Ballverlust")}
            state["off_graph"]=[(k,v,None) for k,v in attack.items()]
            state["def_graph"]=[(k,v,None) for k,v in list(defence.items())[:7]]
            for k,v in attack.items():insert(off_table,(k,v))
            for k,v in defence.items():insert(def_table,(k,v))
            insert(def_table,("Pressing: kein eindeutiger Ereignistyp","—"))
            recipes,trans=model.sequences(study,model.match_study(game,opp))
            for r in recipes:
                s=r["shot"]
                insert(scenes_table,(f'{r["minute"]}:{r["second"]:02}',r["kind"]+" · "+r["zone"],
                      name(r["actor"]),name(r["receiver"])+" · "+s["body"],num(s["xg"],3),s["result"]),
                      {"Art":"Direkter Anschlusskandidat",**r})
            for r in trans:
                e,s=r["Aktion"],r["Schuss"]
                insert(scenes_table,(f'{e["minute"]}:{e["second"]:02}',r["Art"],name(e["actor"]),
                      f'Schuss danach · {r["Sekunden"]} s',num(s["xg"],3),s["result"]),
                      {"Art":"Beobachtete Folge, keine Kausalbehauptung",**r})
        else:
            caption.set("Keine abgeglichenen Einzelevents für diese Partie. Verfügbare FM-Summen bleiben im Spielbericht.")
        patterns={}
        for m0 in games:
            pairs0,_=model.sequences(model.match_study(m0,key),None)
            for r in pairs0:
                pattern=(r["kind"],r["zone"],r["shot"]["body"])
                counts=patterns.setdefault(pattern,[set(),0,0])
                counts[0].add(tuple(m0["key"]));counts[1]+=1;counts[2]+=int(r["shot"]["result"]=="Tor")
        hits=sorted(((len(v[0]),v[1],v[2],p) for p,v in patterns.items() if len(v[0])>=2),reverse=True)
        repeated_label.set("Über mehrere Spiele: "+" · ".join(f'{"/".join(p)}: {j} Anschlüsse, {t} Tore in {n} Partien'
                                                              for n,j,t,p in hits[:2]) if hits else
                           "Noch kein direkter Abschluss-Ablauf in zwei abgeglichenen Partien wiedergefunden.")
        key2="series-"+key
        if key2 not in team_old:team_old[key2]=model.series(games,key,source_for)
        rows,n,m=team_old[key2]
        state.update(match=study is not None,
                     context={"Detailpartie":game["date"]+" · "+game["opponent"],"Seite":side.get(),
                              "Netzspiele":n,"Wirkungsspiele mit Namensabgleich":m,"Spiele im Zeitraum":len(games),"Wiederholte Abschlusswege":[{"Partien":n,"Szenen":j,"Tore":t,"Typ":p}
                              for n,j,t,p in hits[:5]]})
        for r in sorted(rows,key=lambda a:(not a["Wiederkehrender Hinweis"],-a["Passnetz Spiele"],-a["Passnetz Zuspiele"])):
            yes="Ja" if r["Wiederkehrender Hinweis"] else "Noch nicht" if r["Wirkung"] else "Nicht belegt"
            insert(series_table,(" → ".join(r["Namen"]),r["Passnetz Spiele"],r["Passnetz Zuspiele"],
                  r["Wirkungsspiele"],r["Positive Spiele"],yes,num((r["Wirkung"] or {}).get("Anschluss-xG"),3)),r)
        if not rows:
            insert(series_table,("Keine namentlich abgeglichenen Netze im Zeitraum",n,"—",m,"—","—","—"))
        chart(chart_a,"off_graph");chart(chart_d,"def_graph")
    def ask():
        if origin!=d.src:return
        i=tabs.index(tabs.select()); t=views[i];sel=t.selection()
        picked=selection.get((t,sel[0])) if sel else None
        payload={**state["context"],"Auswahl":picked,"Ansicht":tabs.tab(tabs.select(),"text"),
                 "Grenze":"Slots nur innerhalb der Partie. Ereignisphase bezeichnet die Aktion, nicht vollständige MB/OB-Zeit. "
                         "Zeitnaher Schuss ist kein Kausalbeweis. Wiederkehrend nur ab drei namentlich abgeglichenen Spielen mit mindestens zwei positiven Spielen und 15 belegten Zuspielen."}
        coach({"Duo & Szenenwirkung":payload})
    if edition.WITH_AI:
        u.btn(w,"Auswahl mit Leo besprechen",ask,True).pack(anchor="e",padx=12,pady=5)
    side.bind("<<ComboboxSelected>>",load);load()
    return w

from fm_saved_events import ACTIONS
model_actions=tuple(ACTIONS.values())

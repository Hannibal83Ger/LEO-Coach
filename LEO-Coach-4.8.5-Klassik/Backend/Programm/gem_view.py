"""Small native GEM report, using only precomputed facts."""
import math
import tkinter as tk
from tkinter import ttk

def report(parent,row,g):
    from desk import BG,PANEL,INK,MUTED,ACC,EDGE,FONT,frm,lbl,eur
    w=tk.Toplevel(parent,bg=BG);w.title("LEO / GEM / "+row["name"]);w.geometry("1120x760")
    w.transient(parent);w.bind("<Escape>",lambda _:w.destroy())
    head=frm(w,EDGE);head.pack(fill="x",padx=12,pady=12)
    lbl(head,row["name"],21,bold=True,padx=12).pack(fill="x")
    title="  /  ".join(name for name,_ in g["profile"][:2]) or "Rolle & Preis"
    lbl(head,title,11,ACC,padx=12).pack(fill="x",pady=(0,8))
    def mark(x):return "—" if x is None else str(x).replace(".",",")
    def money(x):return eur(x).replace(" €","") if x is not None else "—"
    tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=12,pady=(0,12))
    overview=frm(tabs,PANEL);tabs.add(overview,text="Bewertung")
    role=frm(tabs,PANEL);tabs.add(role,text="Spielweise & Kader")
    cash=frm(tabs,PANEL);tabs.add(cash,text="Transfer")
    stats=frm(tabs,PANEL);tabs.add(stats,text="Liga-Belege")
    from ability_compass46 import card
    if "raw" in row.keys():
        compass=frm(tabs,PANEL);tabs.add(compass,text="Attributkompass");card(compass,row).pack(fill="both",expand=True)
    def line(p,text,color=INK,bold=False):
        lbl(p,text,10,color,bold=bold,wraplength=790,padx=12,pady=4).pack(fill="x")
    line(overview,g["availability"]+"   ·   "+g["statement"]+"   ·   "+g["system"],ACC,True)
    p=frm(overview,PANEL);p.pack(fill="both",expand=True)
    left=frm(p,PANEL);left.pack(side="left",fill="both",expand=True,padx=8)
    for k in ("GEM","Qualität","Rollenqualität","Taktik","Preis-Leistung","Spezialisierung","Entwicklung","Kadermehrwert","Risiko","Vertrauen"):
        line(left,k+"  "+mark(g["ratings"].get(k))+"/100",ACC if k in {"GEM","Vertrauen"} else INK,bold=k=="GEM")
    canvas=tk.Canvas(p,width=360,height=300,bg=PANEL,highlightthickness=0)
    canvas.pack(side="right",fill="both",expand=True,padx=9)
    wanted=("Verwertung","Chancenerschließung","Defensive Intelligenz","Zweikampf","Aufbau","Lufthoheit",
            "Absicherung","Breite","Spielintelligenz","Technische Umsetzung","Kreative Lösungen","Kombinationsspiel",
            "Physis","Zuverlässigkeit","Pressingresistenz","Flanken","Mobilität","Belastbarkeit")
    parts=g["parts"]
    # Focus the radar on the chosen category instead of showing the same axes for every player.
    prof=g.get("profile") or []
    from gem_profiles import GOAL,IV,AV,ASSIST
    n=prof[0][0] if prof else ""
    if n in GOAL or "Torjäger" in n:
        preferred=("Verwertung","Chancenerschließung","Eigene Chancenerzeugung","Kopfballgefahr","Physis","Zuverlässigkeit")
    elif n in ASSIST or "Vorlagengeber" in n or "Chancenproduzent" in n:
        preferred=("Technische Umsetzung","Spielintelligenz","Kreative Lösungen","Kombinationsspiel","Flanken","Physis")
    elif n in IV:
        preferred=("Defensive Intelligenz","Zweikampf","Aufbau","Lufthoheit","Mobilität","Zuverlässigkeit")
    elif n in AV:
        preferred=("Absicherung","Breite","Aufbau","Pressingresistenz","Mobilität","Belastbarkeit")
    else:preferred=wanted
    axes=[(k,parts[k]) for k in preferred if k in parts][:6]
    def paint(event):
        canvas.delete("radar")
        cx=event.width/2;cy=event.height/2
        radius=max(20,min(113,cx-82,cy-36))
        if len(axes)<3:
            canvas.create_text(cx,cy,text="Nicht genug Daten für ein Radar",fill=MUTED,tags="radar");return
        def node(i,r):
            angle=2*math.pi*i/len(axes)-math.pi/2
            return cx+r*math.cos(angle),cy+r*math.sin(angle)
        for f in (.25,.5,.75,1):
            canvas.create_polygon(*[v for i in range(len(axes)) for v in node(i,radius*f)],
                                  fill="",outline=EDGE,width=1,tags="radar")
        for i,(k,v) in enumerate(axes):
            canvas.create_line(cx,cy,*node(i,radius),fill=EDGE,tags="radar")
            x,y=node(i,radius+20)
            canvas.create_text(x,y,text=k+"\n"+mark(v),fill=INK,font=(FONT,8),justify="center",tags="radar")
        canvas.create_polygon(*[u for i,(_,v) in enumerate(axes) for u in node(i,radius*v/100)],
                              fill="#1d5256",outline=ACC,width=2,tags="radar")
    canvas.bind("<Configure>",paint)
    if praxis:=g.get("practice473"):
        line(overview,praxis["focus"]+" · TEST · Praxisleistung "+mark(praxis["performance_score"])+"/100",ACC,True)
        line(overview,praxis["status"],MUTED)
        if praxis["focus"]=="Sturmduo: Knipser":line(overview,"TEST-Orientierung: mindestens 0,35 Tore ohne Elfmeter/90 und Praxiswert 50; keine garantierte Bundesliga-Eignung.",MUTED)
        line(stats,"PRAXIS-GEM · Leistungswert "+mark(praxis["performance_score"])+"/100",ACC,True)
        scope=praxis.get("league")
        line(stats,("Liga: "+scope["league"]+" · Datenstand "+scope["day"]+" · Saison "+str(scope["season"])) if scope else "Liga nicht eindeutig zugeordnet; kein Ligaperzentil.",MUTED)
        line(stats,"Liga-Kaderstärke (Median der Vereins-CA-Mittel): "+mark(praxis["league_strength"])+" · Zielliga "+mark(praxis["target_strength"]),MUTED)
        for key,rate in praxis["rates"].items():
            pct=praxis["percentiles"].get(key)
            line(stats,key+" /90 (Quote bei save_pct): "+mark(rate)+(f" · Perzentil {pct} ({praxis['bands'][key]}, n={praxis['samples'][key]})" if pct is not None else " · kein passender Ligavergleich"))
        if pair:=praxis.get("pair"):
            line(role,f"Sturmduo mit {pair['partner']}: {pair['score']}/100 · {pair['status']}",ACC,True)
        line(role,"Entwicklungsspielraum PA minus CA: "+mark(praxis["potential_gap"])+" · keine garantierte Entwicklung.",MUTED)
        line(cash,"Wechselbereitschaft und neue Gehaltsforderungen nicht belegt.",MUTED)
    if nat:=g.get("nationality474"):
        line(role,"Nationalität / Klub: "+nat["label"],ACC,True)
        line(role,"Spiel-UID: "+mark(nat["game_uid"])+" · von Save-lokaler UID getrennt",MUTED)
    if ag:=g.get("age475"):
        val=ag.get("index")
        line(overview,(f"ALTERS-GEM {val:.2f}/100 | {ag['age']} J. | {ag['position'].upper()} | n={ag['peers']}" if val is not None else "ALTERS-GEM: nicht verfuegbar"),ACC,True)
        line(role,"Perzentil im selben Save: gleiches Alter, Position und Wettbewerbskategorie; kein CA, keine Erfolgsgarantie. Absolute Kernattribute separat: "+mark(ag.get("absolute_core")),MUTED)
    if yb:=(g.get("practice473") or {}).get("youth_basis"):
        line(overview,"MENTALBASIS (TEST): "+mark(yb["score"])+" /100",ACC,True)
        line(role,"Mental "+mark(yb["mental"])+" · Charakter "+mark(yb["character"])+" · Körper "+mark(yb["physical"])+" /100; "+yb["model"],MUTED)
        if yb["risk"]:line(role,"Entwicklungsrisiken: "+", ".join(yb["risk"]),MUTED)
    if g["warnings"]:
        line(overview,"Prüfen: "+", ".join(f"{n} {mark(v)} (Orientierung {t})" for n,v,t in g["warnings"]),"#efbe78")
    if g["profile"]:
        line(role,"SCOUTINGPROFILE (LEO, KEINE FM-ROLLEN)",ACC,True)
        for name,val in g["profile"]:
            line(role,name+" · "+mark(round(5*val,1))+"/100")
    line(role,"MIT BALL / OHNE BALL",ACC,True)
    for combo in g["phases"]:
        line(role,"   /   ".join(f"{'MB' if ph=='ip' else 'OB'} {name} · {mark(s)}" for ph,name,s in combo))
    if g["alternatives"]:
        from role_panel import POSITIONS
        line(role,"Alternativen: "+", ".join(f"{POSITIONS.get(p,p).split(' · ')[0]} {mark(score)}/100 · Pos {mark(r)}" for p,score,r in g["alternatives"]))
    if g.get("traits"):line(role,"Spielermerkmale: "+", ".join(g["traits"]),MUTED)
    if current:=g["current"]:line(role,f"Kadervergleich: {current[0]} · Rollenwert {mark(current[1])}/100")
    for name,val,strength in g["pairs"]:line(role,f"Mögliche Ergänzung: {name} · {mark(val)}/100 · {strength} (Profilhypothese)")
    for name,val in g["target"]:line(role,f"Zielstürmer · {name}: {mark(val)}/100 (Profilabgleich)")
    f=g["financial"]
    line(cash,f["status"],ACC,True)
    line(cash,"Save-Marktwert: "+money(f["market"]))
    line(cash,"Beleg: "+(f["type"] or "—")+" · "+money(f["known"]))
    if f["estimate"]:line(cash,"Grobe Ablösespanne: "+" bis ".join(money(x) for x in f["estimate"]))
    if f["conditional"]:line(cash,"Bedingte Hinweise: "+", ".join(f["conditional"]))
    line(cash,"Bekanntes Wochengehalt: "+money(f["wage"]))
    line(cash,"Ablöseansatz + 52 Wochen aktuelles Gehalt: "+money(f["cost_12m"]))
    line(cash,"Restvertrag: "+mark(f["months"])+" Monate")
    line(cash,"Save-Währung. Neues Gehalt, Handgeld und Boni sind nicht eingerechnet. Klausel ≠ niedrigster Verhandlungspreis.",MUTED)
    line(stats,"Einsatzminuten (A-Team, Liga): "+mark(g["minutes"]),ACC,True)
    for name,val in g["stats"].items():line(stats,name+": "+mark(val))
    if not g["stats"]:line(stats,"Keine geeigneten Leistungsdaten in diesem Spielstand.",MUTED)
    elif (g["minutes"] or 0)<450:line(stats,"Kleine Stichprobe. Kein Einfluss auf die Wertung.",MUTED)
    else:line(stats,"Nicht liga- oder ballbesitzbereinigt. Umschülungsprofile sind nicht durch die bisherige Rolle belegt.",MUTED)
    return w

def price_compare(parent,rows,open_row):
    """Readable rank and cost labels; estimates are never plotted as hard fees."""
    from desk import BG,PANEL,INK,MUTED,ACC,EDGE,frm,lbl,eur
    w=tk.Toplevel(parent,bg=BG);w.title("LEO · GEM-Transfervergleich");w.geometry("980x600")
    w.transient(parent);w.bind("<Escape>",lambda _:w.destroy())
    hero=frm(w,EDGE);hero.pack(fill="x",padx=13,pady=(12,7))
    lbl(hero,"TRANSFERSTUDIO  /  KANDIDATENVERGLEICH",9,ACC,padx=15,pady=5,bold=True).pack(fill="x")
    lbl(hero,"Transferkosten und Rollenqualität",23,bold=True,padx=15,pady=3).pack(fill="x")
    lbl(hero,"Preisbeleg und Schätzung bleiben getrennt. Doppelklick öffnet das Spielerprofil.",10,MUTED,padx=15).pack(fill="x",pady=(0,9))
    summary=frm(w,BG);summary.pack(fill="x",padx=13,pady=5)
    actual=[r["advanced"] for r in rows if r.get("advanced")]
    known=sum(a["financial"]["known"] is not None for a in actual)
    estimated=sum(a["financial"]["known"] is None and bool(a["financial"]["estimate"]) for a in actual)
    for title,value in (("KANDIDATEN",len(actual)),("PREISBELEGE",known),("SCHÄTZUNGEN",estimated),("PREIS OFFEN",len(actual)-known-estimated)):
        card=frm(summary,PANEL);card.pack(side="left",expand=True,fill="x",padx=(0,6))
        lbl(card,title,8,ACC,padx=10,pady=3,bold=True).pack(fill="x")
        lbl(card,str(value),20,INK,padx=10,pady=5,bold=True).pack(fill="x")
    body=frm(w,PANEL);body.pack(fill="both",expand=True,padx=13,pady=12)
    columns=("name","fee","kind","role","fit","index")
    t=ttk.Treeview(body,columns=columns,show="headings",selectmode="browse")
    for k,label,width in zip(columns,("Spieler","Betrag","Preisbeleg","Rollenwert /100","Taktikfit /100","LEO-Index"),(225,125,155,112,112,90)):
        t.heading(k,text=label);t.column(k,width=width)
    v=ttk.Scrollbar(body,orient="vertical",command=t.yview);t.configure(yscrollcommand=v.set)
    v.pack(side="right",fill="y");t.pack(side="left",fill="both",expand=True)
    for r in rows:
        a=r.get("advanced")
        if not a:continue
        f=a["financial"];estimate=f["estimate"];known=f["known"]
        if known is not None:price,kind=eur(known).replace(" ?",""),f.get("type") or "Belegt"
        elif estimate:price,kind="bis "+eur(estimate[1]).replace(" ?",""),"Schätzung (Obergrenze)"
        else:price,kind="—","Nicht belegt"
        values=a["ratings"]
        t.insert("","end",iid=str(r["n"]),values=(r["name"],price,kind,values["Rollenqualität"],values["Taktik"],r.get("index46","—")))
    def go(_):
        if t.selection():open_row(int(t.selection()[0]))
    t.bind("<Double-1>",go);t.bind("<Return>",go)
    return w

# Preserve third-party callers but no longer present a scatter plot.
scatter=price_compare

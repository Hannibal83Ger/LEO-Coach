"""Small, local A/B notebook. Only user-labelled observed matches, no simulated claims."""
from datetime import datetime
import json
import career_bus as bus
import tkinter as tk
from tkinter import ttk

def match_identity(m):
    # The advice reader already deduplicates save records. A repeated display name on
    # one day still cannot be safely used twice in an experiment.
    return str(m.get("date",""))+" / "+str(m.get("opponent",""))

def record(trial,arm,match):
    if arm not in ("A","B") or not match.get("date") or not match.get("opponent"):
        raise ValueError("Für dieses Spiel fehlt eine eindeutige Referenz.")
    k=match_identity(match)
    if any(entry["key"]==k for group in trial["observed"].values() for entry in group):
        raise ValueError("Diese Partie ist bereits zugeordnet. Ein Spiel darf nicht in A und B stehen.")
    trial["observed"][arm].append({**match,"key":k})

def summarize(games):
    n=len(games)
    total=sum(3 if g["gf"]>g["ga"] else 1 if g["gf"]==g["ga"] else 0 for g in games)
    sources=[g for g in games if g.get("stats") and g.get("against") and
             g["stats"].get("expected_goals") is not None and g["against"].get("expected_goals") is not None]
    shooting=[g for g in sources if g["stats"].get("shots")]
    goals=sum(g["gf"] for g in games)
    allowed=sum(g["ga"] for g in games)
    val={"matches":n,"goals":goals,"against":allowed,"ppm":total/n if n else None,"coverage":len(sources),
         "xgd":sum(g["stats"]["expected_goals"]-g["against"]["expected_goals"] for g in sources)/len(sources) if sources else None}
    val["xgps"]=sum(g["stats"]["expected_goals"] for g in shooting)/sum(g["stats"]["shots"] for g in shooting) if shooting else None
    return val

def objective_summary(trial,group):
    from analysis_tactic_fit import OBJECTIVES, rate
    spec=OBJECTIVES.get(trial["goal"])
    if spec is None or spec.metric.name!=trial["metric"]:return None
    return rate([{**g,"own":g.get("stats"),"other":g.get("against")} for g in group],spec.metric)

def new_trial(change,phase_goal,metric,date):
    return {"change":change,"goal":phase_goal,"metric":metric,"save_date":date,
            "created":datetime.now().isoformat(timespec="seconds"),"observed":{"A":[],"B":[]}}

def window(d,u,context,changes,reports,goal,metric,stamp):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / A/B-Testplan");w.geometry("890x575");w.transient(d.r)
    w.bind("<Escape>",lambda _:w.destroy())
    origin=d.src
    key="tactic-trial:"+context
    found=d.db.execute("select value from settings where key=?",(key,)).fetchone()
    trials=json.loads(found[0]) if found else []
    h=u.frm(w,u.DEEP);h.pack(fill="x",padx=12,pady=9)
    u.lbl(h,"A/B-Testplan",19,u.FACE,bold=True,padx=10,pady=6).pack(fill="x")
    u.lbl(h,"A = Ausgangsstand    ·    B = eine Änderung    ·    Ergebnisse nur aus echten zugeordneten Spielen",
          9,"#cae0c3",padx=11,pady=6).pack(fill="x")
    top=u.frm(w,u.PANEL);top.pack(fill="x",padx=12)
    var=tk.StringVar()
    case=ttk.Combobox(top,textvariable=var,state="readonly");case.pack(fill="x",padx=8,pady=6)
    choice=ttk.Combobox(top,values=changes,state="readonly" if changes else "disabled")
    choice.pack(side="left",fill="x",expand=True,padx=8,pady=(0,5))
    if changes:choice.current(0)
    note=tk.StringVar(value="Keine automatische Match-Simulation. Partien werden von dir der gespielten Variante zugewiesen.")
    u.lbl(w,textvariable=note,size=9,color=u.TEAL,padx=12,pady=6,wraplength=865).pack(fill="x")
    controls=u.frm(w);controls.pack(fill="x",padx=12,pady=(0,5))
    games=[m for m in reports if m.get("date") and m.get("opponent")]
    opts=[f'{m["date"]} · {m["opponent"]} · {m["gf"]}:{m["ga"]}' for m in games]
    live=ttk.Combobox(controls,values=opts,state="readonly" if games else "disabled")
    live.pack(side="left",fill="x",expand=True,padx=(0,5))
    if games:live.current(0)
    for arm in ("A","B"):
        u.btn(controls,"Spiel zu "+arm,lambda a=arm:label(a),state="normal" if games else "disabled").pack(side="right",padx=(4,0))
    content=tk.Text(w,wrap="word",bg=u.PANEL,fg=u.INK,borderwidth=0,font=(u.FONT,11),padx=9,pady=8,state="disabled")
    content.pack(fill="both",expand=True,padx=12,pady=(0,10))
    content.tag_configure("title",foreground=u.TEAL,font=(u.FONT,11,"bold"))
    def persist():
        with d.db:
            d.db.execute("insert or replace into settings values (?,?)",(key,json.dumps(trials,ensure_ascii=False,allow_nan=False)))
    def list_cases(select=None):
        case.configure(values=[f'{i+1:02d} · {t["change"]}' for i,t in enumerate(trials)])
        if trials:case.current(len(trials)-1 if select is None else select)
        draw()
    def create():
        if d.src!=origin:note.set("Spielstand gewechselt. Testplan bitte neu öffnen.");return
        if not choice.get():return
        trials.append(new_trial(choice.get(),goal,metric,stamp));persist();list_cases()
        item=trials[-1]
        warning=bus.log(d,"Taktik","A/B-Plan",item["created"]+item["change"],"Lokaler Testplan",
                        item["change"],{"Ziel":goal,"Messpunkt":metric},expected_src=origin)
        note.set(warning or "Variante angelegt. Übernimm sie manuell in FM und markiere nur die Partien, die du mit ihr gespielt hast.")
    u.btn(top,"Einzelvariante anlegen",create,True,state="normal" if changes else "disabled").pack(side="right",padx=8,pady=(0,5))
    def label(arm):
        if d.src!=origin:note.set("Spielstand gewechselt. Testplan bitte neu öffnen.");return
        if case.current()<0 or live.current()<0:
            note.set("Wähle erst eine Testvariante und ein Spiel.")
            return
        try:record(trials[case.current()],arm,games[live.current()])
        except ValueError as exc:
            note.set(str(exc));return
        persist();draw()
        trial=trials[case.current()]
        game=games[live.current()]
        warning=bus.log(d,"Taktik","A/B-Zuordnung",trial["created"]+match_identity(game),
              "Von Trainer zugeordneter FM-Bericht",f'{arm} · {match_identity(game)} · {trial["change"]}',
              {"Variante":arm,"A":summarize(trial["observed"]["A"]),"B":summarize(trial["observed"]["B"]),
               "Messpunkt":trial["metric"],
               "Primärmetrik":{side:objective_summary(trial,trial["observed"][side]) for side in ("A","B")}},expected_src=origin)
        note.set(warning or "Zuordnung gespeichert. Gegnerstärke und Spielverlauf können die Zahlen beeinflussen.")
    def draw(_=None):
        content.configure(state="normal");content.delete("1.0","end")
        ix=case.current()
        if ix<0:
            content.insert("end","Noch keine Testvariante. Ändere einen Regler oder eine Rolle und friere sie hier als B ein.")
        else:
            t=trials[ix]
            content.insert("end",t["change"]+"\n","title")
            content.insert("end",f'Ziel: {t["goal"]}\nMesspunkt: {t["metric"]}\n')
            for arm in ("A","B"):
                group=t["observed"][arm];v=summarize(group)
                content.insert("end",f'\n{arm} · {v["matches"]} markierte Spiele\n',"title")
                if not group:
                    content.insert("end","Keine zugeordneten Partien.\n");continue
                suffix=(f' · Ø xG-Differenz {v["xgd"]:+.2f} ({v["coverage"]} Berichte)' if v["xgd"] is not None else " · xG nicht lesbar")
                if v["xgps"] is not None:suffix+=f' · xG/Schuss {v["xgps"]:.3f}'
                content.insert("end",f'{v["goals"]}:{v["against"]} Tore · {v["ppm"]:.2f} Punkte/Spiel{suffix}\n')
                exact=objective_summary(t,group)
                if exact:
                    value=exact["Wert"]
                    line=f'{value:.3f}'.replace(".",",") if value is not None else "nicht lesbar"
                    content.insert("end",f'{t["metric"]}: {line} · {exact["Belegt"]}/{exact["Partien"]} belegt\n')
                content.insert("end",", ".join(g["key"] for g in group)+"\n")
            content.insert("end","\nDeskriptiver Vergleich, keine Kausalitätsaussage und kein Test unter identischen Gegnerbedingungen.")
        content.configure(state="disabled")
    case.bind("<<ComboboxSelected>>",draw);list_cases()

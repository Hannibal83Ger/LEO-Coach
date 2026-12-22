"""Classical recruitment research context: source effects and actual player attributes never mixed."""
from functools import lru_cache
import role_panel as roles
from gem_play42 import P
from research_classic_bridge46 import recruitment_context
from gem_intelligence import adjusted_attributes

ATTR={
 "pace":("Pace","Schnelligkeit"),"acceleration":("Acceleration","Antritt"),
 "stamina":("Stamina","Ausdauer"),"jumpingreach":("JumpingReach","Sprunghöhe"),
 "anticipation":("Anticipation","Antizipation"),"finishing":("Finishing","Abschluss"),
 "passing":("Passing","Passen")
}

def relevance(position,pick,chosen):
    positions={pick[0]} if pick[0] else roles.natural(position)
    if positions=={"gk"}:return []
    keys=["pace","acceleration","stamina"]
    for phase,key in zip(("ip","oop"),pick[1:]):
        if key and (phase,key) in roles.catalog():
            keys.extend(roles.key(x) for x in roles.catalog()[(phase,key)]["key_attributes"] if roles.key(x) in ATTR)
    if positions&{"dc","sw","stc"}:keys.append("jumpingreach")
    if positions&{"dc","sw","dm","dl","dr","wbl","wbr"}:keys.append("anticipation")
    if positions&{"dm","mc","amc"}:keys.append("passing")
    if positions&{"stc","amc","aml","amr"}:keys.append("finishing")
    for key,_ in chosen:
        p=P.get(key)
        if not p:continue
        if "luft" in p.metrics or "luftquote" in p.metrics:keys.append("jumpingreach")
        if set(p.metrics)&{"pass","sicher","progress","schluessel","xa"}:keys.append("passing")
        if set(p.metrics)&{"tore","sturm"}:keys.append("finishing")
        if set(p.metrics)&{"inter","tackle","gewinne","blocks"}:keys.append("anticipation")
    return list(dict.fromkeys(keys))

@lru_cache(maxsize=7)
def study(key):
    source,caption=ATTR[key]
    records=recruitment_context([source])[0]["same_source_separate_tests"]
    # Compare fixed level 12 with level 20 *within each* experiment. Never pool.
    values=[(r["tab"],round(100*(r["L20"]-r["L12"]),2)) for r in records
            if type(r.get("L20")) in (float,int) and type(r.get("L12")) in (float,int)]
    return dict(caption=caption,source="HG-20261205",conditions=values,
                low=min((v for _,v in values),default=None),high=max((v for _,v in values),default=None))

def context(raw,position,pick,chosen):
    attrs=adjusted_attributes(raw)
    return [{"attribute":ATTR[k][1],"observed":attrs.get(k),**study(k)} for k in relevance(position,pick,chosen)]

def show(app,row):
    from desk import BG,PANEL,INK,MUTED,ACC,EDGE,frm,lbl
    import tkinter as tk
    from tkinter import ttk
    w=tk.Toplevel(app.r,bg=BG);w.title("LEO · Forschung / "+row["name"]);w.geometry("890x570");w.transient(app.r)
    lbl(w,"FORSCHUNG  /  TEST · COMMUNITY",10,ACC,padx=16,pady=6,bold=True).pack(fill="x")
    lbl(w,row["name"],22,INK,bold=True,padx=16,pady=4).pack(fill="x")
    lbl(w,"Aktuelle Save-Attribute und getrennte Team-Experimente (Stufe 12 → 20). Keine Spielerprognose oder neue Gewichtung.",10,MUTED,padx=16,pady=8,wraplength=830).pack(fill="x")
    try:
        facts=context(row["raw"],row["position"],app.role_filter,getattr(app,"gem_play_filter",((),"Egal","Egal"))[0])
    except (OSError,ValueError,RuntimeError,ImportError):
        facts=[]
        lbl(w,"Forschungsquelle derzeit nicht verfügbar.",10,MUTED,padx=16).pack(fill="x")
    if not facts:lbl(w,"Keine passende Feldspieler-Attributstudie für diesen Fall.",10,MUTED,padx=16,pady=10).pack(fill="x")
    else:
        body=frm(w,PANEL);body.pack(fill="both",expand=True,padx=14,pady=6)
        cols=("attr","current","n","range","tests")
        t=ttk.Treeview(body,columns=cols,show="headings",height=9)
        for k,title,width in zip(cols,("Attribut","Spieler /20","Tests","Team Δ Siegquote (pp)","Einzeltests (pp)"),(145,95,60,155,360)):
            t.heading(k,text=title);t.column(k,width=width)
        t.pack(fill="both",expand=True)
        for f in facts:
            delta=" / ".join(f"{tab}: {v:+.1f}" for tab,v in f["conditions"])
            span=f"{f['low']:+.1f} bis {f['high']:+.1f}" if f["low"] is not None else "Nicht belegt"
            t.insert("","end",values=(f["attribute"],f["observed"] if f["observed"] is not None else "Nicht belegt",len(f["conditions"]),span,delta))
    lbl(w,"Anwendung: Rollenfit und belegte Saisonleistung bleiben führend. Physis/Antizipation als zusätzliche Prüfhinweise, nicht als universelle Kaufgrenze. Quelle: harvestgreen22, HG-20261205, unterscheidbare Versuchsblätter S01–S05.",9,MUTED,padx=16,pady=9,wraplength=830).pack(fill="x")
    return w

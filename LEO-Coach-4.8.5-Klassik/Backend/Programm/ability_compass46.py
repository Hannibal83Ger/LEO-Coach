"""LEO attribute compass V1. Transparent heuristic, not engine outcomes or CA/PA."""
import json
from gem_profiles import GROUPS,model
from gem_intelligence import adjusted_attributes
from role_panel import natural
from profil_de import GROUPS as LABELS
from role_panel import key as attrkey

LABEL={attrkey(k):v for rows in LABELS.values() for k,v in rows}
# Existing LEO role dimensions are reused where their definitions already fit.
D={
 "air":("Lufthoheit",GROUPS["Lufthoheit"]),
 "dm_direct":("Ballgewinn & kreativer Direktpass",model("jumpingreach:4 heading:4 tackling:4 passing:4 vision:4 concentration:2 strength:2 anticipation:3")),
 "ground":("Bodenhoheit",model("tackling:4 marking:3 positioning:2 strength:2 balance:2 anticipation:2")),
 "offense":("Offensive",model("finishing:3 offtheball:3 anticipation:2 composure:2 dribbling:2 firsttouch:2 decisions:2 technique:1")),
 "defense":("Defensive",model("marking:4 tackling:4 positioning:4 anticipation:3 concentration:2 decisions:2 teamwork:1")),
 "creativity":("Kreativität",GROUPS["Kreative Lösungen"]),
 "build":("Spielaufbau",GROUPS["Aufbau"]),
 "control":("Ballkontrolle",model("firsttouch:4 technique:3 dribbling:3 composure:2 balance:2 decisions:2")),
 "finish":("Abschlussqualität",GROUPS["Verwertung"]),
 "progress":("Raumgewinn",GROUPS["Progression"]),
 "press":("Pressing",GROUPS["Pressing"]),
 "tempo":("Tempo & Antritt",model("acceleration:5 pace:5 agility:2")),
 "athletic":("Athletik",GROUPS["Physis"]),
 "endurance":("Ausdauer & Belastbarkeit",model("stamina:5 naturalfitness:3 workrate:3")),
 "intelligence":("Spielintelligenz",model("vision:3 decisions:4 anticipation:3 teamwork:2 concentration:2")),
 "cross":("Flankenqualität",GROUPS["Flanken"]),
 "setpiece":("Standards",GROUPS["Standards"]),
 "keeper":("Torwart · Schussabwehr",model("reflexes:5 handling:4 oneonones:4 agility:2 positioning:2 concentration:1")),
 "keeper_box":("Torwart · Strafraum",model("aerialreach:4 commandofarea:4 communication:3 handling:2 anticipation:2")),
 "keeper_build":("Torwart · Spieleröffnung",model("kicking:3 throwing:3 passing:4 firsttouch:2 decisions:3 vision:2")),
}
FIELD=("offense","defense","creativity","control","intelligence","athletic")
KEEPER=("keeper","keeper_box","keeper_build")
INDEX_LABELS={"index":"LEO-Feldspielerindex","gkindex":"LEO-Torwartindex"}
NAMES={k:n for k,(n,_) in D.items()}|INDEX_LABELS
ORDER=("index","air","ground","dm_direct","offense","defense","creativity","build","control","finish","progress","press","tempo","athletic","endurance","intelligence","cross","setpiece","gkindex",*KEEPER)

def applicable(position,k):
    pos=natural(position)
    if k=="dm_direct":return "dm" in pos
    if k in KEEPER or k=="gkindex":return "gk" in pos
    if k=="index":return pos!={"gk"}
    return True

def evaluate(attrs,position,k,detail=False):
    if k not in NAMES:raise ValueError("Unbekannter Kompasswert")
    if not applicable(position,k):return dict(key=k,label=NAMES[k],value=None,coverage=0,complete=False,applicable=False)
    if k in INDEX_LABELS:
        components=[evaluate(attrs,position,x,False) for x in (FIELD if k=="index" else KEEPER)]
        complete=all(c["complete"] for c in components)
        coverage=round(sum(c["coverage"] for c in components)/len(components))
        value=round(sum(c["value"] for c in components)/len(components),1) if complete else None
        r=dict(key=k,label=NAMES[k],value=value,coverage=coverage,complete=complete,applicable=True)
        if detail:r["formula"]="Gleichgewichteter Mittelwert: "+", ".join(c["label"] for c in components)
        return r
    label,weights=D[k]
    valid={a:attrs[a] for a in weights if type(attrs.get(a)) is int and 1<=attrs[a]<=20}
    total=sum(weights.values());used=sum(weights[a] for a in valid)
    complete=used==total
    coverage=round(100*used/total)
    value=round(5*sum(valid[a]*weights[a] for a in valid)/used,1) if used and used/total>=.8 else None
    r=dict(key=k,label=label,value=value,coverage=coverage,complete=complete,applicable=True)
    if detail:r["formula"]=" · ".join(f"{LABEL.get(a,a)} ×{w} ({valid.get(a,'–')})" for a,w in weights.items())
    return r

def from_raw(raw,position,keys=None,detail=False):
    attrs=adjusted_attributes(raw)
    return {k:evaluate(attrs,position,k,detail) for k in (ORDER if keys is None else keys)}

def from_attrs(attrs,position,detail=False):
    return from_raw(json.dumps(list(attrs.items()),ensure_ascii=False),position,detail=detail)

# Non-compensable core skills for explicit specialist searches.
# These are LEO search rules, not a native match-engine formula.
CORE={
 "air":{"jumpingreach":12,"heading":11},
 "dm_direct":{"jumpingreach":12,"heading":12,"tackling":12,"passing":12,"vision":12,"concentration":12,"strength":12,"anticipation":12},
 "ground":{"tackling":11,"marking":10,"positioning":10},
 "offense":{"finishing":11,"offtheball":11},
 "defense":{"marking":11,"tackling":11,"positioning":11},
 "creativity":{"flair":11,"vision":12},
 "build":{"passing":12,"firsttouch":11,"decisions":11},
 "control":{"firsttouch":12,"technique":11,"dribbling":11},
 "finish":{"finishing":12,"composure":11},
 "progress":{"passing":11,"firsttouch":11,"decisions":11},
 "press":{"workrate":12,"stamina":12},
 "tempo":{"acceleration":12,"pace":12},
 "athletic":{"acceleration":11,"pace":11,"stamina":11},
 "endurance":{"stamina":12,"naturalfitness":11,"workrate":11},
 "intelligence":{"decisions":12,"anticipation":11,"vision":11},
 "cross":{"crossing":12,"technique":11},
 "setpiece":{"corners":10,"freekicktaking":10,"penaltytaking":10},
 "keeper":{"reflexes":12,"handling":11,"oneonones":11},
 "keeper_box":{"aerialreach":12,"commandofarea":12,"handling":11},
 "keeper_build":{"kicking":11,"passing":11,"decisions":11},
}
assert set(CORE)==set(D)

def minimums(k,target,level=None):
    if k not in CORE or target<=0:return {}
    import math
    rules=CORE[k]
    if level is not None:
        from scout_critical471 import scaled
        rules=scaled(rules,level)
    # A requested high aggregate cannot conceal abnormally weak core skills.
    limit=max(1,math.ceil(target/5)-2)
    return {attr:max(limit,floor) for attr,floor in rules.items()}

def match(raw,position,filters,level=None):
    if not filters:return {}
    if len(filters)>len(ORDER) or any(k not in NAMES or type(v) not in (int,float) or not 0<=v<=100 for k,v in filters):raise ValueError("Ungültiger Kompassfilter")
    attrs=adjusted_attributes(raw)
    rows={}
    for k,target in filters:
        row=evaluate(attrs,position,k)
        if not row["complete"] or row["value"] is None or row["value"]<target:return None
        floors=minimums(k,target,level)
        if any(type(attrs.get(a)) is not int or attrs[a]<v for a,v in floors.items()):return None
        # Put mixed compass definitions (some 1-5, some 1-30) on the same
        # 1-5 priority scale as role and Eigenprofil cores before deduplication.
        maximum=max((D[k][1].get(a,1) for a in floors),default=1)
        row["critical"]=[{"key":a,"label":LABEL.get(a,a),"value":attrs[a],"min":v,"weight":round(5*D[k][1].get(a,1)/maximum,2)} for a,v in floors.items()]
        rows[k]=row
    return rows

def summary(raw,position):
    keys=("gkindex","keeper","keeper_box","keeper_build") if natural(position)=={"gk"} else ("index","air","ground","offense","defense")
    return from_raw(raw,position,keys)

def format_value(r):
    if not r or r["value"] is None:return "–"
    return f"{r['value']:.0f}"+("?" if not r["complete"] else "")

def card(parent,row,compact=False):
    from desk import BG,PANEL,INK,MUTED,ACC,EDGE,frm,lbl
    import tkinter as tk
    from tkinter import ttk
    vals=from_raw(row["raw"],row["position"],detail=True)
    pane=frm(parent,PANEL)
    lbl(pane,"LEO-ATTRIBUTKOMPASS   /   0–100",10,ACC,bold=True,padx=10,pady=5).pack(fill="x")
    lbl(pane,"Attributscore, keine tatsächliche Spielleistung oder CA.",9,MUTED,padx=10).pack(fill="x")
    showkeys=("gkindex","keeper","keeper_box","keeper_build") if natural(row["position"])=={"gk"} else ("index","air","ground","offense","defense")
    cards=frm(pane,PANEL);cards.pack(fill="x",padx=8,pady=6)
    for i,k in enumerate(showkeys):
        v=vals[k]
        cell=frm(cards,EDGE);cell.grid(row=i//(2 if compact else 5),column=i%(2 if compact else 5),sticky="nsew",padx=2,pady=2)
        cards.grid_columnconfigure(i%(2 if compact else 5),weight=1)
        lbl(cell,v["label"],8,MUTED,padx=6,pady=4).pack(fill="x")
        c=tk.Canvas(cell,height=42,width=70,bg=EDGE,highlightthickness=0);c.pack(fill="x")
        def draw(event,c=c,v=v):
            c.delete("all");x=event.width/2;col=ACC if v.get("complete") else MUTED
            c.create_arc(x-17,3,x+17,37,start=90,extent=-359,style="arc",outline=BG,width=4)
            if v["value"] is not None and v["value"]>0:c.create_arc(x-17,3,x+17,37,start=90,extent=-min(359,3.6*v["value"]),style="arc",outline=col,width=4)
            c.create_text(x,20,text=format_value(v),fill=INK,font=("Segoe UI",10,"bold"))
        c.bind("<Configure>",draw)
    if not compact:
        tree=ttk.Treeview(pane,columns=("name","value","coverage","formula"),show="headings",height=11)
        for k,title,width in (("name","Kategorie",170),("value","/100",65),("coverage","Daten %",85),("formula","Attribute × Gewicht (Spielerwert)",600)):
            tree.heading(k,text=title);tree.column(k,width=width)
        sy=ttk.Scrollbar(pane,orient="vertical",command=tree.yview);sx=ttk.Scrollbar(pane,orient="horizontal",command=tree.xview);tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);sy.pack(side="right",fill="y");sx.pack(side="bottom",fill="x");tree.pack(fill="both",expand=True,padx=8,pady=5)
        for k,v in vals.items():
            if v["applicable"]:tree.insert("","end",values=(v["label"],format_value(v),v["coverage"],v.get("formula","")))
        lbl(pane,"? = teilbelegt; fehlende Werte werden nicht geschätzt. Mindestfilter verlangen vollständige Attribute. LEO-Index: gleichgewichtete Kategorien, keine Engine-Formel.",9,MUTED,padx=10,pady=6,wraplength=950).pack(fill="x")
    return pane

def show(parent,row):
    from desk import BG
    import tkinter as tk
    w=tk.Toplevel(parent,bg=BG);w.title("LEO-Attributkompass / "+row["name"]);w.geometry("1140x660");w.transient(parent)
    card(w,row).pack(fill="both",expand=True,padx=12,pady=12);return w

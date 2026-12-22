"""Separate local FM27 penalty taker draft. No FM writes."""
import sqlite3
import tkinter as tk
from tkinter import ttk
from datetime import datetime, timezone
import standard_lab as model
import standards_fm27 as fm
import zipper_theme as z

SCHEMA="leo.fm27.penalty-draft.v1"
KIND="Elfmeter-Schützenliste"
TOGGLES=("pen_two","pen_taken","pen_missed")

def archived_profiles(root):
    """Reuse the already verified historical career catalogue if today's index is absent."""
    import importlib.util
    from pathlib import Path
    from source_plan341 import accepted
    try:
        root=Path(root)
        doc=accepted(root);team=doc["team"]; picks=doc["stored_selection"]
        adapter=root.parent.parent/"player_dossier42.py"
        if not adapter.is_file():adapter=Path(__file__).resolve().parents[2]/"player_dossier42.py"
        spec=importlib.util.spec_from_file_location("penalty_dossier_adapter",adapter)
        if spec is None or spec.loader is None:return [],None
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        out=[];dates=set()
        for row in picks["starters"]+picks.get("substitutes",[]):
            uid=row.get("player_uid")
            if type(uid) is not int or uid<1 or row.get("team_id")!=team["team_id"] or row.get("club_uid")!=team["club_uid"]:continue
            rec=mod.read_player(root,uid)
            if rec.get("day") and row.get("player_name") and rec.get("attrs"):
                attrs={k.lower().replace("_",""):v for k,v in rec["attrs"].items()}
                dates.add(rec["day"]);out.append(dict(uid=uid,name=row["player_name"],attributes=attrs))
        return (out,next(iter(dates))) if len(dates)==1 else ([],None)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):return [],None

def ranked(profiles):
    def attr(p,key):
        x=p.get("attributes",{}).get(key)
        return x if type(x) in (int,float) and 1<=x<=20 else None
    ids=set()
    out=[]
    for p in profiles:
        uid=p.get("uid")
        if type(uid) is not int or uid<1 or uid in ids or not p.get("name"):continue
        ids.add(uid)
        out.append(dict(uid=uid,name=p["name"],pen=attr(p,"penaltytaking"),nerve=attr(p,"composure")))
    return sorted(out,key=lambda p:(-(p["pen"] or 0),-(p["nerve"] or 0),p["name"].casefold(),p["uid"]))

def load(db, scope):
    settings={k:False for k in TOGGLES}
    rows=model.load(db,scope,KIND,"Angriff","Neutral")
    if rows and rows[0].get("schema")==SCHEMA:
        p=rows[0]
        ids=[]
        for row in p.get("takers",[]):
            if isinstance(row,dict) and type(row.get("uid")) is int and row["uid"]>0 and isinstance(row.get("name"),str) and row["uid"] not in ids:
                ids.append(row["uid"])
        by_uid={row["uid"]:row["name"] for row in p.get("takers",[]) if isinstance(row,dict) and type(row.get("uid")) is int and row.get("uid") in ids and isinstance(row.get("name"),str)}
        return [dict(uid=uid,name=by_uid[uid]) for uid in ids],{k:p.get("settings",{}).get(k) is True for k in TOGGLES}
    # One-time read-only migration preview. Old plans are intact and never overwritten.
    import json
    legacy=db.execute("select payload from leo_set_piece_v1 where scope=? and kind=? and mode=? order by saved desc limit 1",
                      (scope,"Elfmeter","Angriff")).fetchone()
    if not legacy:return [],settings
    p=json.loads(legacy[0]); takers=[]; ids=set()
    for r in p.get("positions",[]):
        uid=r.get("player_uid")
        if type(uid) is int and uid>0 and uid not in ids and r.get("player"):
            takers.append(dict(uid=uid,name=r["player"]));ids.add(uid)
    return takers,{k:p.get("settings",{}).get(k)=="Ja" for k in TOGGLES}

def save(db,scope,takers,settings):
    payload=dict(schema=SCHEMA,type=KIND,mode="Angriff",side="Neutral",name="Schützenliste",
                 takers=[dict(uid=p["uid"],name=p["name"]) for p in takers],
                 settings={k:bool(settings[k]) for k in TOGGLES},
                 revision=datetime.now(timezone.utc).isoformat())
    return model.save(db,scope,payload)

class Tab:
    def __init__(self,host,d,u,scope,profiles,date=None):
        self.d,self.u,self.scope=d,u,scope
        self.candidates=ranked(profiles);self.by_id={p["uid"]:p for p in self.candidates}
        self.takers,settings=load(d.db,scope) if scope else ([],{k:False for k in TOGGLES})
        self.vars={k:tk.BooleanVar(master=host,value=v) for k,v in settings.items()}
        u.lbl(host,"ELFMETER   /   SCHÜTZENLISTE",size=10,color=z.ACC,bold=True,padx=10,pady=4).pack(fill="x")
        u.lbl(host,"Elfmeter",size=23,bold=True,padx=10,pady=2).pack(fill="x")
        u.lbl(host,("Spielerattribute: geprüfter Katalog vom "+date+" · " if date else "")+"Lokaler Entwurf · keine Übernahme nach FM",size=10,color=z.MUTED,padx=10,pady=4).pack(fill="x")
        grid=u.frm(host,z.PANEL);grid.pack(fill="both",expand=True,padx=10,pady=4)
        grid.columnconfigure(0,weight=1);grid.columnconfigure(1,weight=1);grid.rowconfigure(0,weight=1)
        def pane(col,caption,columns):
            frame=u.frm(grid,z.DEEP);frame.grid(row=0,column=col,sticky="nsew",padx=(0,8) if col==0 else (8,0))
            u.lbl(frame,caption,size=10,bold=True,padx=6,pady=4).pack(fill="x")
            holder=u.frm(frame,z.DEEP);holder.pack(fill="both",expand=True,padx=3)
            tree=ttk.Treeview(holder,columns=[str(i) for i in range(len(columns))],show="headings",selectmode="browse",height=7)
            for i,(label,width) in enumerate(columns):tree.heading(str(i),text=label);tree.column(str(i),width=width,minwidth=30,stretch=label=="Spieler")
            scroll=ttk.Scrollbar(holder,command=tree.yview);tree.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right",fill="y");tree.pack(side="left",fill="both",expand=True)
            controls=u.frm(frame,z.DEEP);controls.pack(fill="x",pady=4)
            return controls,tree
        left,self.players=pane(0,"Gespeicherte Spieltagsauswahl",(("Spieler",145),("Elfm.",52),("Nerven",58)))
        right,self.order=pane(1,"Priorität im Entwurf",(("Nr.",38),("Spieler",158),("Elfm.",52),("Nerven",58)))
        for p in self.candidates:self.players.insert("","end",iid=str(p["uid"]),values=(p["name"],self.val(p,"pen"),self.val(p,"nerve")))
        u.btn(left,"Hinzufügen",self.add,True).pack(side="left",padx=3)
        u.btn(left,"Vorschlag",self.quick).pack(side="left",padx=3)
        u.btn(right,"Hoch",lambda:self.move(-1)).pack(side="left",padx=3)
        u.btn(right,"Runter",lambda:self.move(1)).pack(side="left",padx=3)
        u.btn(right,"Entfernen",self.remove).pack(side="left",padx=3)
        self.players.bind("<Double-1>",lambda _:self.add());self.order.bind("<Alt-Up>",lambda _:self.move(-1));self.order.bind("<Alt-Down>",lambda _:self.move(1))
        footer=u.frm(host,z.DEEP);footer.pack(fill="x",padx=10,pady=4)
        for k in TOGGLES:ttk.Checkbutton(footer,text=fm.OPTIONS[k][0],variable=self.vars[k]).pack(anchor="w",padx=6,pady=1)
        self.message=tk.StringVar(master=host,value="Vorschlag: Elfmeter, dann Nervenstärke; nur Kandidaten mit beiden Attributen." if self.candidates else "Keine eindeutig zugeordneten Attribute für die gespeicherte Spieltagsauswahl.")
        commit=u.btn(footer,"Elfmeter-Entwurf speichern",self.commit,True);commit.pack(side="left",padx=5,pady=4)
        if not scope:
            commit.configure(state="disabled");self.message.set("Kein eindeutig zugeordneter Spielstand; Speichern ist deaktiviert.")
        u.lbl(footer,textvariable=self.message,size=9,color=z.MUTED,padx=6,wraplength=415).pack(side="left")
        self.render()
    @staticmethod
    def val(p,k):return p[k] if p and p.get(k) is not None else "–"
    def render(self,selected=None):
        self.order.delete(*self.order.get_children())
        for i,p in enumerate(self.takers,1):
            q=self.by_id.get(p["uid"])
            self.order.insert("","end",iid=str(p["uid"]),values=(i,p["name"],self.val(q,"pen"),self.val(q,"nerve")))
        if selected is not None and self.order.exists(str(selected)):
            self.order.selection_set(str(selected));self.order.see(str(selected))
    def add(self):
        sel=self.players.selection()
        if not sel:return
        p=self.by_id[int(sel[0])]
        if all(r["uid"]!=p["uid"] for r in self.takers):self.takers.append(dict(uid=p["uid"],name=p["name"]))
        self.render(p["uid"])
    def quick(self):
        ids={p["uid"] for p in self.takers}
        additions=[dict(uid=p["uid"],name=p["name"]) for p in self.candidates if p["uid"] not in ids and p["pen"] is not None and p["nerve"] is not None]
        if not additions:self.message.set("Keine weiteren Kandidaten mit beiden bestätigten Attributen.");return
        n=max(0,5-len(self.takers))
        if not n:self.message.set("Mindestens fünf Schützen gesetzt. Weitere kannst du manuell ergänzen.");return
        self.takers+=additions[:n];self.render()
        self.message.set("Vorschlag ergänzt. Deine vorhandene Reihenfolge bleibt.")
    def move(self,delta):
        sel=self.order.selection()
        if not sel:return
        uid=int(sel[0]);i=next(i for i,p in enumerate(self.takers) if p["uid"]==uid);j=i+delta
        if 0<=j<len(self.takers):self.takers[i],self.takers[j]=self.takers[j],self.takers[i];self.render(uid)
    def remove(self):
        sel=self.order.selection()
        if sel:self.takers=[p for p in self.takers if p["uid"]!=int(sel[0])];self.render()
    def commit(self):
        if not self.scope:return
        try:save(self.d.db,self.scope,self.takers,{k:v.get() for k,v in self.vars.items()})
        except (sqlite3.Error,OSError,ValueError):
            self.message.set("Lokales Speichern fehlgeschlagen.");return
        self.message.set("Lokal gespeichert. Nichts in FM geändert.")

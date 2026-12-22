"""Mystic Stats: summaries from exact saved reports, never event payloads."""
from contextlib import closing
from collections import Counter
import math
from pathlib import Path
import sqlite3
import time
import tkinter as tk
from tkinter import ttk
import post_match_archive as archive

METRICS=(
 ("expected_goals","xG","Abschluss"),("non_penalty_expected_goals","xG ohne Elfmeter","Abschluss"),
 ("shots","Schüsse","Abschluss"),("shots_on_target","Schüsse aufs Tor","Abschluss"),
 ("clear_cut_chances","Großchancen","Abschluss"),("possession_percent","Ballbesitz %","Ball"),
 ("passes_attempted","Pässe versucht","Ball"),("progressive_passes","Progressive Pässe","Ball"),
 ("final_third_passes","Pässe im letzten Drittel","Ball"),("crosses_attempted","Flanken","Ball"),
 ("crosses_completed","Angekommene Flanken","Ball"),("corners","Ecken","Standards"),
 ("tackles_won","Gewonnene Tacklings","Defensive"),("headers_won","Gewonnene Kopfbälle","Defensive"),
 ("aerial_challenges_attempted","Luftduelle","Defensive"),("fouls_made","Fouls","Defensive"),
 ("distance_km","Laufdistanz (km)","Physis"))
def number(o):
    return type(o) in (int,float) and math.isfinite(o)
def reports(db,branch):
    # Revisions are selected together per fixture. No parsing of event data, player paths or saves.
    q="""WITH ranked AS (
      SELECT e.match_id,e.snapshot,row_number() OVER (PARTITION BY e.match_id
        ORDER BY s.day DESC,s.captured DESC,e.snapshot DESC) AS priority
      FROM seen e JOIN match m ON e.match_id=m.id
      JOIN snapshot s ON m.branch=s.branch AND s.digest=e.snapshot
      WHERE m.branch=? AND e.kind='partie'
    )
    SELECT r.match_id,r.snapshot,e.kind,e.blob_id,s.day,s.build
    FROM ranked r JOIN seen e ON e.match_id=r.match_id AND e.snapshot=r.snapshot
    JOIN match m ON r.match_id=m.id JOIN snapshot s ON m.branch=s.branch AND r.snapshot=s.digest
    WHERE r.priority=1 AND e.kind IN ('partie','teamberichte') ORDER BY r.match_id"""
    rows={}
    for mid,source,kind,blob,saved,build in db.execute(q,(branch,)):
        r=rows.setdefault(mid,{"id":mid,"save_day":saved,"build":build,"revision":source[:8]})
        item=archive.get(db,blob)
        if kind=="partie":r.update(item)
        else:r.update(own=item.get("own") or {},other=item.get("other") or {})
    return sorted((r for r in rows.values() if number(r.get("gf")) and number(r.get("ga"))),key=lambda r:(r["date"],r["id"]))
def label_comp(r):
    return r.get("competition") or f"Wettbewerbs-ID {r['key'][0]}"
def pick(rows,comp="Alle Wettbewerbe",venue="Heim und Auswärts",limit=None):
    a=[r for r in rows if (comp=="Alle Wettbewerbe" or label_comp(r)==comp) and
       (venue=="Heim und Auswärts" or r.get("own_side")==("home" if venue=="Heim" else "away"))]
    return a[-limit:] if limit else a
def rates(rows,key,side="own"):
    v=[r.get(side,{}).get(key) for r in rows];v=[x for x in v if number(x)]
    return (sum(v)/len(v),len(v)) if v else (None,0)
def ratio(rows,above,below,side="own"):
    pairs=[((r.get(side) or {}).get(above),(r.get(side) or {}).get(below)) for r in rows]
    valid=[(a,b) for a,b in pairs if number(a) and number(b) and 0<=a<=b and b>0]
    return (100*sum(a for a,b in valid)/sum(b for a,b in valid),len(valid)) if valid else (None,0)
def paired_xg(rows):
    v=[(r.get("own",{}).get("expected_goals"),r.get("other",{}).get("expected_goals")) for r in rows]
    v=[(a,b) for a,b in v if number(a) and number(b)]
    return (sum(a-b for a,b in v)/len(v),len(v)) if v else (None,0)
def result(rows):
    return [3 if x["gf"]>x["ga"] else 1 if x["gf"]==x["ga"] else 0 for x in rows]
def insights(rows):
    last=rows[-5:];prior=rows[-10:-5];out=[]
    if len(last)==len(prior)==5:
        now,nn=paired_xg(last);before,pn=paired_xg(prior)
        if nn==pn==5:
            out.append(f"xG-Differenz: {now:+.2f} pro Partie (letzte 5), vorher {before:+.2f}. Das zeigt die Chancenbilanz, nicht ihre Ursache.")
        out.append(f"Ergebnisform: {sum(result(last))}/15 Punkte zuletzt, davor {sum(result(prior))}/15.")
    n=len(rows)
    if n:
        p,count=ratio(rows,"passes_completed","passes_attempted")
        if count:out.append(f"Passquote {p:.1f} % aus Summen von {count}/{n} Berichten, nicht aus gemittelten Quoten.")
        keep=sum(r["ga"]==0 for r in rows);out.append(f"{keep}/{n} Partien ohne Gegentor, {sum(r['ga'] for r in rows)} Gegentore insgesamt.")
    return out
def fmt(x,p=2):
    if x is None:return "–"
    return f"{x:.{p}f}".replace(".",",")
def metrics_for_api(rows):
    return [dict(key=key,label=title,group=group,own=value,own_matches=n,other=opp,other_matches=nn)
            for key,title,group in METRICS for value,n in [rates(rows,key)]
            for opp,nn in [rates(rows,key,"other")]]

def branch_list(db,scope):
    return db.execute("""select b.id,b.scope,count(distinct m.id),max(m.day),min(m.own)
         from branch b join match m on b.id=m.branch where b.scope=? group by b.id order by max(m.day) desc,b.id desc""",(scope,)).fetchall()
def spark(host,u,rows):
    c=tk.Canvas(host,bg=u.DEEP,height=142,highlightthickness=0);c.pack(fill="x",padx=8,pady=(0,8))
    def draw(_=None):
        c.delete("all");w=max(1,c.winfo_width());h=max(1,c.winfo_height())
        if w<100 or h<80:return
        data=rows[-18:];pad=16;step=(w-2*pad)/max(1,len(data))
        Y=h-38;colors={3:"#2BC9A3",1:"#E3AD57",0:"#E37187"}
        c.create_line(pad,Y,w-pad,Y,fill=u.EDGE)
        for i,(r,pts) in enumerate(zip(data,result(data))):
            a=pad+step*i+4;b=pad+step*(i+1)-4
            if b<=a:continue
            ht=16 if not pts else 32 if pts==1 else 60
            c.create_rectangle(a,Y-ht,b,Y,fill=colors[pts],outline="")
            if step>=38:
                c.create_text((a+b)/2,Y+13,text=f"{r['gf']}:{r['ga']}",fill=u.FACE,font=("Segoe UI",8))
            if step>=55:
                c.create_text((a+b)/2,Y+28,text=r["date"][8:10]+"."+r["date"][5:7],fill=u.MUTED,font=("Segoe UI",8))
        if not data:c.create_text(w/2,h/2,text="Keine belegten Partien im Filter",fill=u.MUTED)
    c.bind("<Configure>",draw)
def mount(d,u):
    path=Path(d.root)/"LEO-Nachspiel.sqlite"
    body=u.frm(d.body,u.PANEL);body.pack(fill="both",expand=True)
    from classic_data41 import context
    from source_plan341 import team_archive_context
    try:
        accepted=context(d)
        if not accepted:raise ValueError("Keine bestätigte Karriere")
        _,archive_path,scope=team_archive_context(d.root)
        if archive_path.resolve()!=accepted[1]:raise ValueError("Abweichende Archivquelle")
        with closing(archive.open_readonly(path)) as db:
            branches=branch_list(db,scope)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):branches=[]
    if not branches:
        u.lbl(body,"Keine Vereinsberichte für diese bestätigte Karriere",16,u.MUTED,padx=12,pady=12).pack(fill="x")
        return body
    bar=u.frm(body,u.DEEP);bar.pack(fill="x",padx=8,pady=7)
    legend=tk.StringVar(master=body);state=tk.StringVar(master=body)
    opts={f"Zweig {bid} / Team {team} / {n} Spiele / {day}":bid for bid,scope,n,day,team in branches}
    current=ttk.Combobox(bar,state="readonly",values=tuple(opts),width=42);current.pack(side="left",padx=5)
    comp=ttk.Combobox(bar,state="readonly",width=27);comp.pack(side="left",padx=5)
    venue=ttk.Combobox(bar,state="readonly",values=("Heim und Auswärts","Heim","Auswärts"),width=19);venue.current(0);venue.pack(side="left",padx=5)
    period=ttk.Combobox(bar,state="readonly",values=("Archivzeitraum","Letzte 5","Letzte 10","Letzte 20"),width=18);period.current(0);period.pack(side="left",padx=5)
    from long_term_archive_view import open_archive
    u.btn(bar,"Quellen & Partien",lambda:open_archive(d,u)).pack(side="right",padx=5)
    u.lbl(body,textvariable=legend,color=u.MUTED,padx=12,pady=4).pack(fill="x")
    panel=u.frm(body,u.PANEL);panel.pack(fill="both",expand=True)
    rows=[]
    def render(*_):
        for x in panel.winfo_children():x.destroy()
        count=int(period.get().split()[-1]) if period.get().startswith("Letzte") else None
        a=pick(rows,comp.get(),venue.get(),count);n=len(a);pts=result(a)
        pp,nx=paired_xg(a);passes,np=ratio(a,"passes_completed","passes_attempted")
        cards=u.frm(panel,u.PANEL);cards.pack(fill="x",padx=8,pady=(3,8))
        for k,v,small in (
          ("PARTIEN",str(n),f"{pts.count(3)} S  ·  {pts.count(1)} U  ·  {pts.count(0)} N"),
          ("TORE",f'{sum(x["gf"] for x in a)}:{sum(x["ga"] for x in a)}',"Eigene Tore : Gegentore"),
          ("xG-DIFFERENZ",fmt(pp),f"je Partie · {nx}/{n} belegt"),
          ("PASSQUOTE",fmt(passes,1)+(" %" if passes is not None else ""),f"gewichtet · {np}/{n} belegt")):
            f=u.frm(cards,u.DEEP);f.pack(side="left",fill="both",expand=True,padx=3)
            u.lbl(f,k,9,u.TEAL,padx=9,pady=5,bold=True).pack(fill="x")
            u.lbl(f,v,24,u.FACE,padx=9,bold=True).pack(fill="x")
            u.lbl(f,small,9,u.MUTED,padx=9,pady=5).pack(fill="x")
        buk=ttk.Notebook(panel);buk.pack(fill="both",expand=True,padx=8,pady=5)
        overview=u.frm(buk,u.PANEL);buk.add(overview,text="Form & Auffälligkeiten")
        u.lbl(overview,"ERGEBNISFORM  /  letzte 18  ·  Sieg, Remis, Niederlage",10,u.TEAL,bold=True,padx=12,pady=7).pack(fill="x")
        spark(overview,u,a)
        for note in insights(a):
            u.lbl(overview,note,11,u.FACE,wraplength=900,padx=12,pady=6).pack(fill="x")
        for group in dict.fromkeys(k for _,_,k in METRICS):
            view=u.frm(buk,u.PANEL);buk.add(view,text=group)
            u.lbl(view,"Je Partie  |  eigene Mannschaft vs. Gegner  |  belegte Daten / Partien",11,u.MUTED,padx=10,pady=8).pack(fill="x")
            for key,lab,k in METRICS:
                if k!=group:continue
                own,n1=rates(a,key);other,n2=rates(a,key,"other")
                line=u.frm(view,u.DEEP);line.pack(fill="x",padx=8,pady=2)
                u.lbl(line,lab,11,u.FACE,padx=9,pady=6,width=30).pack(side="left")
                u.lbl(line,f"{fmt(own)} ({n1}/{n})   :   {fmt(other)} ({n2}/{n})",11,u.TEAL,padx=9,pady=6).pack(side="left")
        if a:state.set(f"{a[0]['date']} bis {a[-1]['date']} · historische Spielberichte, keine aktuelle Menübeobachtung.")
        else:state.set("Für diesen Filter sind keine belegten Spiele vorhanden.")
    def load(*_):
        with closing(archive.open_readonly(path)) as db:rows[:]=reports(db,opts[current.get()])
        comp.configure(values=("Alle Wettbewerbe",*sorted({label_comp(r) for r in rows})));comp.current(0)
        if rows:
            r=rows[-1];legend.set(f"Team-ID {r['team_id']}  ·  Archivstand {r['save_day']}  ·  FM {r['build']}  ·  Datenabdeckung je Kennzahl")
        render()
    current.bind("<<ComboboxSelected>>",load)
    for cb in (comp,venue,period):cb.bind("<<ComboboxSelected>>",render)
    u.lbl(body,textvariable=state,color=u.MUTED,padx=12,pady=5).pack(fill="x")
    current.current(0);load()
    return body

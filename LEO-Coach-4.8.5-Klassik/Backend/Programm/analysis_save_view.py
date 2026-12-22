"""Expandable save-only graphics; both tables and charts use the same calculations."""

import studio_edition as edition
import tkinter as tk
from tkinter import ttk
import analysis_save_stats as stats
import zipper_theme as z

COLORS = (z.TEAL, z.OPPONENT)


def plot(c, points, *, trend=False, unit="", choose=None):
    """Points carry a text label and two optional values. Missing points break lines."""
    from analysis_view import num
    c.delete("all")
    w,h=c.winfo_width(),c.winfo_height()
    if w<100 or h<90:
        return
    vals=[v for _,*pair in points for v in pair if v is not None]
    if not vals:
        c.create_text(w/2,h/2,text="Keine belegten Werte für diese Auswahl",fill=z.MUTED)
        return
    lo,hi=min(0,min(vals)),max(0,max(vals))
    if unit=="%":
        hi=max(100,hi)
    if lo==hi:
        hi=lo+1
    x0,x1,y0,y1=65,w-22,h-40,22
    def y(v):
        return y0-(y0-y1)*(v-lo)/(hi-lo)
    for pct in (0,.25,.5,.75,1):
        v=lo+(hi-lo)*pct
        yy=y(v)
        c.create_line(x0,yy,x1,yy,fill=z.LINE)
        c.create_text(x0-8,yy,text=num(v,3 if unit=="xG" and hi<=1 else 1),fill=z.MUTED,anchor="e",font=("Segoe UI",8))
    if lo<0<hi:
        c.create_line(x0,y(0),x1,y(0),fill=z.NEUTRAL,dash=(4,4))
    c.create_text(x0,9,text=unit,fill=z.MUTED,anchor="w")
    width=(x1-x0)/len(points)
    prior=[None,None]
    for i,(label,*vs) in enumerate(points):
        xx=x0+width*(i+.5)
        if not trend or i in (0,len(points)-1) or i%max(1,int(73/width)+1)==0:
            anchor=("w" if trend and i==0 else "e" if trend and i==len(points)-1 else "center")
            c.create_text(xx,y0+12,text=label[:19],fill=z.MUTED,anchor=anchor,font=("Segoe UI",8))
        for j,(v,color) in enumerate(zip(vs,COLORS)):
            if v is None:
                prior[j]=None
                continue
            yy=y(v)
            if trend:
                if prior[j] is not None:
                    c.create_line(*prior[j],xx,yy,fill=color,width=2)
                mark=c.create_oval(xx-4,yy-4,xx+4,yy+4,fill=color,outline=z.BG)
                prior[j]=(xx,yy)
            else:
                half=min(20,width*.20)
                px=xx+(-half if j==0 else half)
                mark=c.create_rectangle(px-half*.82,min(yy,y(0)),px+half*.82,
                                        max(yy,y(0))+int(v==0),fill=color,outline="")
                label_at=yy-10 if v>=0 else yy+9
                c.create_text(px,label_at,text=num(v,3 if unit=="xG" else 1),fill=color,font=("Segoe UI",10,"bold"))
            if trend:
                def tip(_,name=label,value=v,col=color):
                    c.delete("point_readout")
                    c.create_text(x1,10,text=f"{name} · {num(value,3)} {unit}",anchor="e",fill=col,tags="point_readout")
                c.tag_bind(mark,"<Enter>",tip)
                c.tag_bind(mark,"<Leave>",lambda _:c.delete("point_readout"))
                if choose:
                    c.tag_bind(mark,"<Button-1>",lambda _,i=i:choose(i))


def team(d,u,games,group,caption,coach,initial=None):
    from analysis_view import popup, canvas, tree, num, block

    groups=list(stats.TEAM)
    w=popup(d,u,"Leo-Kennzahlen · Save-Analyse",caption+" · Türkis: Eigene | Rosa: Gegner")
    bar=u.frm(w);bar.pack(fill="x",padx=12)
    category=ttk.Combobox(bar,state="readonly",values=groups,width=23)
    category.set(group if group in groups else groups[0]);category.pack(side="left")
    metric=ttk.Combobox(bar,state="readonly",width=46);metric.pack(side="left",padx=6)
    compare=ttk.Combobox(bar,state="readonly",values=("Gleiche Spiele","Alle belegten Werte"),width=20)
    compare.current(0);compare.pack(side="right")
    header=tk.StringVar()
    info=tk.StringVar()
    h=block(w,"",16,bold=True,color=z.TEAL);h.configure(textvariable=header);h.pack(fill="x")
    desc=u.lbl(w,textvariable=info,size=9,color=u.MUTED,padx=12,pady=4,wraplength=1050)
    desc.pack(fill="x")
    desc.bind("<Configure>",lambda e:desc.configure(wraplength=max(200,e.width-24)))
    tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=12,pady=4)
    trendpage=u.frm(tabs);tabs.add(trendpage,text="Verlauf")
    totalpage=u.frm(tabs);tabs.add(totalpage,text="Vergleichsbalken")
    current={};ordered_ids=[]
    def select(i):
        if i<len(ordered_ids):
            item=ordered_ids[i]
            rows.selection_set(item);rows.see(item)
    line=canvas(trendpage,lambda c:plot(c,current.get("points",[]),trend=True,unit=current.get("einheit",""),choose=select))
    summary=canvas(totalpage,lambda c:plot(c,current.get("summary",[]),unit=current.get("einheit","")))
    pane=u.frm(w);pane.pack(fill="x")
    rows=tree(pane,u,(("name","Partie"),("value","Eigene"),("other","Gegner"),("basis_a","Basis Eigene"),("basis_b","Basis Gegner")),[],height=5)
    for k in ("basis_a","basis_b"):
        rows.column(k,width=164)
    def sync(_=None):
        m=stats.TEAM[category.get()][max(0,metric.current())]
        r=stats.report(games,m)
        rows.delete(*rows.get_children())
        key="gemeinsame" if compare.current()==0 else "alle verfügbare"
        a,b=(r[s][key] for s in ("eigene","gegner"))
        header.set(f'{m.name}   •   {num(a["wert"],3)} : {num(b["wert"],3)} {m.unit}')
        scope=f'{r["gepaart"]}/{r["ausgewählt"]} mit Werten für beide Teams'
        if compare.current()==1:
            scope+=f' · Eigene {a["spiele"]}, Gegner {b["spiele"]} (unterschiedliche Stichproben möglich)'
        elif not r["gepaart"]:
            scope+=" · Einzelne Werte ggf. unter „Alle belegten Werte“"
        info.set(scope+"\n"+m.formula+" · "+m.meaning)
        pts=[];ordered_ids.clear()
        for g,l,rr in reversed(r["einzelspiele"]):
            if key=="gemeinsame" and (l is None or rr is None):
                l=rr=None
            left,right=m.value(l),m.value(rr)
            fmt=lambda v: "—" if not v else (num(v[0],3) if m.fixture else f"{num(v[0],3)} / {num(v[1],3)}")
            date=g["date"]
            pts.append((date[8:10]+"."+date[5:7]+".",left,right))
            ordered_ids.append(rows.insert("","end",values=(
                f'{date} · {g["opponent"]}',num(left,3),num(right,3),fmt(l),fmt(rr))))
        current.clear()
        current.update({k:v for k,v in r.items() if k!="einzelspiele"},
                       points=pts,summary=[("Zeitraum",a["wert"],b["wert"])],basis=key)
        plot(line,pts,trend=True,unit=m.unit,choose=select)
        plot(summary,current["summary"],unit=m.unit)
    def change(_=None, first=False):
        items=stats.TEAM[category.get()]
        metric.configure(values=[m.name for m in items])
        metric.current(next((i for i,m in enumerate(items) if first and m.name==initial),0))
        sync()
    category.bind("<<ComboboxSelected>>",change)
    for widget in (metric,compare):
        widget.bind("<<ComboboxSelected>>",sync)
    footer=u.frm(w);footer.pack(fill="x",padx=12,pady=4)
    def ask():
        picked=rows.item(rows.selection()[0],"values") if rows.selection() else None
        coach({"Kennzahlen-Detail":{k:v for k,v in current.items() if k not in ("points","summary")}|
               {"Auswahl":caption,"Markierte Partie":picked,"Quelle":"Gespeicherte Matchberichte"}})
    if edition.WITH_AI:
        u.btn(footer,"Kennzahl mit Leo besprechen",ask,True).pack(side="right")
    change(first=True)
    return w


def players(d,u,season,caption,coach):
    from analysis_view import popup, canvas, tree, num, block

    w=popup(d,u,"Leo-Kennzahlen · Spieler",caption+" · Ligazeilen des eigenen Vereins, keine einzelnen Spielberichte")
    options=u.frm(w);options.pack(fill="x",padx=12)
    menu=ttk.Combobox(options,state="readonly",values=[m.name for m in stats.PLAYER],width=32)
    menu.pack(side="left");menu.current(0)
    minutes=ttk.Combobox(options,state="readonly",values=("Alle Minuten","Ab 450 Minuten","Ab 900 Minuten"),width=19)
    minutes.pack(side="left",padx=6);minutes.current(1 if any((p.get("minutes") or 0)>=450 for p in season) else 0)
    hint=tk.StringVar()
    label=block(w,"",9,color=z.MUTED);label.configure(textvariable=hint,wraplength=950);label.pack(fill="x")
    current={}; chart=canvas(w,lambda c:plot(c,current.get("points",[]),unit=current.get("einheit","")))
    pane=u.frm(w);pane.pack(fill="x")
    rows=tree(pane,u,(("name","Spieler"),("value","Kennzahl"),("min","Minuten"),("numerator","Zähler"),("denominator","Nenner")),[],height=7)
    by={}
    def refresh(_=None):
        m=stats.PLAYER[menu.current()]
        floor=(0,450,900)[minutes.current()]
        eligible=[p for p in season if (p.get("minutes") or 0)>=floor]
        result=[(p,stats.player_result(p,m)) for p in eligible]
        result.sort(key=lambda t:(t[1]["wert"] is None,-(t[1]["wert"] or 0),t[0]["name"]))
        known=sum(q["wert"] is not None for _,q in result)
        hint.set(f"{known}/{len(eligible)} Spieler mit Wert · {m.formula}\n{m.meaning} Die Grafik zeigt die sechs höchsten Werte, keine Leistungsrangliste.")
        rows.delete(*rows.get_children());by.clear()
        points=[]
        for p,q in result:
            basis=q["basis"] or (None,None)
            i=rows.insert("","end",values=(p["name"],num(q["wert"],3),num(q["minuten"]),num(basis[0],3),num(basis[1],3)))
            by[i]=(p,q)
            if q["wert"] is not None and len(points)<6:
                points.append((p["name"],q["wert"],None))
        current.update(points=points,einheit=m.unit)
        plot(chart,points,unit=m.unit)
    def ask():
        picked=rows.selection()
        if picked:
            p,q=by[picked[0]]
            coach({"Spieler-Kennzahl":{"Name":p["name"],"Kennzahl":menu.get(),**q,
                                      "Datengrundlage":"Ligazeile des eigenen Vereins (Save)", "Save-Stand":caption}})
    for widget in (menu,minutes):
        widget.bind("<<ComboboxSelected>>",refresh)
    if edition.WITH_AI:
        u.btn(w,"Markierten Spieler mit Leo besprechen",ask,True).pack(anchor="e",padx=12,pady=4)
    refresh()
    return w


def connections(d,u,edges,caption,coach,*,teamwide):
    from analysis_view import popup, canvas, tree, num, block

    all_rows=stats.connection_profile(edges)
    w=popup(d,u,"Leo-Kennzahlen · Passverbindungen",
            caption+" · Gespeicherte FM-Verbindungen, keine Aufzeichnung")
    statement=("Anteil an den im Teamnetz gelesenen Zuspielen" if teamwide else
               "Anteil in diesem ausgewählten Datenausschnitt, nicht am ganzen Teamnetz")
    info=tk.StringVar()
    label=block(w,"",9,color=z.MUTED);label.configure(textvariable=info,wraplength=950);label.pack(fill="x")
    current={};c=canvas(w,lambda c:plot(c,current.get("points",[]),unit="%"))
    pane=u.frm(w);pane.pack(fill="x")
    tab=tree(pane,u,(("name","Von → An"),("value","Pässe"),("other","Alle an Empf."),("receiver","Empfänger %"),("network","Netz %")),
             [(p["von"]+" → "+p["an"],p["pässe"],p["ankünfte"],num(p["anteil_empfänger"]),num(p["anteil_netz"])) for p in all_rows],height=6)
    by=dict(zip(tab.get_children(),all_rows))
    def update(_=None):
        row=by.get(tab.selection()[0]) if tab.selection() else None
        current["points"]=[("Am Empfänger",row["anteil_empfänger"],None),("Im Netz",row["anteil_netz"],None)] if row else []
        info.set((f'{row["von"]} → {row["an"]}: {row["pässe"]} von {row["ankünfte"]} vergleichbaren Zuspielen an den Empfänger. ' if row
                  else "Keine abgeglichenen Verbindungen für die Auswahl. ")+statement+
                 ". Nur angekommene Pässe; kein Beweis für Rollenchemie oder Pressinganfälligkeit.")
        plot(c,current["points"],unit="%")
    def ask():
        if tab.selection():
            coach({"Passverbindung":{"Partie":caption,"Abschnitt":statement,"Quelle":"Vorhandene FM-Berichtsdaten",**by[tab.selection()[0]]}})
    tab.bind("<<TreeviewSelect>>",update)
    if by:tab.selection_set(next(iter(by)))
    update()
    if edition.WITH_AI:
        u.btn(w,"Verbindung mit Leo besprechen",ask,True).pack(anchor="e",padx=12,pady=4)
    return w

"""Last positively identified starting players from a completed match, not a tactic."""
from tkinter import Toplevel,ttk

# Match reports expose position classes, not tactical coordinates or ball phases.
CODES={"TW":0,"RV":2,"LV":3,"IV":4,"LS":101,"RS":102,"DM":7,"RM":8,"LM":9,
       "ZM":10,"RA":11,"LA":12,"OM":13,"ST":14}

def latest(games):
    fallback=None
    for g in sorted(games,key=lambda q:(q.get("date") or "",str(q.get("key") or "")),reverse=True):
        if g.get("gf") is None or g.get("ga") is None:continue
        players={}
        ambiguous=set()
        for row in g.get("players",()):
            if row.get("side")!="own" or row.get("match_starter") is not True:continue
            ident=row.get("id")
            label=row.get("name")
            if type(ident) is not int or ident<=0 or not isinstance(label,str) or not label.strip():continue
            value=(label,row.get("match_position") or "—",row.get("minutes"))
            if ident in players and players[ident]!=value:ambiguous.add(ident)
            players.setdefault(ident,value)
        if not 1<=len(players)<=11:continue
        records=[(ident,*value) for ident,value in players.items() if ident not in ambiguous]
        if records:
            data=dict(date=g.get("date"),opponent=g.get("opponent"),key=g.get("key"),
                      rows=sorted(record[1:] for record in records),players=records,score=(g["gf"],g["ga"]))
            if len(records)==11 and all(record[2] in CODES for record in records):return data
            if fallback is None:fallback=data
    return fallback

def board(evidence):
    import team_source
    slots=[];picks={}
    for i,record in enumerate(sorted(evidence["players"],key=lambda q:(CODES.get(q[2],1000),q[0]))):
        ident,name,pos,minutes=record
        picks[i]={"uid":ident,"name":name,"position":pos,"minutes":minutes}
        code=CODES.get(pos)
        slot={"codes":[code] if code is not None else [],"mask":0,"role":None}
        # Only the historical schematic is painted; no in/out phases inferred.
        slots.append({"number":i,"defend":None,"ip":slot})
    layout,_=team_source.board({"slots":slots},"ip")
    return layout,picks

def open_window(d,u,evidence):
    win=Toplevel(d.r,bg=u.BG);win.title("Letzte belegte Startelf");win.geometry("660x520")
    a,b=evidence["score"]
    name=f'{evidence["date"] or "Datum offen"} · {evidence["opponent"] or "Gegner offen"}'
    if a is not None and b is not None:name+=f" · {a}:{b}"
    u.lbl(win,name,15,bold=True,padx=12,pady=8).pack(fill="x")
    u.lbl(win,f'{len(evidence["rows"])}/11 belegte Starter · Historischer Spielbericht, keine aktive Aufstellung.',
          size=10,color=u.MUTED,padx=12,pady=5).pack(fill="x")
    view=ttk.Treeview(win,columns=("name","position","minutes"),show="headings",height=11)
    for k,title,width in (("name","Spieler",260),("position","Matchposition",185),("minutes","Minuten",80)):
        view.heading(k,text=title);view.column(k,width=width)
    for who,where,minutes in evidence["rows"]:
        view.insert("","end",values=(who,where,minutes if minutes is not None else "—"))
    view.pack(fill="both",expand=True,padx=12,pady=12)
    return win

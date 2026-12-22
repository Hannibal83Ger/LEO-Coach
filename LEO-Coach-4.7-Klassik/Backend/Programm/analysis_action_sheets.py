"""Small data-backed visual sheets for saved match events."""
from collections import Counter, defaultdict
from math import hypot
import zipper_theme as z
from fm_map_hover import get as hover
from analysis_save_maps import rows_for, zone_id


def rows_for_sheet(game, side, sheet, actor=None):
    rows=rows_for(game,side,actor=actor)
    out=[]
    for group,r in rows:
        kind=r.get("type","") if group=="Andere Aktionen" else group
        if sheet=="Offensive":
            keep=(group in ("Schüsse","Flanken") or kind=="Dribbling" or
                  group=="Pässe" and (r.get("key_pass") or r.get("chance_marked")))
        elif sheet=="Defensive":
            keep=group=="Andere Aktionen" and any(w in kind for w in ("Tackling","Ballgewinn","Luftduell","Ball fest","Ball abge","Klär","Abgefangen","Block"))
        elif sheet=="Standards":
            keep=group in ("Pässe","Flanken") and r.get("restart") not in (None,"Offenes Spiel")
            if keep:kind=r["restart"]
        elif sheet=="Abschlüsse":
            keep=group=="Schüsse"
            if keep:kind=r.get("result","Schuss")
        elif sheet=="Ballverluste":
            keep=kind=="Ballverlust"
        else:
            keep=False
        if keep:
            out.append((kind,r))
    return out


def groups(rows):
    out=defaultdict(list)
    for category,row in rows:
        code=zone_id(row.get("start"))
        if code is not None:
            out[code].append((category,row))
    return out


def breakdown(rows):
    return Counter(category for category,_ in rows).most_common()


def errors_to_goals(game, side, actor=None):
    """Do not link a nearby turnover to a goal without a native relation."""
    rows=rows_for(game,side,actor=actor)
    links=[r for kind,r in rows if r.get("native_goal_error") is True and r.get("goal_event_id") is not None]
    shots=rows_for(game,"other" if side=="own" else "own","Schüsse")
    goals={g.get("event"):g for _,g in shots if g.get("result")=="Tor" and g.get("event") is not None}
    return [(e,goals[e["goal_event_id"]]) for e in links if e["goal_event_id"] in goals], list(goals.values())


def pass_directions(rows):
    """Orientation relative to attack direction; no progress metric is implied."""
    result=defaultdict(list)
    for r in rows:
        a,b=r.get("start"),r.get("end")
        if zone_id(a) is None or zone_id(b) is None:continue
        # Normalized axes cover different pitch dimensions (reference 68 × 105 m);
        # the octants are geometric direction, never "progressive pass" credit.
        dx=(b[0]-a[0])*34;dy=(b[1]-a[1])*52.5
        x,y=abs(dx),abs(dy)
        flank="links" if dx<0 else "rechts"
        if hypot(dx,dy)<.65:label="Kaum Ortswechsel"
        elif y<=x*.41421356:label=f"Quer {flank}"
        elif x<=y*.41421356:label="Vorwärts" if dy>0 else "Rückwärts"
        else:label=f"Diagonal {'vorwärts' if dy>0 else 'rückwärts'} {flank}"
        result[label].append(r)
    return sorted(result.items(),key=lambda x:(-len(x[1]),x[0]))


def draw_shots(c,rows,*,clicked=None):
    from analysis_view import pitch,num
    from analysis_save_maps import coords
    from analysis_match_cards import point
    c.delete("all");t=hover(c);t.set("")
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<50:return
    xy,_,_=pitch(c,w,h,studio=True)
    colors={"Tor":z.NEUTRAL,"Gehalten":z.TEAL,"Daneben":z.MUTED,"Geblockt":z.OPPONENT}
    info={}
    for category,row in rows:
        p=row.get("start")
        if not point(p):continue
        x,y=coords(p,xy)
        xg=row.get("xg")
        radius=6 if xg is None else 4+9*max(0,min(1,xg))**.5
        marker=c.create_oval(x-radius,y-radius,x+radius,y+radius,fill=colors.get(category,z.BLUE),
                             outline=z.DARK,width=1,activefill=z.INK,tags=("sheet-shot",))
        info[marker]=f'{row["minute"]}′ · {category} · {num(xg,3)} xG'
        if clicked:c.tag_bind(marker,"<Button-1>",lambda _,r=row,l=category:clicked(l,[(l,r)]))
    if not info:
        c.create_text(w/2,h/2,text="Keine belegten Abschlüsse",fill=z.MUTED)
    t.set("Gold = Tor · Kreisgröße = einzelnes xG, sofern gespeichert",info)

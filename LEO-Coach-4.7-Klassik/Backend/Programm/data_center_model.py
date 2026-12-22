"""Pure projection of exact saved-match evidence. Never merges the FMMatchLens source."""
from collections import Counter
import math
import analysis_save_maps as maps
import analysis_action_sheets as sheets

SECTIONS=("Übersicht","Spielanalyse","Taktikanalyse","Spieler & Verbindungen",
          "Standards","Gegneranalyse","Nachspiel-Labor","Saison & Entwicklung","LEO-Analyst")
LAYERS=("Passnetz","Passwege","Aktionszonen","Schüsse","Flanken","Ballverluste","Ballgewinne",
        "Aufstellung","Offensive","Defensive","Standards","Tore & Gegentore","Gefahrenzonen")
PERIODS=("Gesamtes Spiel","Minute 1–45","Ab Minute 46","Eigener Minutenbereich")
RESTARTS=("Alle Situationen","Offenes Spiel","Standards")
SIDES=("Eigene Mannschaft","Gegner","Beide")
COUNTED=("Pässe","Flanken")
C=Counter

def valid_point(pt):
    return isinstance(pt,(list,tuple)) and len(pt)==2 and all(type(q) in (float,int) and math.isfinite(q) and abs(q)<=1.05 for q in pt)

def side_labels(g,own):
    return {"own":own or "Eigene Mannschaft","other":g.get("opponent") or "Gegner"}

def scores(g,own):
    if g is None:return "Kein Spiel ausgewählt", "—", "—", ""
    if g.get("own_side")=="home":
        return own,g.get("gf"),g.get("ga"),g.get("opponent")
    return g.get("opponent"),g.get("ga"),g.get("gf"),own

def normalize_side(ref,which):
    # The retained reader already corrects coordinates to each team's direction.
    x,y=ref
    return (x,y) if which=="own" else (-x,-y)

def items(g,layer,side):
    if layer=="Gefahrenzonen":
        return sheets.rows_for_sheet(g,side,"Ballverluste")+sheets.rows_for_sheet(g,side,"Abschlüsse")
    if layer in ("Offensive","Defensive","Standards","Ballverluste"):
        return sheets.rows_for_sheet(g,side,layer)
    if layer in ("Schüsse","Tore & Gegentore"):
        out=sheets.rows_for_sheet(g,side,"Abschlüsse")
        return out if layer=="Schüsse" else [entry for entry in out if entry[1].get("result")=="Tor"]
    if layer in ("Passnetz","Passwege"):return [(kind,r) for kind,r in maps.rows_for(g,side,"Pässe") if r.get("counted") is True]
    if layer=="Flanken":return maps.rows_for(g,side,"Flanken")
    if layer=="Ballgewinne":
        return [(kind,r) for kind,r in maps.rows_for(g,side,"Ballwechsel") if kind=="Ballgewinn"]
    if layer=="Aufstellung":return []
    return maps.rows_for(g,side)

def known_restart(row):
    # Shot/body/time metadata by itself does not identify a restart.
    return row.get("restart")

def between(row,span):
    if span is None:return True
    minute=row.get("minute")
    return type(minute) is int and span[0]<=minute<=span[1]

def selection(game,layer,sides,actor=None,span=None,restart=None,pass_role="both"):
    if not game:return []
    output=[]
    for side in sides:
        for kind,row in items(game,layer,side):
            roles=(row.get("actor"),)
            if layer in ("Passnetz","Passwege"):
                if pass_role=="in":roles=(row.get("receiver"),)
                elif pass_role=="both":roles+=(row.get("receiver"),)
            if actor is not None and (side!=actor[0] or actor[1] not in roles):continue
            if not between(row,span):continue
            if restart=="Offenes Spiel" and known_restart(row)!="Offenes Spiel":continue
            if restart=="Standards" and known_restart(row) in (None,"Offenes Spiel"):continue
            output.append((side,kind,row))
    return sorted(output,key=lambda t:(t[2].get("clock") or 0,t[2].get("event",t[2].get("id")) or 0))

def compare_windows(game,layer,sides,actor=None,restart=None,pass_role="both"):
    # Display minute only; a reliable custom period marker is not present on all event rows.
    return ([len(selection(game,layer,sides,actor,span,restart,pass_role=pass_role)) for span in ((1,45),(46,130))],
            "Anzeigeminuten, keine garantierte Halbzeiten-Trennung: Nachspielzeit kann Minute 46+ enthalten.")

def source_report(g):
    if not g:return {"reports":0,"events":0,"identified":0,"starts":0,"shots":0,"xg":0,"status":"Keine Partie"}
    e=sum(len(rows) for group in (g.get("retained_events") or {}).values() for rows in group.values())
    x=sum(len(rows) for rows in (g.get("retained_crosses") or {}).values())
    names=sum(bool(p.get("name")) for team in (g.get("event_players") or {}).values() for p in team.values())
    starts=sum(p.get("match_starter") is True and p.get("side")=="own" for p in g.get("players",()))
    shots=[r for group in (g.get("retained_events") or {}).get("shots",{}).values() for r in group]
    reports=sum(bool(g.get(t)) for t in ("own","other"))
    status="Berichte & Ereignisse" if e+x else "Nur Spielbericht" if reports else "Nur Ergebnis"
    return dict(reports=reports,events=e+x,identified=names,starts=starts,shots=len(shots),
                xg=sum(r.get("xg") is not None for r in shots),status=status)

def breakdown(rows):
    groups=C(); on=C();xg=C();missing=C()
    for side,kind,row in rows:
        groups[side]+=1
        if row.get("completed") is True:on[side]+=1
        if not valid_point(row.get("start")):missing[side]+=1
        if row.get("xg") is not None:xg[side]+=row["xg"]
    return groups,on,xg,missing

def rows_by_zone(rows,focus=None):
    boxes={}
    for side,kind,row in rows:
        pt=row.get("start")
        if not valid_point(pt):continue
        pos=normalize_side(pt,side) if focus=="both" else pt
        z=maps.zone_id(pos)
        if z is not None:boxes.setdefault(z,[]).append((side,kind,row))
    return boxes

def scene(g,side,row):
    e=g.get("retained_events") or {}
    passes=(e.get("passes",{}).get(side) or [])+(g.get("retained_crosses",{}).get(side) or [])
    by={p["id"]:p for p in passes if p.get("id") is not None}
    chain=[by[x] for x in row.get("supply_ids",()) if x in by]
    links=[p for p in passes if row.get("event") is not None and (p.get("shot") or {}).get("event")==row["event"]]
    return {"shot":row,"chain":chain,"direct":links[0] if len(links)==1 else None,
            "assist":chain[-1] if chain and row.get("reconciled_supply")==chain[-1].get("actor") else None,
            "initial_loss":"Nicht bestätigt"}

def pass_stats(rows,side):
    own=[r for s,k,r in rows if s==side and r.get("counted") is True]
    complete=[r for r in own if r.get("completed") is True]
    return {"Versuche":len(own),"Angekommen":len(complete),"Schlüsselpässe":sum(r.get("key_pass") is True for r in own),
            "Mit Empfänger":sum(maps.slot(r.get("receiver")) for r in complete),
            "Ins letzte Drittel (Endpunkt)":sum(valid_point(r.get("start")) and valid_point(r.get("end")) and
                  r["start"][1]<1/3<=r["end"][1] for r in complete)}

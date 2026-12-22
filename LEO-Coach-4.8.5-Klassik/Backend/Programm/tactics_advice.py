"""Offline match briefing. Facts and rule-based advice are deliberately kept separate."""
from collections import Counter
from contextlib import closing
from datetime import date
import hashlib
import json
from math import isfinite
from pathlib import Path
import sys
import warnings

import role_panel as roles
import save_source as live
import scouting as s

REV=1
METRICS=("expected_goals","shots","shots_on_target","shots_outside_box",
         "progressive_passes","possession_percent")
SEASON=("minutes","goals","assists","expected_goals","expected_assists","shots","shots_outside_box",
        "progressive_passes","key_passes","pressures_attempted","pressures_completed")

def numeric(value):
    return value if type(value) in (int,float) and isfinite(value) and value>=0 else None

def metric(row,names):
    return {f:numeric(getattr(row,f,None)) for f in names}

def key(x):
    return (x.competition_id,x.home_team_id,x.away_team_id,str(x.date))

def get_calendar(fixtures,own,today):
    # Only team_id, never a search by team name. Use fixture dates from the same save revision.
    unique={}
    conflicts=set()
    for f in fixtures:
        if f.date is None or f.home_team_id==f.away_team_id:
            continue
        k=key(f)
        signature=(f.played,f.home_goals,f.away_goals,getattr(f,"kick_off_time",None))
        if k in unique:
            if unique[k][1]!=signature:conflicts.add(k)
        else:
            unique[k]=(f,signature)
    schedule=[f for k,(f,_) in unique.items() if k not in conflicts]
    ordered=sorted((f for f in schedule if not f.played and f.date>=today and
                    own in (f.home_team_id,f.away_team_id)),
                   key=lambda f:(f.date,str(getattr(f,"kick_off_time",None) or "")))
    next_match=ordered[0] if ordered else None
    if next_match and len(ordered)>1 and (next_match.date,getattr(next_match,"kick_off_time",None))==(
            ordered[1].date,getattr(ordered[1],"kick_off_time",None)):
        next_match=None  # No false tie-break when two fixtures have the same timestamp.
    def history(team):
        return sorted((f for f in schedule if f.date<=today and f.played and
                       team in (f.home_team_id,f.away_team_id) and
                       numeric(f.home_goals) is not None and numeric(f.away_goals) is not None),
                      key=lambda f:(f.date,str(getattr(f,"kick_off_time",None) or ""),str(key(f))),reverse=True)[:5]
    return next_match,history

def read_snapshot(fm,own):
    diagnostics={}
    def read(label,reader,build):
        try:
            with warnings.catch_warnings(record=True) as notes:
                warnings.simplefilter("always")
                ans=build(reader())
            diagnostics[label]={"warnings":len(notes)}
            return ans
        except Exception as exc:
            diagnostics[label]={"error":type(exc).__name__}
            return None
    today=fm.info.game_date
    if not isinstance(today,date):
        raise ValueError("Das Save-Datum war nicht lesbar.")
    calendar=read("Spielplan",fm.fixtures,lambda all_rows:get_calendar(all_rows,own,today))
    nxt,history=calendar if calendar else (None,lambda _:[])
    rival=None
    next_doc=None
    if nxt:
        home=nxt.home_team_id==own
        rival=nxt.away_team_id if home else nxt.home_team_id
        next_doc={"date":str(nxt.date),"home":home,"name":(nxt.away_club_name if home else nxt.home_club_name)
                  or "Gegnername nicht lesbar","competition":nxt.competition_name}
    own_games=history(own)
    rival_games=history(rival) if rival is not None else []
    needed={key(f) for f in own_games+rival_games}
    def read_reports(rows):
        by={}
        ambiguous=set()
        for row in rows:
            k=key(row)
            if k not in needed or row.team_id not in k[1:3]:
                continue
            entry=(k,row.team_id)
            if entry in by:ambiguous.add(entry)
            else:by[entry]=metric(row,METRICS)
        return {k:v for k,v in by.items() if k not in ambiguous}
    reports=(read("Matchberichte",fm.team_match_stats,read_reports) or {}) if needed else {}
    def pack(games,team_id):
        matches=[]
        for f in games:
            home=team_id==f.home_team_id
            other=f.away_team_id if home else f.home_team_id
            matches.append({"date":str(f.date),"opponent":(f.away_club_name if home else f.home_club_name) or "?",
                "gf":f.home_goals if home else f.away_goals,"ga":f.away_goals if home else f.home_goals,
                "stats":reports.get((key(f),team_id)),"against":reports.get((key(f),other))})
        return matches
    def players(rows):
        by={}
        ambiguous=set()
        for p in rows:
            if p.team_id!=own or p.kind!="league" or not p.player_uid or not p.player_name:
                continue
            entry=str(p.player_uid)
            if entry in by:ambiguous.add(entry)
            else:
                r=metric(p,SEASON)
                if r["minutes"]:
                    by[entry]={"name":p.player_name,**r}
        return {k:v for k,v in by.items() if k not in ambiguous}
    season=read("Spieler-Ligastatistik",fm.player_season_stats,players) or {}
    return {"save_date":str(today),"build":str(fm.info.build),"team":own,
            "next":next_doc,"own":pack(own_games,own),"opponent":pack(rival_games,rival),
            "players":season,"diagnostics":diagnostics}

def cached(db,src,team):
    hit=db.execute("select data from advice_snapshots where src=? and team=? and rev=?",(src,team,REV)).fetchone()
    return json.loads(hit[0]) if hit else None

def collect(root,src,team,path):
    with closing(s.open_db(root)) as db:
        material=cached(db,src,team)
        if material is not None:return material
        p=Path(path).resolve(strict=True)
        st=live.sig(p)
        key="fm27:"+hashlib.sha256((live.info_key(root,p)+str(st)).encode()).hexdigest()
        if key!=src:raise ValueError("Der Save wurde geändert. Warte auf die Aktualisierung.")
        vend=str(Path(__file__).with_name("vendor"))
        if vend not in sys.path:sys.path.insert(0,vend)
        import fmsave
        with fmsave.open(p) as fm:
            material=read_snapshot(fm,int(team))
        if st!=live.sig(p):raise ValueError("FM hat beim Lesen gespeichert. Bitte erneut versuchen.")
        with db:
            db.execute("insert or replace into advice_snapshots select id,?,?,? from sources where id=?",
                       (team,REV,json.dumps(material,ensure_ascii=False,allow_nan=False),src))
        return material

def de(v,digits=2):
    return f"{v:.{digits}f}".replace(".",",")

def form(matches):
    counts=Counter("S" if m["gf"]>m["ga"] else "U" if m["gf"]==m["ga"] else "N" for m in matches)
    return (f'{counts["S"]} S / {counts["U"]} U / {counts["N"]} N · '
            f'{sum(m["gf"] for m in matches)}:{sum(m["ga"] for m in matches)} Tore '
            f'({len(matches)} Spiele, neuestes zuerst).') if matches else "Keine Ergebnisse im Save gefunden."

def xg_form(games):
    valid=[(m["stats"]["expected_goals"],m["against"]["expected_goals"]) for m in games if
           m["stats"] and m["against"] and m["stats"].get("expected_goals") is not None and
           m["against"].get("expected_goals") is not None]
    if not valid:return None
    return (len(valid),sum(x[0] for x in valid)/len(valid),sum(x[1] for x in valid)/len(valid))

def shooting(games):
    valid=[m["stats"] for m in games if m["stats"] and m["stats"].get("shots")
           and m["stats"].get("expected_goals") is not None]
    if not valid:return None
    shots=sum(r["shots"] for r in valid)
    xg=sum(r["expected_goals"] for r in valid)
    on=sum(r["shots_on_target"] for r in valid) if all(r.get("shots_on_target") is not None for r in valid) else None
    outside=sum(r["shots_outside_box"] for r in valid) if all(r.get("shots_outside_box") is not None for r in valid) else None
    return {"n":len(valid),"shots":shots,"xg":xg,"rate":xg/shots,"on":on,"outside":outside}

def observed_role(role):
    # SI describes these contextual tendencies; never calculate absolute screen coordinates.
    return {
        "Inside Wing-Back":"SI beschreibt, dass der inverse Flügelverteidiger im tiefen Aufbau breit beginnen und später ins defensive Mittelfeld einrücken kann.",
        "Inverted Wing-Back":"SI beschreibt, dass der inverse Flügelverteidiger im tiefen Aufbau breit beginnen und später ins defensive Mittelfeld einrücken kann.",
        "Pressing Defensive Midfielder":"SI beschreibt, dass der pressende Sechser im Block tiefer bleiben und bei hohem Pressing herausschieben kann.",
    }.get(role)

def role_findings(slots,season):
    for q in slots:
        if not q.get("name"):
            continue
        record=season.get(str(q.get("tag")))
        if record and record["name"]!=q["name"]:record=None
        name=q["name"]
        before=q.get("role")
        desc=observed_role(before)
        desired=q.get("draft")
        if not desired and not desc:
            continue
        title=f'{name} · {q["phase_label"]} · {q.get("pos") or "Position offen"}'
        parts=[]
        if desired:parts.append(f'FM: {before or "unbekannt"} → Entwurf: {desired}.')
        if record:
            rate_keys=(("key_passes","Schlüsselpässe"),("progressive_passes","progressive Pässe"),("pressures_attempted","Druckaktionen"))
            counts=[]
            if record["minutes"]>=450:
                for k,caption in rate_keys:
                    if record.get(k) is not None:
                        counts.append(f'{de(record[k]*90/record["minutes"],1)} {caption}/90')
            totals=[f'{record[k]} {caption}' for k,caption in (("goals","Tore"),("assists","Vorlagen"))
                    if record.get(k) is not None]
            stats=", ".join(totals+counts)
            parts.append(f'Liga, aktueller Verein: {record["minutes"]} Min.'+(" · "+stats+"." if stats else ""))
        else:parts.append("Keine eindeutig zugeordnete Liga-Leistung.")
        if desc:parts.append(desc+" Das belegt keine tatsächlichen Laufwege in deinem Spiel.")
        if q.get("note"):parts.append("Leo: "+q["note"]+" Als Änderung testen, nicht als beobachtete Wirkung lesen.")
        yield title," ".join(parts)

def briefing(data,slots=(),tactic_date=None):
    """Report sections as title/text pairs for the UI, clipboard or a later local model."""
    nxt=data["next"]
    title=(f'{nxt["name"]} · {"Heim" if nxt["home"] else "Auswärts"} · {nxt["date"]}' if nxt else
           "Nächste Partie nicht eindeutig lesbar")
    parts=[("Nächster Gegner",title)]
    for name,games in (("Unsere Form",data["own"]),("Gegnerform",data["opponent"])):
        note=form(games)
        if games:
            note+=" "+", ".join(f'{m["gf"]}:{m["ga"]} {m["opponent"]}' for m in games)+"."
        x=xg_form(games)
        if x:note+=f' Ø {de(x[1])} xG / {de(x[2])} xGA in {x[0]}/{len(games)} Spielen mit beidseitigen Berichten.'
        if name=="Gegnerform":
            for metric_key,label in (("possession_percent","% Ballbesitz"),("progressive_passes","progressive Pässe")):
                vals=[m["stats"][metric_key] for m in games if m["stats"] and m["stats"].get(metric_key) is not None]
                if vals:note+=f' Ø {de(sum(vals)/len(vals),1)} {label} ({len(vals)}/{len(games)}).'
        parts.append((name,note))
    shots=shooting(data["own"])
    if shots:
        n=len(data["own"]); report=(f'{shots["shots"]} Schüsse · {de(shots["xg"])} xG · {de(shots["rate"])} xG je Schuss '
                                    f'aus {shots["n"]}/{n} Spielen mit Daten.')
        if shots["on"] is not None:report+=f' {shots["on"]} aufs Tor.'
        if shots["outside"] is not None:report+=f' {shots["outside"]} von außerhalb des Strafraums.'
        parts.append(("Befund · Chancenqualität",report))
        if shots["n"]>=2 and shots["shots"]>=12 and shots["rate"]<.07:
            why="Treffer aufs Tor sagen etwas über die Zielgenauigkeit, nicht automatisch über die Güte der Chance."
            if shots["outside"] is not None and shots["outside"]/shots["shots"]>=.45:
                check="Viele Schüsse kamen von draußen. Teste weniger Distanzschüsse beim hauptsächlichen Schützen und vergleiche xG pro Schuss."
            else:
                check="Vor mehr Tempo oder weiteren Abschlüssen die Schusspositionen prüfen. Teste einen zusätzlichen Anspielpunkt im Strafraum."
            parts.append(("Leo-Rat · Qualität statt Menge",why+" "+check))
        elif shots["n"]<2:
            parts.append(("Leo-Rat · Erst vergleichen","Ein Bericht allein trägt noch keinen dauerhaften Taktikwechsel."))
    ox=xg_form(data["opponent"])
    if ox and ox[0]>=3 and ox[1]>=1.6:
        parts.append(("Leo-Rat · Gegner respektieren",
           f'Der Gegner kam in {ox[0]} Berichten auf Ø {de(ox[1])} xG. Teste zum Start eine klare Absicherung im Zentrum, '
           "statt beide Seiten gleichzeitig vorzuschieben. Die Berichte zeigen nicht, über welche Zone die Chancen entstanden."))
    if tactic_date and tactic_date!=data["save_date"]:
        parts.append(("Zeitstand","Entwurf/Live-Aufstellung und Statistik haben verschiedene Spieltage. Die Leistung ist nicht automatisch mit dieser Variante erzielt worden."))
    role_notes=list(role_findings(slots,data["players"]))[:4]
    parts.extend(role_notes)
    ranked=[]
    seen=set()
    for q in slots:
        uid=str(q.get("tag"))
        if uid in seen:continue
        row=data["players"].get(uid)
        if not row or row["name"]!=q.get("name") or row["minutes"]<450:continue
        seen.add(uid)
        ranked.append(row)
    if ranked:
        def standout(k):
            candidates=[p for p in ranked if p.get(k) is not None and p[k]>0]
            return max(candidates,key=lambda p:(p[k]*90/p["minutes"],p["minutes"])) if candidates else None
        shown=[]
        for k,label in (("key_passes","Schlüsselpässe"),("pressures_attempted","versuchte Druckaktionen"),
                        ("goals","Tore")):
            best=standout(k)
            if best:
                shown.append(f'{best["name"]}: {de(best[k]*90/best["minutes"],1)} {label}/90 ({best["minutes"]} Min.)')
        if shown:parts.append(("Spielerprofil · Leistung der gespielten Liga-Rollen","; ".join(shown)+
                               ". Spitze unter den verknüpften Startern mit mindestens 450 Min.; kein Nachweis für die Entwurfsrolle."))
    if not any(k.startswith("Leo-Rat") for k,_ in parts) and not role_notes:
        parts.append(("Leo-Rat · Kein Zwang zur Änderung","Die gelesenen Zahlen liefern noch keinen klaren Anlass zum Umbau. "
                      "Geänderte Rollen mit den nächsten vollständigen Berichten vergleichen."))
    errors=[k for k,v in data["diagnostics"].items() if v.get("error")]
    parts.append(("Datenstand",f'FM-Save {data["save_date"]} · Build {data["build"]}. '
                  "Spiel- und Gegnerform aus den jeweils bis zu fünf jüngsten gespeicherten Ergebnissen; "
                  "Spielerwerte ausschließlich Liga beim aktuellen Team. Empfehlung ist kein Matchnachweis."
                  +(" Nicht lesbar: "+", ".join(errors)+"." if errors else "")))
    return parts

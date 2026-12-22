"""LEO KI 2.0: deterministic, scoped match analytics. No model or FM writes."""
from collections import Counter, defaultdict
from math import isfinite

SIDES=("own","other")
def numeric(x): return type(x) in (int,float) and isfinite(x)
def rnd(x): return round(x,6) if numeric(x) else None
def ratio(a,b): return rnd(a/b) if numeric(a) and numeric(b) and b>0 else None
def missing(reason): return {"status":"NICHT VERFÜGBAR","reason":reason}
def stat_rows(packet):
    return {r["Kennzahl"]:{s:r.get(k) for s,k in zip(SIDES,("Eigenes Team","Gegner"))} for r in packet.get("Statistik je Seite",[])}

def compare(packet,metric):
    d=stat_rows(packet).get(metric,{})
    a,b=d.get("own"),d.get("other")
    if not (numeric(a) and numeric(b)):return missing("Kennzahl nicht auf beiden Seiten belegt")
    return {"metric":metric,"own":a,"other":b,"more":"own" if a>b else "other" if b>a else "equal","delta_own_minus_other":rnd(a-b)}

def shotlist(rows, count, goals, expected_xg):
    if not isinstance(rows,list) or type(count)!=int or len(rows)!=count:return None
    ids=[r.get("event_id") for r in rows]
    if any(type(x)!=int for x in ids) or len(set(ids))!=len(ids):return None
    if any(type(r.get("goal"))!=bool or not numeric(r.get("xg")) or not 0<=r["xg"]<=1 for r in rows):return None
    if sum(r["goal"] for r in rows)!=goals:return None
    # Team report rounded to 3 decimals; compare with same event sum, not a different feed.
    if not numeric(expected_xg) or abs(sum(r["xg"] for r in rows)-expected_xg)>0.0015:return None
    return rows

def stamp(r):
    m,s=r.get("minute"),r.get("second")
    if type(m)==int and type(s)==int and 0<=m<=130 and 0<=s<60:
        # period-end / added-time ambiguity must stay unknown rather than reorder halves.
        if r.get("added") or r.get("period_end"):return None
        return m*60+s
    return None

def summarize(rows):
    xg=sum(r["xg"] for r in rows)
    return {"shots":len(rows),"xg":rnd(xg),"xg_per_shot":ratio(xg,len(rows))}

def distributions(rows):
    top=sorted(rows,key=lambda r:(-r["xg"],r["event_id"]))[:3]; ids={r["event_id"] for r in top}
    scored=[r for r in rows if r["goal"]]
    allx=sum(r["xg"] for r in rows)
    def brief(rs):
        return [{"event":r["event_id"],"minute":r.get("minute"),"xg":rnd(r["xg"]),"goal":r["goal"],"body":r.get("subtype")} for r in rs]
    zone=defaultdict(list); unknown=[]
    for r in rows:
        pos=r.get("start")
        if not (isinstance(pos,(tuple,list)) and len(pos)==2 and all(numeric(v) and 0<=v<=1 for v in pos)):
            unknown.append(r);continue
        x,y=pos
        # side-relative, width x and depth y (0 = attacking goal); geometric thirds, NOT penalty-box labels.
        z=("links" if x<1/3 else "rechts" if x>=2/3 else "zentral")+"/"+("tornahes Drittel" if y<1/3 else "mittleres Drittel" if y<2/3 else "torfernes Drittel")
        zone[z].append(r)
    return {"status":"BERECHNET","top3":brief(top),"top3_sum":rnd(sum(r["xg"] for r in top)),
            "top3_share":ratio(sum(r["xg"] for r in top),allx),
            "without_top3":summarize([r for r in rows if r["event_id"] not in ids]),
            "scored":brief(scored),"scored_sum":rnd(sum(r["xg"] for r in scored)),
            "scored_share":ratio(sum(r["xg"] for r in scored),allx),
            "unconverted":summarize([r for r in rows if not r["goal"]]),
            "all_shot_ids":[r["event_id"] for r in rows],"zones":{k:summarize(v) for k,v in sorted(zone.items())},
            "zone_unknown":summarize(unknown),"zone_frame":"side-relative; 3x3 geometrisch; keine Strafraumgrenzen"}

def timeline(own,other):
    if own is None or other is None:return missing("Vollständige Abschlüsse beider Seiten nötig")
    combined=[(s,r) for s,rs in (("own",own),("other",other)) for r in rs]
    # explicit event identity globally unique and timestamps monotonic for chronological reconstruction
    ids=[r["event_id"] for _,r in combined]
    if len(set(ids))!=len(ids):return missing("Eindeutige Ereignis-IDs fehlen")
    if all(type(r.get("_clock"))==int and r["_clock"]>=0 for _,r in combined):
        order=sorted(combined,key=lambda p:(p[1]["_clock"],p[1]["event_id"]))
    elif all(stamp(r) is not None for _,r in combined):
        order=sorted(combined,key=lambda p:(stamp(p[1]),p[1]["event_id"]))
    else:return missing("Eindeutige Zeitachse/Spielzeit fehlt")
    # Same-second order comes from evidenced event IDs, otherwise clock order governs.
    if any(a[1]["event_id"]>=b[1]["event_id"] for a,b in zip(order,order[1:])):
        return missing("Zeitachse und Ereignisreihenfolge widersprechen sich")
    score={"own":0,"other":0}; states={k:{s:[] for s in SIDES} for k in ("Führung","Unentschieden","Rückstand")}
    goals=[]
    for s,r in order:
        state="Führung" if score["own"]>score["other"] else "Rückstand" if score["own"]<score["other"] else "Unentschieden"
        states[state][s].append(r)
        if r["goal"]:
            score[s]+=1
            goals.append({"side":s,"minute":r["minute"],"second":r["second"],"event":r["event_id"],"score_after":f"{score['own']}:{score['other']}"})
    opp=[g for g in goals if g["side"]=="other"]
    return {"status":"BERECHNET","goals":goals,"conceded_minutes":[g["minute"] for g in opp],
            "conceded_display_clock_gaps_seconds":[(b["minute"]-a["minute"])*60+b["second"]-a["second"] for a,b in zip(opp,opp[1:])],
            "conceded_by_15min":dict(Counter(str(max(0,(g["minute"]-1)//15)*15+1)+"-"+str((max(0,(g["minute"]-1)//15)+1)*15) for g in opp)),
            "by_score_before_shot":{k:{s:summarize(v) for s,v in groups.items()} for k,groups in states.items()},
            "qualification":"Abstände auf angezeigter Uhr, nicht reale Spielzeit. Keine xG pro Spielminute ohne exakte Zustandsexposition; xG/Schuss je Spielstand, kein Kausalbeweis."}

def loss_danger(other, sequences, losses):
    if other is None or sequences is None or losses is None:return missing("Abschlüsse oder verknüpfte Ereignisdaten fehlen")
    by={r["event_id"]:r for r in other}
    loss_counts=Counter(r.get("event_id") for r in losses)
    seen=set(); proven=[]
    for seq in sequences:
        shot=seq.get("shot") or {}; sid=shot.get("event_id")
        if sid not in by or sid in seen:continue
        seen.add(sid)
        loss=seq.get("loss") or {}; lid=loss.get("event_id")
        if type(lid)==int and loss_counts[lid]==1 and lid<sid and seq.get("recovery"):
            proven.append({"loss":lid,"shot":sid,"xg":rnd(by[sid]["xg"])})
    return {"status":"BERECHNET - TEILABDECKUNG","linked_shots":len(proven),"linked_xg_lower_bound":rnd(sum(r["xg"] for r in proven)),
            "verified_sequences":len(seen),"all_opponent_shots":len(other),"unknown_link_status":len(other)-len(proven),
            "links":proven,"qualification":"Nur eindeutig verknüpfte Ballverluste; fehlende Verknüpfung beweist keinen Nicht-Ballverlust. Keine Schuldzuweisung."}

def analyse(packet,shots=None,sequences=None,losses=None):
    stats=stat_rows(packet); result={"scope":packet.get("Spielschlüssel"),"source":packet.get("Quelle"),"opponent":packet.get("Gegner"),"status":"BERECHNET","side_metrics":{}}
    shots=shots or {}; verified={}
    for s,gkey in zip(SIDES,("Eigene Tore","Gegner Tore")):
        xg=stats.get("xG",{}).get(s); n=stats.get("Schüsse",{}).get(s); g=packet.get(gkey)
        verified[s]=shotlist(shots.get(s),n,g,xg)
        result["side_metrics"][s]={"goals":g,"shots":n,"xg":xg,"xg_per_shot":ratio(xg,n),
            "goals_minus_xg":rnd(g-xg) if numeric(g) and numeric(xg) else None,"conversion":ratio(g,n),
            "distribution":distributions(verified[s]) if verified[s] is not None else missing("Abschlüsse/xG/Tore nicht vollständig abgestimmt")}
    a,b=[result["side_metrics"][s]["xg_per_shot"] for s in SIDES]
    xa,xb=[result["side_metrics"][s]["xg"] for s in SIDES]
    na,nb=[result["side_metrics"][s]["shots"] for s in SIDES]
    result["opponent_shot_quality_pct_higher"]=rnd(((xb/nb)/(xa/na)-1)*100) if all(numeric(v) and v>0 for v in (xa,na,nb)) and numeric(xb) else None
    result["comparisons"]={k:compare(packet,k) for k in stats}
    result["timeline"]=timeline(verified["own"],verified["other"])
    result["goal_event_comparison"]={"scenes":[{k:r.get(k) for k in ("Minute","Abschlussart","xG","Quelle","Belegte Passfolge","Belegter vorheriger Ballverlust")} for r in packet.get("Gegentore",[])],"rule":"Gemeinsamkeit nur aus bekannten Feldern, keine Ursache aus fehlender Kette"}
    result["danger_after_loss"]=loss_danger(verified["other"],sequences,losses)
    result["offense_vs_risk"]={"xg_balance":rnd(result["side_metrics"]["own"]["xg"]-result["side_metrics"]["other"]["xg"]) if all(numeric(result["side_metrics"][s]["xg"]) for s in SIDES) else None,
      "after_own_attack":missing("Keine durchgängige eigene Angriffs- und gegnerische Abschlusskette vorhanden"),"by_tactical_setting":missing("Historische verifizierte Taktik-Zeitsegmente fehlen; derzeit keine Zuordnung zu Einstellungen")}
    return result

def claim_check(report,metric,side,relation,value):
    """Structured propositions only; no assertion that arbitrary prose is fully checked."""
    if metric=="xG pro Schuss":
        vals={s:report["side_metrics"][s]["xg_per_shot"] for s in SIDES}
    elif metric=="Tore":
        vals={s:report["side_metrics"][s]["goals"] for s in SIDES}
    elif metric in ("Kopfballtore","Fußtore"):
        vals={}
        target="Kopf" if metric=="Kopfballtore" else "Fuß"
        for s in SIDES:
            d=report["side_metrics"][s]["distribution"]
            goals=d.get("scored")
            vals[s]=sum(x.get("body")==target for x in goals) if isinstance(goals,list) and all(x.get("body") in ("Kopf","Fuß") for x in goals) else None
    elif metric=="Tor in Minute" and relation=="equals" and side in SIDES and numeric(value):
        t=report["timeline"]
        if t.get("status")!="BERECHNET":return missing("Torzeitachse fehlt")
        minutes=[g["minute"] for g in t["goals"] if g["side"]==side]
        return {"status":"BELEGT" if value in minutes else "WIDERSPRUCH","metric":metric,"side":side,"claimed":value,"actual_minutes":minutes}
    elif metric=="Eigener Ballverlust vor Gegentor" and side=="other" and relation=="equals" and numeric(value):
        scenes=[g for g in report["goal_event_comparison"]["scenes"] if g.get("Minute")==value]
        if len(scenes)!=1 or scenes[0].get("Belegter vorheriger Ballverlust") is not True:
            return missing("Kein eindeutig zugeordneter eigener Ballverlust; weder Schuld noch Nicht-Ereignis nachgewiesen")
        return {"status":"BELEGT","metric":metric,"minute":value}
    else: vals=report.get("comparisons",{}).get(metric,{})
    if side not in SIDES or not numeric(vals.get(side)):return missing("Faktenbasis fehlt")
    actual=vals[side]; ref=vals.get("other" if side=="own" else "own")
    if relation=="equals":
        if not numeric(value):return missing("Numerischer Behauptungswert fehlt")
        ok=abs(actual-value)<0.000001
    elif relation in ("more","less","same") and numeric(ref):
        ok={"more":actual>ref,"less":actual<ref,"same":actual==ref}[relation]
    else:return missing("Unbekannter Vergleich oder Gegenseite fehlt")
    return {"status":"BELEGT" if ok else "WIDERSPRUCH","metric":metric,"side":side,"relation":relation,"claimed":value,"actual":actual,"comparison":ref}

def audit_text(text,report):
    """Narrow transparent checker: 'weniger/mehr Ecken (10 zu 5)' etc. No semantic guarantee."""
    import re
    flags=[]
    for m in re.finditer(r"\b(mehr|weniger|höhere[nrs]?|niedrigere[nrs]?)\s+(Ecken|Schüsse|Abschlüsse|Tore|xG(?:-Summe)?)\b[^()\n]{0,30}\(\s*(\d+(?:[,.]\d+)?)\s*(?:zu|:|vs\.?)\s*(\d+(?:[,.]\d+)?)\s*\)",text,re.I):
        rel,metric,a,b=m.groups(); a,b=float(a.replace(",",".")),float(b.replace(",","."))
        if not (a>b if rel.casefold()=="mehr" or rel.casefold().startswith("höh") else a<b):
            flags.append({"status":"WIDERSPRUCH prüfen","quote":m.group(),"reason":"Vergleich widerspricht den in Klammern genannten Zahlen; Zitatkontext prüfen"})
    own=report["side_metrics"]["own"]; opp=report["side_metrics"]["other"]
    for m in re.finditer(r"\b(\d+)\s*:\s*(\d+)\s+(?:gewonnen|gesiegt|verloren)",text,re.I):
        if (int(m[1]),int(m[2]))!=(own["goals"],opp["goals"]):
            flags.append({"status":"WIDERSPRUCH","quote":m.group(),"reason":"Ergebnis abweichend: "+str(own["goals"])+":"+str(opp["goals"])})
    name=(report.get("opponent") or "").split(" ")[0]
    if name:
        for m in re.finditer(r"\b"+re.escape(name)+r"(?:\s+\d+)?\s+(?:hat|hatte|erzielte)\s+(\d+)\s+(Ecken|Schüsse|Abschlüsse)",text,re.I):
            metric="Schüsse" if m[2].casefold()=="abschlüsse" else m[2].capitalize()
            actual=report["comparisons"].get(metric,{}).get("other")
            if numeric(actual) and int(m[1])!=actual:
                flags.append({"status":"WIDERSPRUCH","quote":m.group(),"reason":"Gegnerwert "+str(actual)})
    for m in re.finditer(r"\bTorquote\s+(?:von\s+)?(\d+(?:[,.]\d+)?)\s*%",text,re.I):
        # no team association in arbitrary prose; only flag impossible for BOTH sides.
        x=float(m[1].replace(",","."))
        possible=[100*t["conversion"] for t in (own,opp) if numeric(t.get("conversion"))]
        if len(possible)==2 and all(abs(x-v)>0.6 for v in possible):
            flags.append({"status":"Faktenabweichung prüfen","quote":m.group(),"reason":"Quote passt zu keiner der beiden Mannschaften"})
    scope=report.get("scope") or {}; mid=scope.get("Spiel-ID")
    ids={int(i) for t in (own,opp) for i in t["distribution"].get("all_shot_ids",[])}
    valid=[]; unknown=[]
    for m in re.finditer(r"\[match:(\d+)(?::shot:(\d+))?\]",text,re.I):
        ok=int(m[1])==mid and (not m[2] or int(m[2]) in ids)
        (valid if ok else unknown).append(m.group())
    for m in re.finditer(r"\[MATCH_[^\]\n]+\]",text):
        if not re.fullmatch(r"\[MATCH_[A-Z0-9_.]+\]",m.group()):unknown.append(m.group())
    return {"checked":"Explizite Zahlvergleiche, einfache Ergebnis-/Statistikbehauptungen und Spiel-/Abschlussreferenzen, keine allgemeine semantische Prüfung",
            "flags":flags,"source_refs_valid":valid,"source_refs_unknown_or_malformed":unknown}

def collect(client,packet):
    from core import call
    from coach import match_key
    key=packet["Spielschlüssel"]; mid=key["Spiel-ID"]
    def pages(kind,side):
        off=0; rows=[]; total=None
        while off is not None:
            d=call(client,"leo_match_evidence",{"match_id":mid,"kind":kind,"side":side,"offset":off,"limit":100})
            if d.get("state")!="available":return None
            ident=match_key(d,mid)
            if any(ident.get(k)!=key.get(k) for k in ("Spiel-ID","Zweig","Datum","Eigenes Team-ID","Gegner-ID","Build")) or d.get("side")!=side:raise ValueError("Scope mismatch")
            if d.get("offset")!=off or (total is not None and d.get("total")!=total):raise ValueError("Pagination mismatch")
            total=d.get("total"); rows.extend(d.get("rows",[])); nxt=d.get("next_offset")
            if nxt is not None and (type(nxt)!=int or nxt<=off or len(rows)>5000):raise ValueError("Pagination limit")
            off=nxt
        if total!=len(rows):raise ValueError("Incomplete pagination")
        return rows
    # Evidence endpoint does not expose digest. Verify both raw shot endpoints before/after projection.
    def raw(side):
        off=0; rows=[]; total=None
        while off is not None:
            d=call(client,"leo_match_events",{"match_id":mid,"kind":"shots","side":side,"offset":off,"limit":100})
            if d.get("state")!="available":return None
            if match_key(d,mid)!=key or d.get("side")!=side:raise ValueError("Revision mismatch")
            if d.get("offset")!=off or (total is not None and d.get("total")!=total):raise ValueError("Pagination mismatch")
            total=d.get("total"); rows.extend(d.get("rows",[])); nxt=d.get("next_offset")
            if nxt is not None and (type(nxt)!=int or nxt<=off or len(rows)>5000):raise ValueError("Pagination limit")
            off=nxt
        if total!=len(rows):raise ValueError("Incomplete shots")
        return rows
    before={s:raw(s) for s in SIDES}; normalized={}
    for s in SIDES:
        events=pages("events",s) if before[s] is not None else None
        if events is None:normalized[s]=None;continue
        raw_index={r.get("event"):r for r in before[s]}
        shots=[r for r in events if r.get("kind")=="Schuss"]
        if len(raw_index)!=len(before[s]) or len(shots)!=len(raw_index):raise ValueError("Shot identity mismatch")
        for r in shots:
            q=raw_index.get(r.get("event_id"))
            if not q or q.get("xg")!=r.get("xg") or (q.get("result")=="Tor")!=r.get("goal") or q.get("minute")!=r.get("minute") or q.get("second")!=r.get("second"):
                raise ValueError("Shot event mismatch")
            r["_clock"]=q.get("clock")
        normalized[s]=shots
    seq=pages("sequences","other") if normalized["other"] is not None else None
    losses=pages("losses","own") if seq is not None else None
    if before!={s:raw(s) for s in SIDES}:raise ValueError("Stand während Analyse verändert")
    return analyse(packet,normalized,seq,losses)

def compact(report):
    """High-signal German facts, concise; full detail accessible with tools."""
    d=report["side_metrics"]; name=report.get("opponent") or "Gegner"
    def fmt(x,digits=3):return (f"{x:.{digits}f}".replace(".",",") if numeric(x) else "unbekannt")
    lines=[f"Ein Spiel {report.get('source')}: eigene Mannschaft {d['own']['goals']}:{d['other']['goals']} {name}."]
    for s,label in (("own","Eigene Mannschaft"),("other",name)):
        m=d[s]; lines.append(f"{label}: {m['shots']} Schüsse, {fmt(m['xg'])} xG, {m['goals']} Tore; {fmt(m['xg_per_shot'])} xG pro Schuss; Tore minus xG {fmt(m['goals_minus_xg'])}; Torquote {fmt(100*m['conversion'],1) if numeric(m['conversion']) else 'unbekannt'} %.")
        t=m["distribution"]
        if t.get("status")=="BERECHNET":
            lines.append(f"{label}: drei gefährlichste Schüsse {fmt(t['top3_sum'])} xG; restliche {t['without_top3']['shots']} Schüsse {fmt(t['without_top3']['xg'])} xG. Getrennt: verwandelte Chancen {fmt(t['scored_sum'])} xG ({fmt(t['scored_share']*100,1) if numeric(t['scored_share']) else 'unbekannt'} %); unverwandelt {fmt(t['unconverted']['xg'])} xG.")
    x=report["opponent_shot_quality_pct_higher"]
    if numeric(x):
        lines.append(f"CPU-Vergleich: {name}s durchschnittliche Chancenqualität pro Schuss ist {fmt(abs(x),1)} % {'höher' if x>=0 else 'niedriger'} als die eigene. Das ist keine Aussage über Ursache oder Schuld.")
    for k in ("Ecken","Schüsse","Ballbesitz %","xG","Klare Chancen"):
        v=report["comparisons"].get(k)
        if v and v.get("more"):
            who={"own":"eigene Mannschaft","other":name,"equal":"gleich"}[v["more"]]
            lines.append(f"{k}: eigene {v['own']}, {name} {v['other']}; mehr: {who}.")
    t=report["timeline"]
    if t.get("status")=="BERECHNET":
        lines.append("Torzeitachse (eigene Sicht nach dem Tor): "+", ".join(f"{g['minute']}:{g['second']:02d} {g['score_after']}" for g in t["goals"])+".")
        lines.append("Abschlüsse nach Spielstand vor dem Schuss: "+"; ".join(f"{k}: eigene {v['own']['shots']} Schüsse / {fmt(v['own']['xg'])} xG, {name} {v['other']['shots']} Schüsse / {fmt(v['other']['xg'])} xG" for k,v in t["by_score_before_shot"].items())+". Keine Zeitexposition, daher keine Rate pro Minute.")
    else:lines.append("Vollständige Torzeitachse unbekannt.")
    for g in report["goal_event_comparison"]["scenes"]:
        chain=g["Belegte Passfolge"]
        lines.append(f"Gegentor Minute {g['Minute']}, {g['Abschlussart']}, xG {fmt(g['xG'])}: "+(f"{chain} Pässe belegt" if chain is not None else "Passfolge unbekannt")+". Eigener Ballverlust "+("zugeordnet" if g["Belegter vorheriger Ballverlust"] is True else "nicht belegt")+".")
    for s,label in (("own","Eigene Mannschaft"),("other",name)):
        z=d[s]["distribution"].get("zones",{})
        if z:
            zone,summary=max(z.items(),key=lambda x:x[1]["xg"])
            lines.append(f"{label}: Zone mit höchster xG-Summe {zone}, {summary['shots']} Schüsse, {fmt(summary['xg'])} xG (geometrische Drittel).")
    loss=report["danger_after_loss"]
    if "linked_shots" in loss:lines.append(f"Gefahr nach Ballverlust: {loss['linked_shots']} belegte Verknüpfungen, xG-Untergrenze {fmt(loss['linked_xg_lower_bound'])}; bei {loss['unknown_link_status']} gegnerischen Abschlüssen Verknüpfungsstatus offen. Kein Beweis für null Konter.")
    else:lines.append("Gefahr nach Ballverlust: nicht verfügbar.")
    lines.append("Taktikabhängiger Ertrag/Risiko und Chancen nach eigenen Angriffen: keine verifizierten historischen Ketten bzw. Taktik-Zeitsegmente. Keine Behauptung über konkrete Formation, Pressing, Laufwege oder Schuld.")
    return "\n".join(lines)

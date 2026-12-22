"""Read-only cross-fixture defensive evidence, using existing verified post-match chains."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from math import isfinite
from pathlib import Path
import json
import sys

UNAVAILABLE = "NICHT VERFÜGBAR"
CALCULATED = "BERECHNET"
VERIFIED = "BELEGT"
ZONES = ("Tornah links", "Tornah zentral", "Tornah rechts",
         "Außerhalb des Strafraums links", "Außerhalb des Strafraums zentral",
         "Außerhalb des Strafraums rechts")
RESTART = ("Ecke", "Freistoß", "Einwurf", "Elfmeter", "Abstoß", "Anstoß")
ORIGINS = RESTART + ("Flankenzuspiel", "Passzuspiel")
GUIDES = {
    "Ecke": ("Ecken verteidigen", "Zugelassene Kopfballabschlüsse nach Ecken pro Partie"),
    "Freistoß": ("Freistöße verteidigen", "Zugelassene Abschlüsse aus belegten Freistoßfolgen pro Partie"),
    "Einwurf": ("Seitliche Absicherung bei Einwürfen prüfen", "Zugelassene Abschlüsse nach Einwurffolgen pro Partie"),
    "Flankenzuspiel": ("Flankenabwehr und zweite Bälle trainieren", "Zugelassene Abschlüsse nach Flankenzuspielen pro Partie"),
    "Passzuspiel": ("Abstände und Passwegschutz vor dem Strafraum trainieren", "Zugelassene Abschlüsse nach belegten Passzuspielen pro Partie"),
}
LIMITS = (
    "Eine Ballverlust-Verknüpfung belegt weder Schuld noch Kausalität.",
    "Abschlussorte belegen keine Spielerpositionen zur selben Zeit, Laufwege oder Deckungsfehler.",
    "Bei Datenausfällen keine Nullwerte unterstellen; nur Partien mit vergleichbarer Abdeckung vergleichen.",
    "Trainingsideen sind nachvollziehbare Regeln und keine KI-Empfehlungen oder Erfolgsgarantien.",
)

def _window(n):
    if type(n) is not int or not 1 <= n <= 10:
        raise ValueError("Defensive: Fenster muss zwischen 1 und 10 Spielen liegen.")
    return n

def _int(v):
    return v if type(v) is int and v >= 0 else None

def _num(v):
    return type(v) in (float, int) and isfinite(v)

def _text(v):
    return v.strip()[:160] if isinstance(v, str) and v.strip() else None

def _day(v):
    try:
        return v if isinstance(v,str) and date.fromisoformat(v).isoformat()==v else None
    except ValueError:
        return None

def _zone(p):
    if not isinstance(p, (list, tuple)) or len(p) != 2 or not all(_num(x) and 0 <= x <= 1 for x in p):
        return None
    width, depth = 1-p[0], p[1]
    # Own defensive viewpoint: invert lateral coordinate, retain distance from own goal.
    in_box = depth <= 16.5/105 and abs(width-.5) <= 20.16/68
    column = 0 if width < .42 else 2 if width > .58 else 1
    return ZONES[column + (0 if in_box else 3)]

def _origin(seq):
    if not seq:
        return None
    chain = seq.get("chain") or []
    if not chain:
        return None
    restart = chain[0].get("restart")
    if restart in RESTART:
        return restart
    if restart == "Offenes Spiel":
        kind = chain[-1].get("kind")
        return {"Flanke":"Flankenzuspiel","Pass":"Passzuspiel"}.get(kind)
    return None

def _shots(side):
    coverage = side.get("coverage") or {}
    if _int(coverage.get("shots")) is None:
        return None
    return [s for s in side.get("actions", ())
            if s.get("kind") == "Schuss" and not s.get("duplicate")]

def _group(rows, field, minimum=1):
    groups=defaultdict(list)
    for row in rows:
        k=row[field]
        if k is not None:
            groups[k].append(row)
    result=[]
    for k,g in groups.items():
        fixtures=len({x["fixture_id"] for x in g})
        if fixtures>=minimum:
            result.append({"label":k,"matches":fixtures,"count":len(g),
                           "source_ids":[x["source_id"] for x in g],"quality":CALCULATED})
    return sorted(result,key=lambda r:(-r["matches"],-r["count"],r["label"]))

def _unique_chains(shots, seq):
    by_shot = Counter(_int(s.get("event_id")) for s in shots)
    by_seq = defaultdict(list)
    for row in seq:
        s=row.get("shot") or {}
        k=_int(s.get("event_id"))
        if k is not None and by_shot[k]==1:
            by_seq[k].append(row)
    return {k:g[0] for k,g in by_seq.items() if len(g)==1}

def analyze(matches, limit=5):
    """Analyze the latest completed fixtures only; never backfill older data-rich fixtures."""
    _window(limit)
    by_fixture = {}
    seen = set()
    for entry in matches:
        fid=_int(entry.get("fixture_id"))
        day=_day(entry.get("day"))
        if fid is None or day is None:
            continue
        if fid in seen: 
            by_fixture.pop(fid,None)  # Ambiguous input must never look like a second fixture.
            continue
        seen.add(fid)
        by_fixture[fid]=entry
    ordered=sorted(by_fixture.items(),key=lambda m:(m[1]["day"],m[0]),reverse=True)[:limit]
    fixtures=[]; scenes=[]; shot_rows=[]; people=defaultdict(list)
    for fid,m in ordered:
        evidence=m.get("evidence42") or {}
        accepted_frame=evidence.get("schema")==1 and evidence.get("frame")=="side-relative"
        side=(evidence.get("other") or {}) if accepted_frame else {}
        own=(evidence.get("own") or {}) if accepted_frame else {}
        shots=_shots(side)
        own_shots=_shots(own)
        ga=_int(m.get("ga")); gf=_int(m.get("gf"))
        fixture={"fixture_id":fid,"source_id":f"match:{fid}","day":m["day"],"name":_text(m.get("name")),
                 "gf":gf,"ga":ga,"shots_against":None if shots is None else len(shots),
                 "shots_for":None if own_shots is None else len(own_shots),
                 "xga":None,"xga_shots":None,"xg_for":None,"xg_for_shots":None,
                 "goals_observed":None,"goal_chain_count":None,"quality":VERIFIED if ga is not None else UNAVAILABLE}
        fixtures.append(fixture)
        for group,value_key,count_key in ((shots,"xga","xga_shots"),(own_shots,"xg_for","xg_for_shots")):
            if group is not None:
                values=[s["xg"] for s in group if _num(s.get("xg")) and 0<=s["xg"]<=1]
                fixture[value_key]=round(sum(values),4) if values else None
                fixture[count_key]=len(values)
        if shots is None:
            continue
        goals=[s for s in shots if s.get("goal") is True]
        chains=_unique_chains(shots,side.get("sequences") or [])
        counts=Counter(_int(s.get("event_id")) for s in shots)
        # An inconsistent goal tally is reported, not used as verified scenario evidence.
        fixture["goals_observed"]=len(goals)
        if ga is None or len(goals)>ga:
            fixture["goal_chain_count"]=None
        else:
            fixture["goal_chain_count"]=0
        for shot in shots:
            k=_int(shot.get("event_id"))
            if k is None or counts[k]!=1:
                continue
            sequence=chains.get(k)
            if sequence and sequence["shot"].get("goal") is not shot.get("goal"):
                sequence=None
            origin=_origin(sequence)
            zone=_zone(shot.get("start"))
            item={"fixture_id":fid,"source_id":f"match:{fid}:shot:{k}","event_id":k,"minute":_int(shot.get("minute")),
                  "goal":shot.get("goal") is True,"origin":origin,"zone":zone,"quality":VERIFIED,
                  "origin_quality":VERIFIED if origin is not None else UNAVAILABLE,
                  "zone_quality":CALCULATED if zone is not None else UNAVAILABLE}
            shot_rows.append(item)
            if not item["goal"] or fixture["goal_chain_count"] is None:
                continue
            if sequence:
                fixture["goal_chain_count"]+=1
            related=[]
            last=((sequence or {}).get("chain") or [])[-1:]
            loss=(sequence or {}).get("loss")
            for role,event in (("Gegnerischer Abschluss",shot),("Letztes gegnerisches Zuspiel",last[0] if last else None),
                               ("Zugeordneter eigener Ballverlust",loss)):
                if not event:
                    continue
                uid=_int(event.get("uid")); name=_text(event.get("actor"))
                if uid is None or not name:
                    continue
                related.append({"role":role,"uid":uid,"name":name,"quality":VERIFIED})
                people[(role,uid)].append((item,name))
            scenes.append(dict(item,linked_sequence=bool(sequence),participants=related,
                               linked_own_loss=loss is not None))
    zones=_group(scenes,"zone")
    origins=_group(scenes,"origin")
    recurring=[]
    for field in ("zone","origin"):
        for record in _group(scenes,field,2):
            recurring.append(dict(record,kind=field))
    people_rows=[{"role":role,"uid":uid,"name":values[0][1],"count":len(values),
                  "matches":len({item["fixture_id"] for item,_ in values}),
                  "source_ids":[item["source_id"] for item,_ in values],"quality":CALCULATED}
                 for (role,uid),values in people.items()]
    people_rows.sort(key=lambda r:(r["role"],-r["matches"],-r["count"],r["name"],r["uid"]))
    recurring += [{"kind":"own_linked_loss","label":r["name"],"matches":r["matches"],"count":r["count"],
                   "source_ids":r["source_ids"],"quality":CALCULATED}
                  for r in people_rows if r["role"]=="Zugeordneter eigener Ballverlust" and r["matches"]>=2]
    recommendations=[]
    for r in recurring:
        if r["kind"]=="origin" and r["label"] in GUIDES:
            name,metric=GUIDES[r["label"]]
            baseline=[x for x in shot_rows if x["origin"]==r["label"]]
        elif r["kind"]=="zone":
            name="Strafraumschutz und Abstände im Block prüfen"
            metric=f"Zugelassene Abschlüsse in Zone {r['label']} pro Partie"
            baseline=[x for x in shot_rows if x["zone"]==r["label"]]
        else:
            continue
        if not baseline:
            continue
        denom=len({x["fixture_id"] for x in shot_rows if x[r["kind"]] is not None})
        if not denom:
            continue
        value=round(len(baseline)/denom,3)
        recommendations.append({"id":f"defensive:{len(recommendations)+1}","quality":CALCULATED,
            "focus":name,"reason":f"{r['count']} belegte Gegentore in {r['matches']} Partien ({r['label']}).",
            "source_ids":r["source_ids"],"measure":metric,
            "baseline":{"rate":value,"shots":len(baseline),"matches":denom},
            "target":"Senkung gegenüber dem Ausgangswert über bis zu fünf kommende Partien mit vergleichbarer Archivabdeckung."})
    away=[m["ga"] for m in fixtures if m["ga"] is not None]
    coverage={"window":limit,"fixtures":len(fixtures),"with_result":len(away),
              "with_opponent_shots":sum(m["shots_against"] is not None for m in fixtures),
              "with_located_opponent_shots":len({x["fixture_id"] for x in shot_rows if x["zone"] is not None}),
              "with_classified_origins":len({x["fixture_id"] for x in shot_rows if x["origin"] is not None}),
              "with_linked_goal":len({s["fixture_id"] for s in scenes if s["linked_sequence"]}),
              "goals_against":sum(away) if away else None,"goals_with_unique_evidence":len(scenes) if any(m["shots_against"] is not None for m in fixtures) else None,
              "goals_with_zone":sum(s["zone"] is not None for s in scenes) if scenes else None,
              "goals_with_origin":sum(s["origin"] is not None for s in scenes) if scenes else None,
              "goals_with_associated_loss":sum(s["linked_own_loss"] for s in scenes) if scenes else None}
    return {"schema":"leo.defensive.v1","source":"completed_match_archive",
            "quality":CALCULATED if away else UNAVAILABLE,
            "coverage":coverage,"fixtures":fixtures,"scenes":scenes,"zones":zones,"origins":origins,
            "participants":people_rows,"recurring":recurring,"recommendations":recommendations,
            "limitations":list(LIMITS)}

def read(root, limit=5):
    """Use only the accepted career's current archive branch, never look up live FM."""
    import post_match_archive as pm
    from insight_events42 import evidence42
    from source_plan341 import team_archive_context
    from wolke_store import archive_revision
    _window(limit)
    root=Path(root)
    doc, _, scope=team_archive_context(root)
    day=doc["source"]["game_date"]
    team=doc["team"]["team_id"]
    result=[]
    with closing(pm.open_readonly(root/"LEO-Nachspiel.sqlite")) as db:
        cursor=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
        if cursor:
            branch=cursor[0]
            offset=0
            while len(result)<limit:
                rows=pm.catalog(db,scope,branch,end=day,limit=40,offset=offset)
                for row in rows:
                    if row["team"]!=team:
                        continue
                    revision=archive_revision(pm.snapshots(db,branch,row["id"]),day)
                    if revision is None:
                        # Keep the season fixture as a coverage gap, not an older substitute.
                        result.append({"fixture_id":row["id"],"day":row["day"]})
                    else:
                        game=pm.view_match(db,branch,row["id"],revision["digest"])
                        if game.get("date") != row["day"]:
                            result.append({"fixture_id":row["id"],"day":row["day"]})
                        else:
                            result.append({"fixture_id":row["id"],"day":row["day"],"name":game.get("opponent"),
                                           "gf":game.get("gf"),"ga":game.get("ga"),"evidence42":evidence42(game)})
                    if len(result)==limit:
                        break
                if len(rows)<40:
                    break
                offset+=len(rows)
    return analyze(result,limit)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit(2)
    try:
        print(json.dumps(read(Path(sys.argv[1])),ensure_ascii=True,allow_nan=False))
    except (OSError,ValueError,TypeError,KeyError) as e:
        print("Defensive: keine verwertbare lokale Quelle ("+type(e).__name__+").",file=sys.stderr)
        raise SystemExit(2)

"""Directed passing productivity with exact identities, not FM chemistry lines."""
from collections import Counter, defaultdict
from math import sqrt


def completed(rows):
    return [r for r in rows if r.get("completed") and r.get("counted") and
            r.get("receiver") is not None and r["actor"]!=r["receiver"]]


def exact_bridge(rows,edges):
    """Align a same-fixture fully identical directed network only if unique.

    No player-name similarity, position guess, edge tolerance or loose totals.
    """
    a=Counter((r["actor"],r["receiver"]) for r in completed(rows))
    b={(i,j):n for i,j,_,_,n in edges}
    if not a or sorted(a.values())!=sorted(b.values()):return {}
    def signature(g):
        dirs=defaultdict(lambda:[[],[]])
        for (i,j),n in g.items():
            dirs[i][0].append(n);dirs[j][1].append(n)
        bucket=defaultdict(list)
        for id,(out,into) in dirs.items():bucket[tuple(sorted(out)),tuple(sorted(into))].append(id)
        return bucket
    one,two=signature(a),signature(b)
    if one.keys()!=two.keys():return {}
    if any(len(ids)!=1 or len(two[k])!=1 for k,ids in one.items()):return {}
    roster={ids[0]:two[k][0] for k,ids in one.items()}
    if {(roster[i],roster[j]):v for (i,j),v in a.items()}!=b:return {}
    return roster


def wilson_lower(n,d):
    if not d:return None
    p=n/d;z=1.96
    return (p+z*z/(2*d)-z*sqrt((p*(1-p)+z*z/(4*d))/d))/(1+z*z/d)


def tags(r):
    # A pass counts once even if it carries several FM markers and a linked shot.
    return bool(r.get("key_pass") or r.get("chance_marked") or r.get("assist_marked") or r.get("shot"))


def evidence(rows):
    n=len(rows);positive=sum(tags(r) for r in rows)
    shots=[r["shot"] for r in rows if r.get("shot")]
    xs=[s["xg"] for s in shots if s.get("xg") is not None]
    return {"Zuspiele":n,"Szenen":positive,"Schlüsselpässe":sum(r.get("key_pass",False) for r in rows),
            "Chancenmarker":sum(r.get("chance_marked",False) for r in rows),
            "Assistmarker":sum(r.get("assist_marked",False) for r in rows),
            "Flanken":sum(r.get("kind")=="Flanke" for r in rows),
            "Nahabschlüsse":len(shots),"Kopf":sum(s["body"]=="Kopf" for s in shots),"Fuß":sum(s["body"]=="Fuß" for s in shots),
            "Tore nach Nahanschluss":sum(s["result"]=="Tor" for s in shots),
            "xG belegt":len(xs),"Anschluss-xG":round(sum(xs),4) if xs else None,
            "Szenen je 100":round(100*positive/n,1) if n else None,"Vorsichtige Untergrenze":wilson_lower(positive,n)}


def match_study(game,side):
    streams=game.get("retained_events")
    if streams is None:return None
    cross=(game.get("retained_crosses") or {}).get(side,[])
    passes=streams["passes"].get(side,[])
    all_passes=[r for r in passes+cross if r.get("counted")]
    pairs=defaultdict(list);out=defaultdict(list);into=defaultdict(list)
    for r in completed(all_passes):
        a,b=r["actor"],r["receiver"]
        pairs[a,b].append(r);out[a].append(r);into[b].append(r)
    actions=defaultdict(Counter)
    shots=defaultdict(list)
    for e in streams["actions"].get(side,[]):actions[e["actor"]][e["type"]]+=1
    for s in streams["shots"].get(side,[]):shots[s["actor"]].append(s)
    attempts=Counter(r["actor"] for r in all_passes)
    completed_out=Counter(r["actor"] for r in all_passes if r["completed"])
    players={i:{"Abspiel":evidence(out[i]),"Annahme":evidence(into[i]),"Versuche":attempts[i],
                "Angekommen":completed_out[i],"Aktionen":dict(actions[i]),"Schüsse":len(shots[i]),
                "Eigene Schuss-xG":round(sum(s["xg"] for s in shots[i] if s["xg"] is not None),4) if shots[i] else None}
             for i in sorted(set(out)|set(into)|set(actions)|set(shots)|set(attempts))}
    confirmed = {int(i):p["name"] for i,p in game.get("event_players",{}).get(side,{}).items()}
    return {"confirmed":confirmed,"pairs":pairs,"players":players,"passes":passes,"crosses":cross,
            "actions":streams["actions"].get(side,[]),"shots":streams["shots"].get(side,[])}


def series(games,side,source_for):
    """Same-club and same-save named links. Production requires exact slot crosswalk."""
    import fm_retained_maps as native
    packets=0;named_effect_matches=0;links={}
    for g in games:
        p=source_for(g)
        row=(p or {}).get("reports",{}).get((g["team_id" if side=="own" else "opponent_id"],None))
        edges=native.edges(row)
        if not edges:continue
        packets+=1
        study=match_study(g,side)
        mapped={}
        if study:
            mapped=bridge_for(study,edges)
        if mapped:named_effect_matches+=1
        for a,b,x,y,n in edges:
            # Different opponents must never be treated as one team.
            key=(g["team_id" if side=="own" else "opponent_id"],a,b)
            pair=links.setdefault(key,{"Namen":[x,y],"Passnetz Spiele":0,"Passnetz Zuspiele":0,
                                      "Wirkungsspiele":0,"Wirkung verknüpft":[],"Positive Spiele":0})
            pair["Namen"]=[x,y]
            pair["Passnetz Spiele"]+=1;pair["Passnetz Zuspiele"]+=n
            if (a,b) in mapped:
                rows=mapped[a,b]
                pair["Wirkungsspiele"]+=1
                pair["Positive Spiele"]+=int(any(tags(r) for r in rows))
                pair["Wirkung verknüpft"].extend(rows)
    for pair in links.values():
        ver=pair.pop("Wirkung verknüpft")
        pair["Wirkung"]=evidence(ver) if ver else None
        pair["Wiederkehrender Hinweis"]=(pair["Positive Spiele"]>=2 and pair["Wirkungsspiele"]>=3 and len(ver)>=15)
    return list(links.values()),packets,named_effect_matches


def bridge_for(study,edges):
    approaches=(study["passes"],study["passes"]+study["crosses"],
                [r for r in study["passes"] if r["restart"]=="Offenes Spiel"],
                [r for r in study["passes"]+study["crosses"] if r["restart"]=="Offenes Spiel"])
    exact=[]
    for layer in approaches:
        roster=exact_bridge(layer,edges)
        if not roster:continue
        paths=defaultdict(list)
        for r in completed(layer):
            paths[roster[r["actor"]],roster[r["receiver"]]].append(r)
        exact.append(dict(paths))
    return exact[0] if exact and all(x==exact[0] for x in exact) else {}


def names_for(study,edges):
    match=bridge_for(study,edges)
    if not match:return study.get("confirmed",{})
    labels={a:x for a,_,x,_,_ in edges}|{b:y for _,b,_,y,_ in edges}
    slots={}
    for (a,b),rows in match.items():
        for r in rows:
            slots[r["actor"]]=labels[a];slots[r["receiver"]]=labels[b]
    return slots | study.get("confirmed",{})


def sequences(study,other,window=10):
    """Linked direct passes and observed transition windows, never full causal chains."""
    if study is None:return [],[]
    all_rows=study["passes"]+study["crosses"]
    recipes=[{"start":r["start"],"minute":r["minute"],"second":r["second"],"actor":r["actor"],
              "receiver":r["receiver"],"kind":r["kind"],"zone":r["flank"]+" · "+r["depth"],
              **{"shot":r["shot"]}} for r in all_rows if r.get("shot")]
    if other is None:return recipes,[]
    def t(v):return (v["minute"]-1)*60+v["second"]
    events=[(e["clock"],t(e),i,e) for i,s in enumerate((study,other)) for e in s["actions"]
            if e["type"] in ("Ballgewinn","Ballverlust")]
    out=[]
    for i,side in enumerate((study,other)):
        for shot in side["shots"]:
            before=[(clock,sec,owner,e) for clock,sec,owner,e in events
                    if 0<shot["clock"]-clock and 0<=t(shot)-sec<=window]
            if not before:continue
            last=max(a[0] for a in before)
            anchors=[e for c,s,owner,e in before if c==last and
                     ((owner==i and e["type"]=="Ballgewinn") or (owner!=i and e["type"]=="Ballverlust"))]
            if not anchors:continue
            own_event=next((e for e in anchors if e["type"]==("Ballgewinn" if i==0 else "Ballverlust")),None)
            if own_event is None:continue
            out.append({"Art":"Eigener Ballgewinn" if i==0 else "Eigener Ballverlust",
                        "Aktion":own_event,"Schuss":shot,"Sekunden":t(shot)-t(own_event)})
    return recipes,out

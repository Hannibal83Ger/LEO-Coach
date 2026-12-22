"""Project validated post-match archive rows into JSON for the native charts."""
from collections import Counter
from contextlib import closing
from math import exp
from pathlib import Path
import json,sys
src=Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(Path(__file__).resolve().parent/"Backend"/"Programm"))
import post_match_archive as archive
from source_plan341 import team_archive_context
from analysis_match_cards import point
from data_center_model import scene, selection
from leo_team_windows import project, verified_runs
from insight_events42 import evidence42, enrich_existing

def point01(p):
    return [(p[0]+1)/2,(1-p[1])/2] if point(p) else None

def zone(p):
    a=point01(p)
    return min(2,int(a[1]*3))*3+min(2,int(a[0]*3)) if a else None

def flows(rows):
    counts=Counter()
    for r in rows:
        a,b=zone(r.get("start")),zone(r.get("end"))
        if a is not None and b is not None: counts[a,b]+=1
    return [{"a":a,"b":b,"count":n} for (a,b),n in counts.most_common() if a!=b][:9]

def board(g, actor=None):
    e=g.get("retained_events") or {}
    passes=[r for _,_,r in selection(g,"Passwege",("own",))]
    crosses=(g.get("retained_crosses") or {}).get("own",[])
    shots=(e.get("shots") or {}).get("own",[])
    actions=(e.get("actions") or {}).get("own",[])
    all_shots=shots
    if actor is not None:
        passes=[r for r in passes if str(r.get("actor"))==actor]
        crosses=[r for r in crosses if str(r.get("actor"))==actor]
        shots=[r for r in shots if str(r.get("actor"))==actor]
        actions=[r for r in actions if str(r.get("actor"))==actor]
    # Crosses may also be present in pass rows. Count each located event only once.
    seen=set()
    points=[]
    for group,rows in (("transfer",passes+crosses),("shot",shots),("action",actions)):
        for r in rows:
            here=point01(r.get("start"))
            ident=r.get("event" if group=="shot" else "id")
            k=(group,ident)
            if here is None or (ident is not None and k in seen):continue
            if ident is not None:seen.add(k)
            points.append(here)
    bins=Counter((min(11,int(x*12)),min(17,int(y*18))) for x,y in points)
    heat=[sum(n*exp(-((a-x)**2+(b-y)**2)/3.2) for (a,b),n in bins.items()) for y in range(18) for x in range(12)]
    peak=max(heat,default=0)
    heat=[round(v/peak,3) for v in heat] if peak else heat
    zones=[0]*9
    for x,y in points:zones[min(2,int(y*3))*3+min(2,int(x*3))]+=1
    shot_zones=[0]*9
    xg_zones=[0.0]*9
    shot_quality=[0]*9
    for shot in shots:
        zz=zone(shot.get("start"))
        if zz is None:continue
        shot_zones[zz]+=1
        if type(shot.get("xg")) in (float,int):
            xg_zones[zz]+=shot["xg"]
            shot_quality[zz]+=1
    plays=[]
    for shot in all_shots:
        if shot.get("result")!="Tor":continue
        s=scene(g,"own",shot)
        if not s["chain"]:continue
        rows=[]
        for r in s["chain"]:
            a,b=point01(r.get("start")),point01(r.get("end"))
            if not (a and b):break
            if actor is None or str(r.get("actor"))==actor:
                rows.append({"start":a,"end":b,"label":r.get("kind") or "Pass"})
        else:
            title="Tor · "+str(shot.get("minute"))+". Minute"
            dot=point01(shot.get("start")) if actor is None or str(shot.get("actor"))==actor else None
            if rows or dot:plays.append({"title":title,"segments":rows,"shot":dot})
    def marks(rows):
        if actor is None:return []
        out=[]
        for row in rows:
            a,b=point01(row.get("start")),point01(row.get("end"))
            if not (a and b):continue
            if a==b:continue
            out.append({"start":a,"end":b,"minute":row.get("minute"),"completed":row.get("completed"),
                        "label":row.get("outcome") or "Ausgang nicht belegt"})
        return out
    own=g.get("own") or {}
    opponent=g.get("other") or {}
    names={str(k):x.get("name") for k,x in (g.get("event_players") or {}).get("own",{}).items() if x.get("name")}
    def leading(rows,success=None):
        def count(rows): return Counter(names[str(r.get("actor"))] for r in rows if str(r.get("actor")) in names)
        base=count(rows)
        good=count([r for r in rows if success(r)]) if success else {}
        return [{"name":n,"total":v,"good":good.get(n,-1)} for n,v in base.most_common(4)]
    pair_rows={}
    progression=[0,0,0]
    for r in passes:
        if r.get("completed") is not True:continue
        point_a,point_b=r.get("start"),r.get("end")
        if point(point_a) and point(point_b) and point_b[1]-point_a[1]>=0.18:
            progression[min(2,int((point_b[0]+1)*1.5))]+=1
        a,b=str(r.get("actor")),str(r.get("receiver"))
        if a==b or a not in names or b not in names:continue
        pair=tuple(sorted((a,b)))
        pair_rows.setdefault(pair,[]).append(r)
    duos=[]
    for (a,b),rows in sorted(pair_rows.items(),key=lambda z:(-len(z[1]),z[0]))[:6]:
        n=sum(str(x.get("actor"))==a for x in rows)
        located=[]
        for x in rows:
            p0,p1=point01(x.get("start")),point01(x.get("end"))
            if p0 and p1 and p0!=p1:
                located.append({"start":p0,"end":p1,"minute":x.get("minute"),"completed":str(x.get("actor"))==a,
                                "label":names[str(x.get("actor"))]+" → "+names[str(x.get("receiver"))]})
        duos.append({"auid":(g["event_players"]["own"].get(a) or g["event_players"]["own"].get(int(a),{})).get("id"),"buid":(g["event_players"]["own"].get(b) or g["event_players"]["own"].get(int(b),{})).get("id"),"a":names[a],"b":names[b],"ab":n,"ba":len(rows)-n,"keys":sum(x.get("key_pass") is True for x in rows),"marks":located})
    metrics=[]
    groups={
       "Chancen & Abschluss":(("xG","expected_goals"),("xG ohne Elfmeter","non_penalty_expected_goals"),("Schüsse","shots"),("Aufs Tor","shots_on_target"),("Geblockt","blocked_shots"),("Aus der Distanz","shots_outside_box"),("Großchancen","clear_cut_chances"),("Aluminium","woodwork")),
       "Ball & Aufbau":(("Ballbesitz %","possession_percent"),("Pässe","passes_attempted"),("Pässe angekommen","passes_completed"),("Pässe letztes Drittel","final_third_passes"),("Progressive Pässe","progressive_passes"),("Flanken","crosses_attempted"),("Flanken angekommen","crosses_completed"),("Laufdistanz (km)","distance_km")),
       "Duelle, Disziplin & Standards":(("Tacklings","tackles_attempted"),("Tacklings gewonnen","tackles_completed"),("Luftduelle","aerial_challenges_attempted"),("Kopfbälle gewonnen","headers_won"),("Fouls","fouls_made"),("Abseits","offsides"),("Gelbe Karten","yellow_cards"),("Rote Karten","red_cards"),("Ecken","corners"))}
    for group,keys in groups.items():
        for title,key in keys:
            focus=("Offensiv" if group=="Chancen & Abschluss" or key in
                   {"final_third_passes","progressive_passes","crosses_attempted","crosses_completed","offsides","corners"}
                   else "Defensiv" if key in {"tackles_attempted","tackles_completed","clearances","interceptions","saves"}
                   else "Neutral")
            metrics.append(dict(title=title,group=group,focus=focus,own=own.get(key),opponent=opponent.get(key)))
    def key_count(side):
        observed=[r["key_pass"] for _,_,r in selection(g,"Passwege",(side,)) if type(r.get("key_pass")) is bool]
        return sum(observed) if observed else None
    metrics.append(dict(title="Schlüsselpässe (Archiv)",group="Ball & Aufbau",focus="Offensiv",
                        own=key_count("own"),opponent=key_count("other")))
    def timeline(side):
        return [{"minute":r["minute"],"value":r["xg"]} for r in (e.get("shots") or {}).get(side,[])
                if type(r.get("minute")) is int and type(r.get("xg")) in (int,float)]
    players=[]
    actor_maps=[]
    if actor is None:
        profiles={x["id"]:dict(x) for x in g.get("players",[]) if x.get("side")=="own" and type(x.get("id")) is int and x.get("name")}
        refs=(g.get("event_players") or {}).get("own",{})
        ref_by_uid={}
        for slot,person in refs.items():
            uid=person.get("id")
            if type(uid) is int and person.get("name"):
                if uid in ref_by_uid:ref_by_uid[uid]=None
                else:ref_by_uid[uid]=str(slot)
                saved=profiles.setdefault(uid,{})
                for k,v in person.items():
                    if v is not None and saved.get(k) is None:saved[k]=v
        for uid,p in profiles.items():
            slot=ref_by_uid.get(uid)
            def actor_rows(rows):return [r for r in rows if slot is not None and str(r.get("actor"))==slot]
            scored=actor_rows(shots)
            feed=actor_rows(passes)
            xg=[r["xg"] for r in scored if type(r.get("xg")) in (int,float)]
            players.append({"uid":uid,"name":p["name"],"position":p.get("match_position"),"starter":p.get("match_starter"),
                "minutes":p.get("minutes"),"goals":p.get("goals"),"assists":p.get("assists"),"rating":p.get("rating"),
                "passes":p.get("passes_attempted"),"completed":p.get("passes_completed"),
                "entry":p.get("entered_at_minute"),"exit":p.get("left_at_minute"),
                "shots":len(scored) if slot is not None and shots else None,
                "on_target":sum(x.get("on_target") is True for x in scored) if slot is not None and shots else None,
                "crosses":len(actor_rows(crosses)) if slot is not None and crosses else None,
                "key_passes":sum(x["key_pass"] for x in feed if type(x.get("key_pass")) is bool) if any(type(x.get("key_pass")) is bool for x in feed) else None,
                "xg":round(sum(xg),3) if xg else None})
            if slot is not None and points:
                motion=board(g,slot)
                if motion["located"] or motion["plays"]:
                    actor_maps.append({"uid":uid,"name":p["name"],"view":motion})
        players.sort(key=lambda m:(not m["starter"],-(m["minutes"] or 0),m["name"]))
        actor_maps.sort(key=lambda x:x["name"])
    return {"evidence42":evidence42(g) if actor is None else None,
            "events":enrich_existing(project(g,passes,crosses,shots,actions),passes,crosses,shots,actions) if actor is None else [],"tracks":len(g.get("event_paths") or {}),"competition":str(g.get("competition") or ""),"name":g.get("opponent"),"day":g["date"],"gf":g["gf"],"ga":g["ga"],
            "xg":own.get("expected_goals"),"total_passes":len(passes),
            "complete_passes":sum(r.get("completed") is True for r in passes),
            "failed_passes":sum(r.get("completed") is False for r in passes),
            "crosses":len(crosses),"cross_left":sum(r.get("flank")=="Links" for r in crosses),
            "cross_right":sum(r.get("flank")=="Rechts" for r in crosses),
            "cross_completed":sum(r.get("completed") is True for r in crosses),
            "within_pass_zone":sum(zone(r.get("start")) is not None and zone(r.get("start"))==zone(r.get("end")) for r in passes),
            "within_cross_zone":sum(zone(r.get("start")) is not None and zone(r.get("start"))==zone(r.get("end")) for r in crosses),
            "duos":duos,"progression":progression,"players":players,"actor_maps":actor_maps,"timeline_own":timeline("own"),"timeline_other":timeline("other"),"metrics":metrics,"pass_leaders":leading(passes,lambda r:r.get("completed") is True),"cross_leaders":leading(crosses,lambda r:r.get("completed") is True),"shot_leaders":leading(shots,lambda r:r.get("on_target") is True),"zones":zones,"shot_zones":shot_zones,"xg_zones":xg_zones,"shot_quality":shot_quality,"heat":heat,"located":len(points),"passes":flows(passes),"cross_routes":flows(crosses),"pass_marks":marks(passes),"cross_marks":marks(crosses),"plays":plays}

with closing(archive.open_readonly(src)) as db:
    pin=src.parent/"astra-design-archive.json"
    if pin.is_file() and (src.parent/"freeze-design-test.flag").is_file():
        from source_plan341 import accepted
        from manual_tactics import snapshot_id
        selected=accepted(src.parent)
        proof=json.loads(pin.read_bytes())
        if proof["revision"]!=snapshot_id(selected) or proof["team"]!=selected["team"]:
            raise ValueError("Astra-Testarchiv passt nicht zum eingefrorenen Save-Stand.")
        scope=proof["scope"]
    else:
        selected,_,scope=team_archive_context(src.parent)
    team=selected["team"]["team_id"]
    current=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
    day=selected.get("source",{}).get("game_date","9999-12-31")
    from wolke_store import archive_revision
    matches=[]
    if current:
        branch=current[0]
        offset=0
        while True:
            rows=archive.catalog(db,scope,branch,end=day,limit=200,offset=offset)
            if not rows:break
            for row in rows:
                if row["team"]!=team:continue
                mid=row["id"]
                selected_rev=archive_revision(archive.snapshots(db,branch,mid),day)
                if selected_rev is None:continue
                revision=selected_rev["digest"]
                view=board(archive.view_match(db,branch,mid,revision))
                view["match_id"]=mid
                view["events"].extend(verified_runs(src,branch,mid,revision,team,view))
                matches.append(view)
            if len(rows)<200:break
            offset+=len(rows)
    # An empty archive is legitimate for a new career.
    print(json.dumps(matches,ensure_ascii=True,allow_nan=False))

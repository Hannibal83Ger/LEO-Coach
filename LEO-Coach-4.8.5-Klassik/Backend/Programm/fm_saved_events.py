"""Bounded read of retained v18 match entries from a local FM27 save.

Wire layout reference: fmcp27 docs/saved-match-passes.md. No live reader,
capture, game call or executable dependency. Reject incomplete or ambiguous joins.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import isfinite, dist
import struct

MARK=b"\x01\x12\x00\x00\x00"
HEAD=struct.Struct("<ffHI")
EVENT=struct.Struct("<BBBHBBBHBIH")
SHOT=struct.Struct("<I8sfIIB")
FOOT={0,1,5,6,8,9}
HEAD_TYPES={2,7,10}
CROSS={12:"Angekommen",13:"Abgefangen",14:"Geblockt",15:"Nicht angekommen",16:"Aus",17:"Unbekannt"}
SHOTS={1:"Tor",2:"Daneben",3:"Aluminium",4:"Gehalten",5:"Geblockt"}


def parse(blob,start):
    """Raise on structural drift. Only retain event endpoints, never invent a Z-axis."""
    pos=start
    def read(fmt):
        nonlocal pos
        fmt=fmt if isinstance(fmt,struct.Struct) else struct.Struct(fmt)
        ans=fmt.unpack_from(blob,pos);pos+=fmt.size
        return ans
    def skip(n):
        nonlocal pos
        if n<0 or pos+n>len(blob):raise ValueError("Blockgrenze")
        pos+=n
    def entries(limit):
        n,=read("<I")
        if n>limit:raise ValueError("Anzahl außerhalb Profil")
        return n
    if blob[pos:pos+len(MARK)]!=MARK:raise ValueError("Unbekannte Ereignisversion")
    skip(len(MARK))
    events={}
    count=entries(8192)
    if count<1:raise ValueError("Leere Ereignisliste")
    for _ in range(count):
        x,y,pad,n=read(HEAD)
        if pad or n>512 or not (abs(x)<1000 and abs(y)<1000):raise ValueError("Ungültiges Ereignis")
        endpoint=None
        if n:
            skip((n-1)*8);xx,yy=read("<ff")
            if abs(xx)<1000 and abs(yy)<1000:endpoint=(round(xx,4),round(yy,4))
        typ,slot,side,clock,linked,minute,second,flags,receiver,id,end_clock=read(EVENT)
        if side>1 or id in events:raise ValueError("Ereignis-ID oder Seite nicht eindeutig")
        events[id]=(typ,slot,side,clock,linked,minute,second,flags,receiver,(round(x,4),round(y,4)),endpoint,end_clock)
    shot_meta={}
    for side in range(2):
        for _ in range(entries(256)):
            id,zeros,xg,second_id,clock,subtype=read(SHOT)
            ev=events.get(id)
            if ev is None or id!=second_id or any(zeros) or not 0<=xg<=1 or id in shot_meta:
                raise ValueError("Schussvektor nicht eindeutig")
            if ev[3]!=clock or not ((ev[0] in SHOTS and ev[2]==side) or (ev[0]==49 and ev[2]!=side)):
                raise ValueError("Schuss nicht ans Ereignis gebunden")
            shot_meta[id]=(xg,subtype)
    w,h=read("<ff")
    if not (10<w<80 and 20<h<100):raise ValueError("Ungültige Geometrie")
    skip(12)
    for width in (4,11,4,4,11,4):skip(width*entries(4096))
    skip(1)
    paths = {}
    for _ in range(entries(128)):
        track, first = read("<BI")
        size = entries(60000)
        if track in paths:
            raise ValueError("Doppelte Pfad-ID")
        begin = pos
        skip(4 * size)
        paths[track] = {"first_clock": first, "count": size,
                        "xy_i16le": bytes(blob[begin:pos]).hex()}
    skip(entries(60000));skip(2)
    day,year,owner,owner_side=read("<HHiB")
    if not 1900<=year<=2200 or not 1<=day&511<=366 or owner_side not in (0,1) or owner<=0:
        raise ValueError("Ungültige Partieidentität")
    stamp=date(year,1,1)+timedelta(days=(day&511)-1)
    if stamp.year!=year:raise ValueError("Ungültiges Datum")
    return pos,stamp.isoformat(),owner,owner_side,(w,h),events,shot_meta,paths


ACTIONS={26:"Tackling gewonnen",27:"Tackling verloren",28:"Luftduell gewonnen",29:"Luftduell verloren",
         34:"Dribbling",37:"Ball festgehalten",38:"Ball abgewehrt",39:"Ball zur Seite gelenkt",
         52:"Ballgewinn",53:"Ballverlust"}
PASS={6:"Unbekannt",7:"Angekommen",8:"Abgefangen",9:"Geblockt",10:"Nicht angekommen",11:"Aus"}


def aggregate(parsed):
    _,day,owner,owner_side,(w,h),events,shot_meta,paths=parsed
    counters=[Counter(),Counter()]
    pairs=[[],[]]; passes=[[],[]]; attempts=[[],[]]; actions=[[],[]]
    timeline=sorted(events.items(),key=lambda t:(t[1][3],t[0]))
    from bisect import bisect_left,bisect_right
    clocks=[e[3] for _,e in timeline]
    # The FM display clock returns to 45:00 after first-half injury time.
    resets = [b[3] for (_, a), (_, b) in zip(timeline, timeline[1:])
              if a[5] >= 45 and b[5] == 45 and a[5:7] > b[5:7]]
    def shot_row(j,v):
        info=shot_meta.get(j)
        xtype=info[1] if info else None
        base = None
        if len(resets) == 1 and v[3] < resets[0] and v[5] >= 45:
            base = 45
        # Without a verified terminal period boundary a late clock is just
        # an elapsed minute; it may be regular stoppage or extra time.
        return {"added": v[5]+1-base if base else None, "period_end":base, "event":j,"minute":v[5]+1,"second":v[6],"result":SHOTS[v[0]],"clock":v[3],"actor":v[1],
                "body":"Kopf" if xtype in HEAD_TYPES else "Fuß" if xtype in FOOT else "Nicht belegt",
                "xg":round(info[0],6) if info else None}
    def next_shot(id,clock,linked,end,side,receiver,flags):
        if receiver==255 or end is None:return None
        anchor=clock+linked
        at_anchor=timeline[bisect_left(clocks,anchor):bisect_right(clocks,anchor)]
        if not any(j!=id and v[2]==side and v[1]==receiver and v[9]==end for j,v in at_anchor):
            return None
        for j,v in timeline[bisect_left(clocks,anchor):bisect_right(clocks,anchor+12)]:
            if j==id:continue
            if v[2]!=side or v[1]!=receiver or v[0] in (6,7,8,9,10,11,12,13,14,15,16,17,53):return None
            if v[0] not in SHOTS:continue
            if dist(v[9],end)>min(w,h)*.15:return None
            return shot_row(j,v)|{"assist_marked":bool(flags&0x004 and v[0]==1)}
        return None
    for id,e in timeline:
        typ,slot,side,clock,linked,minute,second,flags,receiver,origin,end,_=e
        a=counters[side]
        sign=1 if flags&0x100 else -1
        xy=lambda pt:[round(pt[0]*sign/w,4),round(pt[1]*sign/h,4)] if pt is not None else None
        if typ in SHOTS:
            a["shots"]+=1
            a["shots_on_target"]+=int(typ in (1,4))
            a["goals"]+=int(typ==1)
            if id in shot_meta:a["expected_goals"]+=shot_meta[id][0]
            else:a["xg_unknown"]+=1
            attempts[side].append(shot_row(id,e)|{"start":xy(origin),"on_target":typ in (1,4)})
        if typ==49:counters[1-side]["goals"]+=1
        if typ in ACTIONS:
            actions[side].append({"id":id,"minute":minute+1,"second":second,"start":xy(origin),
                                  "actor":slot,"type":ACTIONS[typ],"clock":clock})
        if typ not in CROSS and typ not in PASS:continue
        is_cross=typ in CROSS
        complete=typ in (7,12)
        counted=not bool(flags&8)
        if is_cross:
            a["crosses_attempted"]+=1
            a["crosses_completed"]+=int(complete)
        elif counted:
            a["passes_attempted"]+=1
            a["passes_completed"]+=int(complete)
        start=xy(origin)
        flank="Links" if start[0]<-.28 else "Rechts" if start[0]>.28 else "Zentral"
        depth="Grundlinie" if start[1]>=.78 else "Mittlere Höhe" if start[1]>=.45 else "Aus der Tiefe"
        follow=next_shot(id,clock,linked,end,side,receiver,flags) if complete and counted else None
        row={"id":id,"minute":minute+1,"second":second,"clock":clock,"start":start,"end":xy(end),
             "actor":slot,"receiver":receiver if complete and receiver!=255 else None,
             "flank":flank,"depth":depth,"height":None,"completed":complete,"counted":counted,
             "outcome":(CROSS if is_cross else PASS)[typ],"kind":"Flanke" if is_cross else "Pass",
             "restart":"Einwurf" if flags&8 else "Ecke" if flags&0x40 else "Freistoß" if flags&0x30 else "Offenes Spiel",
             "key_pass":bool(flags&2),"chance_marked":bool(flags&0x400),"assist_marked":bool(flags&4),"shot":follow}
        row["contact"] = None
        if end is not None and complete and receiver != 255:
            anchor = clock + linked
            contacts = [(j, q) for j, q in timeline[bisect_left(clocks,anchor):bisect_right(clocks,anchor)]
                        if j != id and q[9] == end]
            if {(q[2],q[1]) for j,q in contacts} == {(side,receiver)}:
                row["contact"] = {"actor":receiver, "clock":anchor,
                                  "events":[j for j,q in contacts]}
                direct = [shot_row(j,q) for j,q in contacts if q[0] in SHOTS]
                if len(direct)==1:
                    row["contact"]["shot"] = direct[0]
        (pairs if is_cross else passes)[side].append(row)
    for i in range(2):
        all_rows=pairs[i]+passes[i]
        # Neither an ambiguous common shot nor its xG can be credited twice.
        seen=Counter(r["shot"]["event"] for r in all_rows if r["shot"])
        for r in all_rows:
            if r["shot"] and seen[r["shot"]["event"]]!=1:r["shot"]=None
    supplies = {r["id"]:r for group in passes+pairs for r in group}
    goals = {r["event"]:r for group in attempts for r in group if r["result"]=="Tor"}
    for i, (eid, event) in enumerate(timeline):
        if eid not in goals:
            continue
        chain = []
        last = event
        for j in range(i-1, -1, -1):
            previous, q = timeline[j]
            if (q[0] not in (7,12) or q[2]!=event[2] or q[8]!=last[1]
                    or q[3]+q[4]>last[3] or q[3]>=last[3] or q[5:7]>last[5:7]):
                break
            chain.append(previous)
            last = q
            if supplies[previous]["restart"]!="Offenes Spiel":
                break
        goals[eid]["supply_ids"] = chain[::-1]
        goals[eid]["assist_marker"] = bool(chain and supplies[chain[0]]["assist_marked"])
    return {"paths":paths,"half_pitch":[w,h],"date":day,"owner":owner,"owner_side":owner_side,"counters":counters,"crosses":pairs,
            "passes":passes,"actions":actions,"shots":attempts}


def owner_id(game):
    index = 1 if game["own_side"] == "home" else 2
    if game.get("team_id") != game["key"][index] or game.get("team_slot") != 0:
        return None
    return game.get("club_unique_id")


def fitting(game,item):
    if game["date"] != item["date"] or owner_id(game) != item["owner"]:
        return False
    if item["owner_side"] != (0 if game["own_side"]=="home" else 1):
        return False
    own_index=0 if game["own_side"]=="home" else 1
    for side,(label,goals) in enumerate((("own","gf"),("other","ga")) if own_index==0 else (("other","ga"),("own","gf"))):
        a=game.get(label) or {};b=item["counters"][side]
        if any(a.get(k) is None or a[k]!=b[k] for k in ("shots","shots_on_target","crosses_attempted","crosses_completed")):
            return False
        if any(a.get(k) is None or a[k]!=b[k] for k in ("passes_attempted","passes_completed")):
            return False
        x=a.get("expected_goals")
        if b["xg_unknown"] or x is None or not isfinite(x) or abs(x-b["expected_goals"])>.011:
            return False
        if game[goals]!=b["goals"]:return False
    return True


def discover(blob,games):
    """Only keep a unique complete record reconciled on both sides."""
    candidate=defaultdict(list)
    for g in games:
        if g.get("own") and g.get("other"):
            candidate[(g["date"],owner_id(g))].append(g)
    out={};ambiguous=set();parsed_n=0
    pos=0
    while parsed_n<512 and (hit:=blob.find(MARK,pos))>=0:
        pos=hit+1
        try:raw=parse(blob,hit)
        except (ValueError,struct.error):continue
        pos=raw[0];parsed_n+=1
        pool=candidate.get((raw[1],raw[2]),())
        if not pool:continue
        item=aggregate(raw)
        compatible=[g for g in pool if fitting(g,item)]
        if len(compatible)!=1:continue
        g=compatible[0];key=tuple(g["key"])
        own=0 if g["own_side"]=="home" else 1
        match={source:{"own":item[source][own],"other":item[source][1-own]}
               for source in ("crosses","passes","actions","shots")}
        match["paths"] = item["paths"]
        match["half_pitch"] = item["half_pitch"]
        if key in out:ambiguous.add(key)
        else:out[key]=match
    if parsed_n == 512 and blob.find(MARK,pos) >= 0:
        return {}, parsed_n
    return {k:v for k,v in out.items() if k not in ambiguous},parsed_n


def roster_frames(fm, wanted):
    """Read only exact fixture frames. All six slot counts must close before linking."""
    import re
    from fmsave._save import find_layout, MatchReportLayout
    from fmsave.readers import team_match_stats as reader

    section = "match_stats_cfg"
    info = fm.info
    layout = find_layout(MatchReportLayout, section, info.section_schemas[section], info.build).layout
    frames = {}
    seen = set()
    with fm._context.section(section) as blob:
        budget = layout.maximum_expansion * len(blob) + layout.maximum_report_bytes
        for start, size in reader.index_entries(blob, layout, info.file_name):
            raw = reader._decompress(blob[start:start+size], layout)
            if raw is None:
                continue
            budget -= len(raw)
            if budget < 0:
                raise ValueError("Berichtsgröße außerhalb des Profils")
            h = reader._header(raw, layout)
            if h is None:
                continue
            key = (h.competition_id,h.home_team_id,h.away_team_id,str(h.kick_off.date()),str(h.kick_off.time()))
            if key not in wanted:
                continue
            if key in seen:
                frames.pop(key,None)
                continue
            seen.add(key)
            profile = next((v for prefix,v in layout.record_variants if raw.startswith(prefix)),layout)
            seed = re.compile(b"(?=" + re.escape(profile.anchor_run) + b")")
            # fmsave releases use either compiled lookahead or literal anchor bytes.
            import inspect
            if "seed_run" in inspect.signature(reader._squads).parameters:
                seed = profile.anchor_run
            squads = reader._squads(raw,profile,seed)
            if not squads or not squads.detailed:
                continue
            offsets = {name:offset for name,fmt,offset in profile.player_fields if fmt=="B"}
            fields = ("crosses_attempted","crosses_completed","shots","shots_on_target")
            if tuple(offsets.get(k) for k in fields)!=(-11,-10,-59,-58):
                continue
            def counters(anchors):
                if any(i<59 or i>=len(raw) for i in anchors):
                    raise ValueError("Ungültiger Kaderblock")
                return [tuple(raw[i+j] for j in (-14,-13,-11,-10,-59,-58)) for i in anchors]
            frames[key] = (counters(squads.home), counters(squads.away))
    return frames


def bind_players(game, match, frame):
    """Match bidirectionally unique history signatures, never names or lineup order."""
    bindings = {}
    for index, roster in enumerate(frame):
        side = "own" if index == (0 if game["own_side"]=="home" else 1) else "other"
        signatures = defaultdict(list)
        history = defaultdict(list)
        for player in game["players"]:
            if player["side"] == side and player.get("id"):
                history[player.get("passes_attempted"),player.get("passes_completed"),player.get("goals")].append(player)
        passes = match["passes"][side]
        crosses = match["crosses"][side]
        shots = match["shots"][side]
        if any(r["actor"] >= len(roster) for r in passes+crosses+shots):
            return {}
        for slot, expected in enumerate(roster):
            ps = [r for r in passes if r["actor"]==slot and r["counted"]]
            cs = [r for r in crosses if r["actor"]==slot]
            attempts = [r for r in shots if r["actor"]==slot]
            actual = (len(ps),sum(r["completed"] for r in ps),len(cs),sum(r["completed"] for r in cs),
                      len(attempts),sum(r["on_target"] for r in attempts))
            if actual != expected:
                return {}
            goals = sum(r["result"]=="Tor" for r in attempts)
            signatures[actual[0],actual[1],goals].append(slot)
        people = {}
        for signature, slots in signatures.items():
            candidates = history[signature]
            if len(slots)==len(candidates)==1 and any(signature):
                people[str(slots[0])] = candidates[0]
        bindings[side] = people
    if {p["id"] for p in bindings["own"].values()} & {p["id"] for p in bindings["other"].values()}:
        return {}
    return bindings


def reconcile_assists(match, bindings):
    for side in ("own","other"):
        supplies = {r["id"]:r for r in match["passes"][side]+match["crosses"][side]}
        goals = [r for r in match["shots"][side] if r["result"]=="Tor" and r["supply_ids"]]
        last = [supplies[g["supply_ids"][-1]] for g in goals]
        counts = Counter(r["actor"] for r in last)
        for goal,row in zip(goals,last):
            actor = row["actor"]
            player = bindings.get(side,{}).get(str(actor))
            if player and player.get("assists")==counts[actor] and row["key_pass"]:
                goal["reconciled_supply"] = actor

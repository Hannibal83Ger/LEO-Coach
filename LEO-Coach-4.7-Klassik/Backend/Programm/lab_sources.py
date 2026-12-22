"""Save-backed league membership and read-only recruitment rows."""
from collections import defaultdict
from contextlib import closing
from datetime import date
import hashlib
from pathlib import Path
import sys
import warnings

import recruit_plan as plan
import save_source as live
import scouting as s
import transfer_fees as fees
import gem_stats

def league_in(fm,team):
    """Match a unique credible long-form table to scheduled league games.

    Reject cups, historic tables and ties instead of guessing division names/tiers.
    The competition id is a save-local join, not a division number.
    """
    day=fm.info.game_date
    if not isinstance(day,date):return None
    tables=list(fm.league_tables())
    valid={}
    for t in tables:
        ids={r.team_id for r in t.rows if r.team_slot==0}
        if t.competition_id is not None and team in ids and len(ids)>=10:
            valid[(t.competition_id,frozenset(ids))]=t
    if not valid:return None
    seasons=defaultdict(set)
    upcoming=defaultdict(set)
    competitions={k[0] for k in valid}
    for f in fm.fixtures():
        if (f.competition_id not in competitions or f.date is None or f.season_start_year is None
                or team not in (f.home_team_id,f.away_team_id) or getattr(f,"round",None) is not None
                or not -270<=(f.date-day).days<=325):
            continue
        opponent=f.away_team_id if team==f.home_team_id else f.home_team_id
        seasons[(f.competition_id,f.season_start_year)].add(opponent)
        if f.date>=day and not f.played:upcoming[f.competition_id].add(f.season_start_year)
    found=[]
    for (cid,ids),t in valid.items():
        qualifying=[y for (c,y),others in seasons.items() if c==cid and len(ids&others)>=max(7,len(ids)*.65)]
        if len(qualifying)!=1:
            upcoming_seasons=upcoming[cid].intersection(qualifying)
            if len(upcoming_seasons)!=1:continue
            qualifying=list(upcoming_seasons)
        found.append({"id":cid,"teams":sorted(ids),"name":t.competition_name,"year":qualifying[0]})
    return found[0] if len(found)==1 else None

def rows(db,src,ids):
    result=[]
    ordered=sorted(set(ids))
    for k in range(0,len(ordered),400):
        args=ordered[k:k+400]
        result.extend(dict(p) for p in db.execute("select * from players where src=? and n in ("+
                      ",".join("?" for _ in args)+")",(src,*args)))
    return result

def analyze(root,src,path,team_id,team,teams,slots,budget,today,need_transfer=False,known_league=False,league=None):
    """Run on a worker; no Tk and no write-back to FM."""
    # No need to reread the same calendar on every drag or budget change.
    if path and not known_league:
        try:
            p=Path(path).resolve(strict=True)
            st=live.sig(p)
            identifier="fm27:"+hashlib.sha256((live.info_key(root,p)+str(st)).encode()).hexdigest()
            if identifier==src:
                vend=str(Path(__file__).with_name("vendor"))
                if vend not in sys.path:sys.path.insert(0,vend)
                import fmsave
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    with fmsave.open(p) as fm:league=league_in(fm,int(team_id))
                if live.sig(p)!=st:league=None
        except Exception:
            league=None
    with closing(s.open_db(root)) as db:
        own=rows(db,src,team["players"])
        other=league["teams"] if league else []
        ids={n for club in other if str(club)!=str(team_id) for n in teams.get(str(club),{}).get("players",[])}
        cohort=rows(db,src,ids)
        needs=plan.analyze(slots,own,cohort)
        if not need_transfer:return needs,league,[]
        db.executescript(fees.SCHEMA)
        signals={}
        for uid,raw in db.execute("select uid,doc from fee_signals where src=?",(src,)):
            val=[q for q in json_load(raw) if q.get("kind")=="clause" and q.get("amount",0)<=budget]
            if val:signals[uid]=val
        result=[]
        # Contracts flagged by clauses can enter even if their advertised value is higher.
        base={p["n"]:dict(p) for p in db.execute("select * from players where src=? and club<>? and value_high between 0 and ?",
                                              (src,team["club"],budget*2))}
        tags=list(signals)
        for i in range(0,len(tags),400):
            q=tags[i:i+400]
            for p in db.execute("select * from players where src=? and club<>? and tag in ("+",".join("?" for _ in q)+")",
                                (src,team["club"],*q)):
                base[p["n"]]=dict(p)
        db.executescript(gem_stats.SCHEMA)
        same_tags={str(p["tag"]):[] for p in base.values() if p["n"] in ids and p["tag"]}
        for p in base.values():
            if str(p["tag"]) in same_tags:same_tags[str(p["tag"])].append(p)
        tags=list(same_tags)
        for i in range(0,len(tags),400):
            q=tags[i:i+400]
            for tag,raw in db.execute("select uid,doc from gem_season where src=? and uid in ("+",".join("?" for _ in q)+")",
                                       (src,*q)):
                for p in same_tags[tag]:p["season"]=json_load(raw)
        for need in needs:
            required=sum(bool(need["slot"][ph]["role"]) for ph in plan.PHASES)
            result.append(plan.target_list(base.values(),need,budget,today,signals,ids) if required else [])
        return needs,league,result

def json_load(data):
    import json
    return json.loads(data)

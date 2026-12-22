"""LEO CPU data watch. Reads exact accepted FM file, writes only compact local projections.
No FM writes, copying or reader attachment. All aggregate statistics use explicit scope.
"""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from dataclasses import asdict
from hashlib import sha256
import math, json, os, sys, tempfile, time, warnings

SCHEMA="leo.club-catalog.v2"
STAT_FIELDS=("starts substitute_appearances minutes rated_appearances average_rating player_of_the_match goals assists expected_goals non_penalty_expected_goals expected_assists shots shots_on_target penalties_taken penalties_scored key_passes clear_cut_chances_created progressive_passes passes_attempted passes_completed crosses_attempted crosses_completed dribbles offsides distance_km high_intensity_sprints possession_won possession_lost blocks shots_blocked clearances interceptions aerial_challenges_attempted headers_won key_headers tackles_attempted tackles_completed key_tackles fouls_made fouls_against yellow_cards red_cards mistakes_leading_to_goal clean_sheets goals_allowed saves_held saves_parried saves_tipped shots_on_target_faced").split()
LABELS={"overall":"Verein gesamt","league":"Liga","cup":"Pokal","continental":"Kontinental","international":"Nationalmannschaft","non_competitive":"Sonstige Spiele","playoff":"Playoffs"}
def iso(v):return v.isoformat() if v is not None else None
def num(v):return v if type(v) in (float,int) and math.isfinite(v) else None
def coded(v):
    if v is None:return None
    return dict(raw=v.raw,label=dict(code=v.label.value,label=v.label.name))
def one(rows):
    a=list(rows)
    return a[0] if len(a)==1 else None
def attrmap(obj):
    return {k:v for k,v in asdict(obj).items() if type(v) is int and 1<=v<=20} if obj is not None else {}
def identity(doc,root=None):
    from wolke_store import career_key
    from manual_tactics import snapshot_id
    key=None
    if root is not None:
        watch=load(Path(root)/"save-shadows"/"watch.json")
        if watch and isinstance(watch.get("active"),str):
            anchor=Path(watch["active"])
            if anchor.is_absolute():
                key2=sha256(os.path.normcase(str(anchor.resolve())).encode("utf-8")).hexdigest()
                item=watch.get("careers",{}).get(key2[:24],{})
                if item.get("working") and Path(item["working"]).resolve()==Path(doc["source"]["file"]).resolve() and item.get("day")==doc["source"]["game_date"]:key=key2
    if not key:key=career_key(doc)
    if not key:raise ValueError("CAREER_MISSING")
    return dict(career_key=key, revision=snapshot_id(doc),date=doc["source"]["game_date"],build=doc["source"]["build"],club_uid=doc["team"]["club_uid"],team_id=doc["team"]["team_id"])
def digest(data):
    return sha256(json.dumps({k:v for k,v in data.items() if k!="integrity_sha256"},sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()

def crosscheck(root,data):
    """Independent local indexed values versus the accepted Save-derived roster."""
    from contextlib import closing
    import sqlite3
    from module_sync import committed
    from gem_intelligence import adjusted_attributes
    result=dict(players=0,attributes=0,scouting_conflicts=0,archive_checked=0,archive_conflicts=0)
    try:
        state=committed(root)
        if state:
            with closing(sqlite3.connect((Path(root)/"Scouting.sqlite").resolve().as_uri()+"?mode=ro",uri=True)) as db:
                db.row_factory=sqlite3.Row
                for uid,row in data["dossiers"].items():
                    matches=db.execute("select name,ca,pa,raw from players where src=? and tag=?",(state[0],uid)).fetchall()
                    if len(matches)!=1:result["scouting_conflicts"]+=1;continue
                    a=matches[0];result["players"]+=1
                    result["scouting_conflicts"]+=sum((a[k]!=row[v]) for k,v in (("name","name"),("ca","ability"),("pa","potential")))
                    attrs=adjusted_attributes(a["raw"])
                    for k,v in row["attrs"].items():
                        key=k.replace("_","")
                        if key in attrs:result["attributes"]+=1;result["scouting_conflicts"]+=int(attrs[key]!=v)
        else:result["scouting_state"]="unavailable"
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):result["scouting_state"]="unavailable"
    try:
        from source_plan341 import team_archive_context
        import post_match_archive as pm
        from mystic_stats import reports
        _,_,scope=team_archive_context(root)
        ref={(f["day"],f["competition_id"],f["team_id"],f["opponent_team_id"],f["home"]):(f["gf"],f["ga"]) for f in data["fixture_witness"] if f["played"]}
        with closing(pm.open_readonly(Path(root)/"LEO-Nachspiel.sqlite")) as db:
            branch=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
            if branch:
                for g in reports(db,branch[0]):
                    k=g.get("key")
                    if not k or g.get("date","")>data["date"]:continue
                    key=(g.get("date"),k[0],g.get("team_id"),g.get("opponent_id"),g.get("own_side")=="home")
                    if key not in ref:continue
                    result["archive_checked"]+=1;result["archive_conflicts"]+=int(ref[key]!=(g.get("gf"),g.get("ga")))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):result["archive_state"]="unavailable"
    return result

def current(root,data,doc=None):
    """Exact revision and career gate. Unknown legacy or older data never acts as current facts."""
    from source_plan341 import accepted
    try:
        doc=doc or accepted(root)
        ident=identity(doc,root)
        stat=Path(doc["source"]["file"]).stat()
        if tuple(doc["source"]["signature"])!=(stat.st_size,stat.st_mtime_ns):return False
        return isinstance(data,dict) and data.get("schema")==SCHEMA and all(data.get(k)==v for k,v in ident.items()) and data.get("integrity_sha256")==digest(data)
    except (OSError,ValueError,TypeError,KeyError):return False
def catalog(root,doc=None):
    from source_plan341 import accepted
    vendor=str(Path(__file__).with_name("vendor"))
    if vendor not in sys.path:sys.path.insert(0,vendor)
    import fmsave
    root=Path(root);doc=doc or accepted(root);ident=identity(doc,root);src=doc["source"]
    path=Path(src["file"]).resolve(strict=True)
    before=path.stat();mark=(before.st_size,before.st_mtime_ns)
    if tuple(src["signature"])!=mark:raise ValueError("ACCEPTED_SIGNATURE_CHANGED")
    cid,tid=ident["club_uid"],ident["team_id"]
    coverage={}
    def opt(label,read):
        try:
            val=read();coverage[label]="ok";return val
        except Exception as exc:
            coverage[label]="unavailable:"+type(exc).__name__;return None
    with warnings.catch_warnings(record=True) as notes:
        warnings.simplefilter("always")
        with fmsave.open(path) as fm:
            if str(fm.info.game_date)!=ident["date"] or str(fm.info.build)!=ident["build"]:raise ValueError("SAVE_DATE_BUILD_MISMATCH")
            managed=one(m for m in fm.managed_clubs() if m.club_uid==cid)
            if managed is None:raise ValueError("MANAGED_CLUB_NOT_UNIQUE")
            club=one(c for c in fm.clubs() if c.uid==cid)
            if club is None:raise ValueError("CLUB_NOT_UNIQUE")
            players=[p for p in fm.players() if p.club_uid==cid and p.team_slot==0 and p.team_id==tid and type(p.uid) is int and p.uid>0 and p.name]
            counts=Counter(p.uid for p in players)
            if not players or any(n!=1 for n in counts.values()):raise ValueError("ROSTER_UID_NOT_UNIQUE")
            uidmap={p.uid:p for p in players}
            raw=defaultdict(list)
            for x in fm.player_season_stats():
                if x.player_uid in uidmap and x.player_name==uidmap[x.player_uid].name:
                    raw[x.player_uid].append(x)
            def histories():
                out=defaultdict(list)
                for x in fm.player_season_history():
                    if x.player_uid in uidmap and x.player_name==uidmap[x.player_uid].name and getattr(x,"season_year",None) is not None:
                        if len(out[x.player_uid])<250:out[x.player_uid].append(x)
                return out
            history_raw=opt("player_season_history",histories) or {}
            roster=[];dossiers={}
            for p in players:
                con=p.contract
                if con and (con.club_uid!=cid or con.team_id!=tid):con=None
                scoped=defaultdict(list)
                for x in raw[p.uid]:
                    # Do not silently add league/cup/overall or national/youth rows.
                    if x.club_uid==cid and x.team_id==tid and x.team_slot==0:
                        scoped[x.kind.value].append(x)
                exact={k:v[0] for k,v in scoped.items() if len(v)==1}
                primary=exact.get("overall") # If unavailable, keep missing, never substitute league as overall.
                row=dict(uid=p.uid,name=p.name,positions=" / ".join(p.natural_positions),age=p.age,wage=con.wage if con else None,
                    end=iso(con.end) if con else None,market=p.transfer_value,suspensions=len(p.suspensions) if p.suspensions is not None else None)
                if primary:
                    row.update({k:num(getattr(primary,k,None)) for k in STAT_FIELDS})
                    row["rating"]=row.pop("average_rating")
                league=exact.get("league")
                if league:row["league_goals"]=league.goals;row["league_assists"]=league.assists;row["league_minutes"]=league.minutes;row["league_rating"]=league.average_rating
                roster.append(row)
                season=[]
                for k,x in exact.items():
                    if k.startswith("calendar_year"):continue
                    scope="national" if k=="international" else "club" if k in ("overall","league","cup","continental","playoff") else "friendly" if k=="non_competitive" else "unknown"
                    v={key:num(getattr(x,key,None)) for key in STAT_FIELDS}
                    v.update(kind=k,label=LABELS.get(k,k),team_scope=scope,club_name=None if scope=="national" else x.club_name,registered_club_name=x.club_name,player_uid=p.uid,team_uid=None if scope=="national" else tid,competition_uid=None,season_uid=None)
                    season.append(v)
                history=[]
                for x in sorted(history_raw.get(p.uid,[]),key=lambda q:q.season_year,reverse=True)[:25]:
                    k=x.kind.value
                    if k.startswith("calendar_year"):continue
                    scope="national" if k=="international" else "club" if k in ("overall","league","cup","continental","playoff") else "unknown"
                    if scope=="club" and not x.club_name:continue
                    h={key:num(getattr(x,key,None)) for key in STAT_FIELDS}
                    h.update(kind=k,label=LABELS.get(k,k),team_scope=scope,club_name=None if scope=="national" else x.club_name,registered_club_name=x.club_name,player_uid=p.uid,club_uid=None if scope=="national" else x.club_uid,team_uid=None if scope=="national" else x.team_id,team_slot=x.team_slot,season_year=x.season_year,competition_reference=getattr(x,"competition_reference",None),competition_uid=None,season_uid=None)
                    history.append(h)
                attrs=attrmap(p.attributes)
                dossiers[str(p.uid)]=dict(uid=p.uid,native_uid=p.unique_id,name=p.name,club=p.club_name,age=p.age,birth_date=iso(p.birth_date),height_cm=p.height_cm,positions=row["positions"],left_foot=p.left_foot,right_foot=p.right_foot,ability=p.ability.current,potential=p.ability.potential,wage=row["wage"],contract_end=row["end"],contract_start=iso(con.start) if con else None,market=p.transfer_value,squad_status=con.squad_status.label.name if con and con.squad_status else None,attrs=attrs,traits=[dict(code=t.raw,name=t.label.name) for t in p.traits],morale=p.raw_morale,suspensions=row["suspensions"],season=season,history=history,joined=iso(p.club_join_date),personality=attrmap(p.personality),day=ident["date"],build=ident["build"],revision=ident["revision"],reader="fmsave")
            coverage["players"]="ok";coverage["overall_scope"]=f"{sum('goals' in r for r in roster)}/{len(roster)}";coverage["league_scope"]=f"{sum('league_goals' in r for r in roster)}/{len(roster)}"
            # Every fixture uses exact team and club. Do not equate neutral with away.
            fixture_witness=[]
            def fixture_rows():
                result=[]
                for f in fm.fixtures():
                    home=f.home_team_id==tid and f.home_club_uid==cid
                    away=f.away_team_id==tid and f.away_club_uid==cid
                    if home==away or not f.date:continue
                    fixture_witness.append(dict(day=iso(f.date),competition_id=f.competition_id,season=f.season_start_year,team_id=tid,club_uid=cid,opponent_team_id=f.away_team_id if home else f.home_team_id,opponent_club_uid=f.away_club_uid if home else f.home_club_uid,opponent=f.away_club_name if home else f.home_club_name,home=home,neutral=f.is_neutral_venue,played=f.played,gf=f.home_goals if home else f.away_goals,ga=f.away_goals if home else f.home_goals))
                    if f.played or str(f.date)<ident["date"]:continue
                    result.append(dict(day=iso(f.date),name=f.away_club_name if home else f.home_club_name,competition=f.competition_name,competition_id=f.competition_id or 0,season=f.season_start_year,home=home,neutral=f.is_neutral_venue))
                unique=Counter((r["day"],r["competition_id"],r["name"]) for r in result)
                return sorted((r for r in result if unique[(r["day"],r["competition_id"],r["name"])]==1),key=lambda r:(r["day"],r["name"] or ""))
            future=opt("fixtures",fixture_rows) or []
            finance=opt("finance",lambda:[{**{k:num(getattr(f,k,None)) for k in ("balance","transfer_budget_remaining","wage_budget_weekly","wage_payroll_weekly","total_income","total_expenditure")},"month":iso(f.month)} for f in fm.finances() if f.club_uid==cid]) or []
            fa=opt("facility",lambda:one(f for f in fm.facilities() if f.club_uid==cid))
            facility={k:coded(getattr(fa,k,None)) for k in ("academy_coaching","corporate_facilities","youth_recruitment")} if fa else None
            if facility is not None:facility.update(training_facilities=fa.training_facilities,youth_facilities=fa.youth_facilities)
            ca=opt("captaincy",lambda:one(c for c in fm.captaincy() if c.club_uid==cid and c.team_id==tid))
            def named(uid):
                p=uidmap.get(uid)
                return dict(uid=uid,name=p.name) if p else None
            captain=named(ca.captain_uid) if ca else None;vice=named(ca.vice_captain_uid) if ca else None
            def table():
                matches=[dict(competition_id=t.competition_id,competition=t.competition_name,position=r.position,points=r.points,played=r.played) for t in fm.league_tables() for r in t.rows if r.team_id==tid and r.club_uid==cid and r.team_slot==0]
                return one(matches)
            league_table=opt("table",table)
            ages=[r["age"] for r in roster if r["age"] is not None]
            data=dict(schema=SCHEMA,**ident,manager=managed.manager_name,balance=managed.balance,players=roster,dossiers=dossiers,age=sum(ages)/len(ages) if ages else None,renown=club.reputation,finance=sorted(finance,key=lambda f:f["month"] or ""),future=future,fixture_witness=fixture_witness,facility=facility,historical_rank=club.last_league_position,league_table=league_table,captain=captain,vice=vice,minute_scope="Verein gesamt (eigene 1. Mannschaft); Liga getrennt. Keine Addition von Wettbewerben.",coverage=coverage,reader=getattr(fmsave,"__version__",None),warnings=len(notes),checked_at=datetime.now(timezone.utc).isoformat())
    after=path.stat()
    if mark!=(after.st_size,after.st_mtime_ns) or identity(accepted(root),root)!=ident:raise ValueError("SOURCE_CHANGED_WHILE_READING")
    data["crosscheck"]=crosscheck(root,data)
    data["integrity_sha256"]=digest(data)
    return data

def atomic(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".leo-datawatch-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(",",":"));f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def load(path):
    try:
        p=Path(path)
        if p.stat().st_size>8_000_000:return None
        return json.loads(p.read_bytes())
    except (OSError,ValueError):return None
def active(root,doc=None):
    a=load(Path(root)/"woelkchen-club.json")
    return a if current(root,a,doc) else None
def _refresh(root,output=None,force=False):
    """Check at API start/save completion; cheap exact-revision audit before any full extraction."""
    from source_plan341 import accepted
    root=Path(root).resolve(strict=True);output=Path(output or root).resolve(strict=True)
    doc=accepted(root);ident=identity(doc,root);target=output/"woelkchen-club.json"
    previous=load(target)
    if current(root,previous,doc) and not force:return dict(result="current",**ident,coverage=previous.get("coverage"),crosscheck=previous.get("crosscheck"))
    try:data=catalog(root,doc)
    except Exception as e:
        # Never publish partial data or expose stale facts. Keep original history untouched.
        result=dict(result="unavailable",error=type(e).__name__+":"+str(e),**ident)
        atomic(output/"datawatch-status.json",result);return result
    if not current(root,data):raise ValueError("RACE_BEFORE_PUBLISH")
    if previous is not None and not current(root,previous,doc):
        digest=sha256(json.dumps(previous,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:20]
        p=output/"DataWatch-Historie"/("club-"+digest+".json")
        if not p.exists():atomic(p,previous)
    atomic(target,data)
    result=dict(result="committed",**ident,coverage=data["coverage"],crosscheck=data.get("crosscheck"),rows=len(data["players"]),bytes=target.stat().st_size)
    atomic(output/"datawatch-status.json",result)
    return result

def age_status(save_day,live_day=None):
    """Live witness must be supplied by a trusted caller already bound to this career/team."""
    if live_day is None:return dict(live_day=None,save_age_game_days=None,age_status="LIVE_DATE_UNAVAILABLE")
    try:
        age=(date.fromisoformat(live_day)-date.fromisoformat(save_day)).days
        return dict(live_day=live_day,save_age_game_days=age if age>=0 else None,live_date_quality="TEST / COMMUNITY: club, team and roster identity cross-check; not a merged save",age_status=("SAVE_7_GAME_DAYS_OLD" if age>=7 else "SAVE_DATED" if age>=0 else "LIVE_DATE_CONFLICT"))
    except (ValueError,TypeError):return dict(live_day=None,save_age_game_days=None,age_status="LIVE_DATE_INVALID")

def refresh(root,output=None,force=False,live_day=None):
    """Single process across API/save-import. Windows OS lock releases after crash."""
    from contextlib import contextmanager
    import msvcrt
    root=Path(root).resolve(strict=True);output=Path(output or root).resolve(strict=True)
    with open(output/"datawatch.lock","a+b") as lock:
        lock.seek(0)
        if not lock.read(1):lock.write(b"0");lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return dict(result="busy")
        try:
            previous_status=load(output/"datawatch-status.json") or {}
            result=_refresh(root,output,force)
            deep_day=(live_day or result.get("date")) if result.get("result")=="committed" else previous_status.get("last_deep_check_game_day")
            result.update(age_status(result.get("date"),live_day),checked_at=datetime.now(timezone.utc).isoformat(),last_deep_check_game_day=deep_day)
            atomic(output/"datawatch-status.json",result)
            return result
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def refresh_if_due(root,live_day=None,min_retry_seconds=60):
    from source_plan341 import accepted
    root=Path(root)
    doc=accepted(root);ident=identity(doc,root)
    status=load(root/"datawatch-status.json")
    if status and status.get("revision")==ident["revision"] and status.get("result")=="unavailable":
        try:
            age=(datetime.now(timezone.utc)-datetime.fromisoformat(status["checked_at"])).total_seconds()
            if 0<=age<min_retry_seconds:return status
        except (ValueError,TypeError,KeyError):pass
    return refresh(root,live_day=live_day)

def live_day_scoped(root,pid,reader_dir):
    """Live date for freshness only; never use native UID as save join UID."""
    if not pid or not reader_dir:return None
    try:
        import sys,unicodedata
        directory=str(Path(reader_dir).resolve(strict=True))
        if directory not in sys.path:sys.path.insert(0,directory)
        import reader20
        data=active(root)
        if not data:return None
        def norm(x):return unicodedata.normalize("NFC",x or "").casefold().strip()
        rows=data.get("dossiers",{}).values()
        saved={(p.get("native_uid"),norm(p.get("name")),p.get("birth_date")) for p in rows if p.get("native_uid") and p.get("birth_date")}
        if not saved:return None
        with reader20.WindowsReader(pid) as mem:
            live=reader20.capture(mem,next(iter(data["dossiers"].values()))["club"],data["club_uid"])
        if (live["club"]["native_uid"],live["club"]["native_team_id"])!=(data["club_uid"],data["team_id"]):return None
        ids={(p.get("native_uid"),norm(p.get("name")),p.get("date_of_birth")) for p in live["players"] if p.get("native_uid") and p.get("date_of_birth")}
        # Allow a changed squad after transfer, but reject ambiguous sparse overlap.
        if len(saved & ids)<max(5,int(min(len(saved),len(ids))*.75)):return None
        return live.get("game_date")
    except Exception:
        return None

def start_watch(root,live_day_provider=None,period_seconds=60):
    """API startup, then monotonic periodic checks for changes even without a new import callback."""
    import threading
    stop=threading.Event()
    def work():
        first=True
        while not stop.is_set():
            try:
                live_day=live_day_provider() if live_day_provider else None
                status=load(Path(root)/"datawatch-status.json") or {}
                prior=status.get("last_deep_check_game_day")
                due=bool(live_day and prior and (date.fromisoformat(live_day)-date.fromisoformat(prior)).days>=7)
                res=refresh(root,force=first or due,live_day=live_day)
                if res.get("result")!="busy":first=False
            except Exception:
                # The exact-revision reader gate remains closed if validation fails.
                pass
            if stop.wait(max(15,period_seconds)):break
    t=threading.Thread(target=work,daemon=True,name="LEO CPU data watch");t.start()
    return stop

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",required=True);parser.add_argument("--output",required=True);parser.add_argument("--force",action="store_true")
    args=parser.parse_args();root=Path(args.root).resolve()
    sys.path[:0]=[str(root.parent/"Programm"),str(root.parent/"Programm"/"vendor")]
    res=refresh(root,args.output,args.force)
    print(json.dumps(res,ensure_ascii=True,allow_nan=False))
    return 0 if res["result"] in ("current","committed") else 1
if __name__=="__main__":raise SystemExit(main())
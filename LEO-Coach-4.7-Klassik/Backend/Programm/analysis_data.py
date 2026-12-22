"""Save analysis: pair-based team reports, exact player history joins, no imputed zeros."""
from contextlib import closing
from datetime import date
import hashlib,json,sys,warnings
from threading import Lock
from pathlib import Path
import scouting as s
import save_source as live
import tactics_advice as adv

GROUPS={
 "Abschluss":{"expected_goals":"xG","non_penalty_expected_goals":"xG ohne Elfmeter","shots":"Schüsse","shots_on_target":"Schüsse aufs Tor",
              "blocked_shots":"Geblockte Schüsse","shots_outside_box":"Distanzschüsse","clear_cut_chances":"Klare Chancen",
              "woodwork":"Aluminium","corners":"Ecken"},
 "Passspiel":{"passes_attempted":"Pässe versucht","passes_completed":"Pässe angekommen","final_third_passes":"Pässe ins letzte Drittel",
              "progressive_passes":"Progressive Pässe","crosses_attempted":"Flanken versucht","crosses_completed":"Flanken angekommen",
              "possession_percent":"Ballbesitz laut FM-Bericht (Passanteil)",
              "ball_distribution_percent":"Ballverteilung laut FM-Bericht"},
 "Verteidigung":{"tackles_attempted":"Tacklings versucht","tackles_completed":"Tacklings gewonnen",
                 "aerial_challenges_attempted":"Luftduelle","headers_won":"Kopfballduelle gewonnen","fouls_made":"Fouls",
                 "yellow_cards":"Gelb","red_cards":"Rot","offsides":"Abseits","distance_km":"Laufdistanz (km)"}
}
METRICS={k:v for m in GROUPS.values() for k,v in m.items()}
PLAYER={"minutes":"Minuten","goals":"Tore","assists":"Vorlagen","rating":"Bewertung",
        "passes_attempted":"Pässe versucht*","passes_completed":"Pässe angekommen*",
        "entered_at_minute":"Einwechslung (Minute)","left_at_minute":"Auswechslung (Minute)"}
SEASON={**{k:v for k,v in METRICS.items() if k not in ("possession_percent","final_third_passes","ball_distribution_percent","blocked_shots","clear_cut_chances","woodwork","corners")},**{k:v for k,v in PLAYER.items() if k not in ("rating","entered_at_minute","left_at_minute")},
        "expected_assists":"xA","key_passes":"Schlüsselpässe","dribbles":"Dribblings","interceptions":"Abgefangene Pässe",
        "possession_won":"Ballgewinne","possession_lost":"Ballverluste","pressures_attempted":"Druckaktionen versucht",
        "pressures_completed":"Druckaktionen gewonnen","high_intensity_sprints":"Sprints","clearances":"Klärungen"}
SEASON.update({
"passes_attempted":"Pässe versucht","passes_completed":"Pässe angekommen",
"starts":"Startelfeinsätze","substitute_appearances":"Einwechslungen","rated_appearances":"Bewertete Einsätze",
"average_rating":"Ø Note","player_of_the_match":"Spieler des Spiels","goals_outside_box":"Distanztreffer",
"free_kick_shots":"Freistoßschüsse","penalties_taken":"Elfmeter versucht","penalties_scored":"Elfmeter getroffen",
"open_play_key_passes":"Schlüsselpässe aus dem Spiel","clear_cut_chances_created":"Klare Chancen kreiert",
"open_play_crosses_attempted":"Flanken aus dem Spiel versucht","open_play_crosses_completed":"Flanken aus dem Spiel angekommen",
"high_intensity_sprints":"Sprints","key_headers":"Wichtige Kopfbälle","key_tackles":"Wichtige Tacklings",
"blocks":"Blocks","shots_blocked":"Schüsse geblockt","fouls_against":"Erhaltene Fouls",
"mistakes_leading_to_goal":"Fehler vor Gegentoren","clean_sheets":"Spiele ohne Gegentor","goals_allowed":"Gegentore",
"saves_held":"Bälle festgehalten","saves_parried":"Bälle abgewehrt","saves_tipped":"Bälle zur Seite gelenkt",
"shots_on_target_faced":"Schüsse aufs eigene Tor","expected_goals_prevented":"Verhinderte xG",
"minutes_since_last_goal":"Minuten seit letztem Tor"})
LIMIT=None  # archive all available completed fixtures
REV=7

MATCH_POSITIONS={
    "GOALKEEPER":"TW","DEFENDER_RIGHT":"RV","DEFENDER_LEFT":"LV","DEFENDER_CENTRE":"IV",
    "WING_BACK_RIGHT":"RS","WING_BACK_LEFT":"LS","DEFENSIVE_MIDFIELDER":"DM",
    "MIDFIELDER_RIGHT":"RM","MIDFIELDER_LEFT":"LM","MIDFIELDER_CENTRE":"ZM",
    "ATTACKING_MIDFIELDER_RIGHT":"RA","ATTACKING_MIDFIELDER_LEFT":"LA",
    "ATTACKING_MIDFIELDER_CENTRE":"OM","STRIKER_CENTRE":"ST",
}

def historical_position(row):
    position=getattr(row,"position",None)
    kind=MATCH_POSITIONS.get(getattr(getattr(position,"label",None),"name",""))
    if not kind:
        return {}
    raw=getattr(position,"raw",None)
    entered=getattr(row,"entered_at_minute",None)
    minutes=getattr(row,"minutes",None)
    return {"match_position":kind,"match_position_raw":raw,
            "match_starter":entered is None if type(minutes) is int and minutes>0 else None}

def measurements(row,labels):
    out={f:adv.numeric(getattr(row,f,None)) for f in labels}
    if "expected_goals_prevented" in labels:
        from math import isfinite
        v=getattr(row,"expected_goals_prevented",None)
        if type(v) in (float,int) and isfinite(v):out["expected_goals_prevented"]=v
    return out
def fixture_id(f):
    return (f.competition_id,f.home_team_id,f.away_team_id,str(f.date),str(getattr(f,"kick_off_time","") or ""))
def add_unique(dst,invalid,k,v):
    if k in dst:
        if dst[k]!=v:invalid.add(k)
    elif k not in invalid:dst[k]=v
def rate(n,d):
    return n/d if n is not None and d is not None and d>0 else None

def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():raise ValueError("Save-Analyse abgebrochen.")

def read(fm,own,*,cancel=None):
    _check_cancel(cancel)
    day=fm.info.game_date
    if not isinstance(day,date):raise ValueError("Spielstand ohne prüfbares Datum.")
    issues={}
    def grab(name):
        _check_cancel(cancel)
        try:
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                rows=list(getattr(fm,name)())
                issues[name]={"rows":len(rows),"warnings":len(w)}
                return rows
        except Exception as e:issues[name]={"error":type(e).__name__};return ()
    fixtures={};bad=set()
    native_ids = {}
    for club in grab("clubs"):
        native_ids.setdefault(club.uid, set()).add(club.unique_id)
    from collections import Counter
    owners = Counter(uid for ids in native_ids.values() for uid in ids)
    for f in grab("fixtures"):
        if not (f.played and f.date and f.date<=day and own in (f.home_team_id,f.away_team_id)
                and f.home_team_id!=f.away_team_id and f.home_goals is not None and f.away_goals is not None):continue
        side="home" if own==f.home_team_id else "away";other="away" if side=="home" else "home"
        own_team=f.home_team_id if side=="home" else f.away_team_id
        rival_team=f.away_team_id if side=="home" else f.home_team_id
        data={"key":fixture_id(f),"date":str(f.date),"competition":f.competition_name,"own_side":side,
              "opponent":getattr(f,other+"_club_name") or "Gegner unbekannt",
              "gf":getattr(f,side+"_goals"),"ga":getattr(f,other+"_goals"),"team_id":own_team,"opponent_id":rival_team}
        ids = native_ids.get(getattr(f,side+"_club_uid",None),set())
        data["team_slot"] = getattr(f,side+"_team_slot",None)
        if len(ids)==1:
            uid = next(iter(ids))
            if type(uid) is int and uid>0 and owners[uid]==1:
                data["club_unique_id"] = uid
        add_unique(fixtures,bad,data["key"],data)
    possible=len(fixtures)-len(bad)
    keys=sorted((k for k in fixtures if k not in bad),key=lambda k:(k[3],k[4],k[0]),reverse=True)[:LIMIT]
    games={k:fixtures[k] for k in keys};reports={};bad_reports=set()
    from collections import defaultdict
    bases=defaultdict(list)
    for k in fixtures:
        if k not in bad:bases[k[:4]].append(k)
    no_kick=0; report_rows=0
    for r in grab("team_match_stats"):
        key=fixture_id(r)
        if key not in games:
            candidates=bases.get(key[:4],())
            if len(candidates)==1 and (not key[4] or not candidates[0][4]) and candidates[0] in games:
                key=candidates[0];no_kick+=1
                games[key]["inexact_time"] = True
        if key in games and r.team_id in key[1:3]:
            values=measurements(r,METRICS)
            if any(v is not None for v in values.values()):
                add_unique(reports,bad_reports,(key,r.team_id),values)
                report_rows+=1
    issues["team_match_stats"].update(selected_rows=report_rows,conflicting=len(bad_reports),
                                    joined_without_time=no_kick)
    relation={}
    for k,g in games.items():
        for label in ("team_id","opponent_id"):
            r=(k,g[label]);g["own" if label=="team_id" else "other"]=reports.get(r) if r not in bad_reports else None
        g["players"]=[];relations=((g["opponent_id"],"own"),(g["team_id"],"other"))
        for opponent,side in relations:relation.setdefault((k[0],k[3],opponent),[]).append((k,side))
    hist={};bad=set()
    for r in grab("player_match_stats") if games else ():
        if not (r.has_stats and r.stats_in_range and r.player_uid and r.player_name and r.date):continue
        matched=relation.get((r.competition_id,str(r.date),r.opponent_team_id),())
        if len(matched)!=1:continue
        fixture,side=matched[0]
        add_unique(hist,bad,(fixture,side,r.player_uid),{"name":r.player_name,"id":r.player_uid,"side":side,
                   **measurements(r,PLAYER),**historical_position(r)})
    for (fixture,side,uid),r in hist.items():
        if (fixture,side,uid) not in bad:games[fixture]["players"].append(r)
    issues.setdefault("player_match_stats", {"rows":0,"warnings":0,"state":"unavailable_without_fixtures"}).update(selected_rows=sum(len(g["players"]) for g in games.values()),conflicting=len(bad))
    season={};bad=set()
    for r in grab("player_season_stats"):
        if r.team_id==own and r.kind=="league" and r.player_name and r.player_uid and r.minutes:
            add_unique(season,bad,r.player_uid,{"id":r.player_uid,"name":r.player_name,**measurements(r,SEASON)})
    season=[r for k,r in season.items() if k not in bad]
    issues["player_season_stats"].update(selected_rows=len(season),conflicting=len(bad))
    issues["fixtures"]["selected_rows"]=len(games)
    tables=[]
    fields=("position","played","won","drawn","lost","goals_for","goals_against","points")
    for group in grab("league_tables"):
        members=getattr(group,"rows",())
        if not any(row.team_id==own for row in members):continue
        if len(members)<2 or len({r.team_id for r in members})!=len(members):continue
        ref=group.competition_id
        names={g["competition"] for g in games.values() if g["key"][0]==ref and g["competition"]}
        label=getattr(group,"competition_name",None) or (next(iter(names)) if len(names)==1 else None)
        tables.append({"competition_id":ref,"name":label,"rows":[{"team_id":row.team_id,
                            "name":row.club_name or str(row.team_id),
                            **{k:getattr(row,k,None) for k in fields}} for row in members]})
    issues["league_tables"]["selected_rows"]=len(tables)
    if getattr(fm,"_context",None) is not None and str(fm.info.build).startswith("27."):
        from fmsave._errors import FmsaveError
        try:
            from fm_saved_events import discover, roster_frames, bind_players, reconcile_assists
            with fm._context.section("game_db") as raw:
                matched,records=discover(raw,[g for g in games.values() if not g.get("inexact_time")])
            issues["retained_cross_events"]={"rows":records,"selected_rows":len(matched),"warnings":0}
            frames = {}
            if matched:
                try:
                    frames = roster_frames(fm,matched)
                except (FmsaveError,ImportError,AttributeError,KeyError,IndexError,OSError,ValueError,TypeError) as exc:
                    issues["event_rosters"] = {"error":type(exc).__name__}
            for k,events in matched.items():
                people = bind_players(games[k],events,frames[k]) if k in frames else {}
                reconcile_assists(events,people)
                games[k]["event_players"] = people
                games[k]["event_paths"] = events["paths"]
                games[k]["half_pitch"] = events["half_pitch"]
                games[k]["retained_crosses"]=events["crosses"]
                games[k]["retained_events"]={f:events[f] for f in ("passes","shots","actions")}
        except (FmsaveError,AttributeError,KeyError,OSError,ValueError,TypeError) as exc:
            issues["retained_cross_events"]={"error":type(exc).__name__}
    return {"date":str(day),"build":str(fm.info.build),"games":[games[k] for k in keys],
            "season":season,"tables":tables,"coverage":issues,"fixture_count":possible}

SCHEMA="create table if not exists match_analysis (src text,team text,rev int,doc text,primary key(src,team,rev))"
def cache(db,src,team,rev=REV):
    db.execute(SCHEMA)
    row=db.execute("select doc from match_analysis where src=? and team=? and rev=?",(src,team,rev)).fetchone()
    return json.loads(row[0]) if row else None

_COLLECT_LOCK = Lock()

def collect(root,src,team,path,*,cancel=None):
    # The automatic API refresh and the manual button use the same local cache.
    while not _COLLECT_LOCK.acquire(timeout=.1):
        _check_cancel(cancel)
    try:
        _check_cancel(cancel)
        return _collect(root,src,team,path,cancel=cancel)
    finally:
        _COLLECT_LOCK.release()

def _collect(root,src,team,path,*,cancel=None):
    with closing(s.open_db(root)) as db:
        doc=cache(db,src,team)
        if doc is not None:return doc
        p=Path(path).resolve(strict=True);before=live.sig(p)
        if "fm27:"+hashlib.sha256((live.info_key(root,p)+str(before)).encode()).hexdigest()!=src:
            raise ValueError("Der Save hat sich geändert. Warte auf die Aktualisierung.")
        vend=str(Path(__file__).with_name("vendor"))
        if vend not in sys.path:sys.path.insert(0,vend)
        import fmsave
        with fmsave.open(p) as fm:doc=read(fm,int(team),cancel=cancel)
        _check_cancel(cancel)
        if before!=live.sig(p):raise ValueError("FM hat beim Lesen gespeichert. Bitte erneut versuchen.")
        with db:db.execute("insert or replace into match_analysis values (?,?,?,?)",(src,team,REV,json.dumps(doc,ensure_ascii=False,allow_nan=False)))
        return doc

def findings(game):
    own=game.get("own") or {};rival=game.get("other") or {};out=[]
    n,x,on=own.get("shots"),own.get("expected_goals"),own.get("shots_on_target")
    quality=rate(x,n)
    if quality is not None and quality<.06 and n>=10:
        extended=f", davon {on} aufs Tor" if on is not None else ""
        out.append(f"{n} Schüsse{extended}, aber nur {quality:.3f} xG je Schuss. Schusszahl und Zielgenauigkeit belegen keine guten Chancen.")
        if (outside:=own.get("shots_outside_box")) is not None:
            out.append(f"{outside}/{n} Abschlüsse von außerhalb. Mit der Schusskarte prüfen, ob dieser Anteil die Erklärung trägt.")
    ours,theirs=own.get("progressive_passes"),rival.get("progressive_passes")
    if ours is not None and theirs is not None and ours+theirs:
        out.append(f"Progressive Pässe {ours}:{theirs}. Das zeigt Unterschiede im Vorwärtskommen, nicht ohne Passkarte deren Startzonen.")
    return out or ["Dieser Einzelbericht belegt keinen klaren taktischen Auslöser. Vergleiche gleichartige Spiele und verfügbare Positionen."]


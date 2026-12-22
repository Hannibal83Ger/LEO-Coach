"""Read scouting season evidence from the exact selected local save, on demand."""
from pathlib import Path
from contextlib import closing
import json,sys,hashlib,threading,math
import scouting as s
import save_source as live

SCHEMA="""create table if not exists gem_season(src text,uid text,doc text,primary key(src,uid));
create table if not exists gem_stat_state(src text primary key,info text);
"""
def whole(x,limit):
    return int(x) if type(x)==int and 0<=x<=limit else None
REV=3
def measure(x,limit):
    return float(x) if type(x) in (float,int) and math.isfinite(x) and 0<=x<=limit else None
FLOAT=("expected_goals","non_penalty_expected_goals","expected_assists")
COUNTS=("shots","shots_on_target","goals_outside_box","key_passes","open_play_key_passes",
        "clear_cut_chances_created","progressive_passes","passes_attempted","passes_completed",
        "crosses_attempted","crosses_completed","open_play_crosses_completed","dribbles","offsides",
        "headers_won","aerial_challenges_attempted","tackles_completed","interceptions","possession_won",
        "possession_lost","mistakes_leading_to_goal","clearances","blocks","shots_on_target_faced")
def sample(r):
    # League only, first team only. Do not mix totals, cups, youth and calendar years.
    if r.kind!="league" or r.team_slot!=0 or not r.player_uid:return None
    m=whole(r.minutes,40000)
    if not m:return None
    saves=[whole(getattr(r,k,None),40000) for k in ("saves_held","saves_parried","saves_tipped")]
    return {
     "benchmark":"a-team-league-save-wide", "competition":"A-Team-Ligasaison · Save-Vergleich",
     "saves":sum(saves) if all(x is not None for x in saves) else None,
     **{k:measure(getattr(r,k,None),500) for k in FLOAT},
     **{k:whole(getattr(r,k,None),40000) for k in COUNTS},
     "minutes":m,"club":r.club_name or "",
     "goals":whole(r.goals,500),"assists":whole(r.assists,500),
     "penalties":whole(getattr(r,"penalties_scored",None),500),
     "pressures":whole(getattr(r,"pressures_attempted",None),20000),
     "pressures_completed":whole(getattr(r,"pressures_completed",None),20000),
    }
_READ_LOCK=threading.Lock()
def load(root,src,path,progress):
    with _READ_LOCK:return _load(root,src,path,progress)
def _load(root,src,path,progress):
    with closing(s.open_db(root)) as db:
        db.executescript(SCHEMA)
        state=db.execute("select info from gem_stat_state where src=?",(src,)).fetchone()
        if state and json.loads(state[0]).get("revision")==REV:return
        path=Path(path).resolve(strict=True)
        st=live.sig(path)
        exact="fm27:"+hashlib.sha256((live.info_key(root,path)+str(st)).encode()).hexdigest()
        if exact!=src:raise ValueError("Spielstand wurde inzwischen gespeichert. Scouting nach dem Aktualisieren erneut starten.")
        vend=str(Path(__file__).with_name("vendor"))
        if vend not in sys.path:sys.path.insert(0,vend)
        import fmsave
        progress("Lese belegte Saisonleistung aus der ausgewählten lokalen Kopie …")
        chosen={}
        with fmsave.open(path) as fm:
            for r in fm.player_season_stats():
                a=sample(r)
                if not a:continue
                k=str(r.player_uid)
                if k not in chosen or a["minutes"]>chosen[k]["minutes"]:chosen[k]=a
        if live.sig(path)!=st:raise ValueError("Spielstand hat sich beim Lesen geändert.")
        with db:
            db.execute("delete from gem_season where src=?",(src,))
            db.executemany("insert into gem_season values(?,?,?)",
                ((src,k,json.dumps(a,ensure_ascii=False)) for k,a in chosen.items()))
            info={"revision":REV,"rows":len(chosen),"press":sum(a["pressures"] is not None for a in chosen.values())}
            db.execute("insert or replace into gem_stat_state values(?,?)",(src,json.dumps(info)))

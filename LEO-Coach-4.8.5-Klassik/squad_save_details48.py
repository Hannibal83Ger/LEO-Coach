"""Extended squad data from the exact selected save, not live memory. Never writes."""
import json,sys,warnings,math
from pathlib import Path
from collections import Counter,defaultdict

def report(root):
 from source_plan341 import accepted
 from wolke_store import career_key
 from manual_tactics import snapshot_id
 import fmsave
 doc=accepted(root);source=doc['source'];team=doc['team'];path=Path(source['file']).resolve(strict=True)
 if not career_key(doc):raise ValueError('CAREER_MISSING')
 before=path.stat(); marker=(before.st_size,before.st_mtime_ns)
 if tuple(source['signature'])!=marker:raise ValueError('ACCEPTED_SIGNATURE_CHANGED')
 def number(v,lo,hi):return v if type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi else None
 def pct(v):return None if number(v,0,10000) is None else v/100
 with warnings.catch_warnings(record=True) as notes:
  warnings.simplefilter('always')
  with fmsave.open(path) as fm:
   if str(fm.info.game_date)!=source['game_date'] or str(fm.info.build)!=source['build']:raise ValueError('SAVE_DATE_BUILD_MISMATCH')
   players=[p for p in fm.players() if p.club_uid==team['club_uid'] and p.team_id==team['team_id'] and p.team_slot==0 and type(p.uid) is int and p.uid>0]
   counts=Counter(p.uid for p in players);players=[p for p in players if counts[p.uid]==1 and p.name]
   uids={p.uid for p in players}; rows=defaultdict(list)
   for s in fm.player_season_stats():
    if s.player_uid in uids and s.team_slot==0 and s.club_uid==team['club_uid'] and s.team_id==team['team_id'] and s.kind.value=='league':rows[s.player_uid].append(s)
   # Form from retained club matches only, not the player's national team or youth side.
   fixtures=Counter((f.date,f.competition_id,f.away_team_id if f.home_team_id==team['team_id'] else f.home_team_id) for f in fm.fixtures() if team['team_id'] in (f.home_team_id,f.away_team_id) and f.date and str(f.date)<=source['game_date'] and f.competition_id is not None)
   history=defaultdict(list)
   for m in fm.player_match_stats():
    if m.player_uid in uids and m.date and fixtures[(m.date,m.competition_id,m.opponent_team_id)]==1 and m.has_stats and (m.minutes or 0)>0 and number(m.rating,0.1,10) is not None:history[m.player_uid].append(m)
   out=[]
   for p in players:
    r=dict(uid=p.uid,name=p.name,native_uid=p.unique_id,birth_date=p.birth_date.isoformat() if p.birth_date else None,fitness=pct(p.raw_condition),sharpness=pct(p.raw_match_sharpness),morale=number(p.raw_morale,1,20))
    match=rows.get(p.uid,[])
    if len(match)==1 and match[0].player_name==p.name:
     s=match[0];r.update(starts=number(s.starts,0,100),subs=number(s.substitute_appearances,0,100),rating=number(s.average_rating,0,10),minutes=number(s.minutes,0,10000),goals=number(s.goals,0,200),assists=number(s.assists,0,200))
    held=history.get(p.uid,[]); unique=Counter((m.date,m.competition_id,m.opponent_team_id) for m in held)
    form=sorted([m for m in held if unique[(m.date,m.competition_id,m.opponent_team_id)]==1 and m.player_name==p.name],key=lambda m:m.date,reverse=True)[:5]
    if form:r.update(form=sum(m.rating for m in form)/len(form),form_count=len(form),form_end=form[0].date.isoformat())
    out.append(r)
 after=path.stat();now=accepted(root)
 if marker!=(after.st_size,after.st_mtime_ns) or snapshot_id(now)!=snapshot_id(doc) or career_key(now)!=career_key(doc):raise ValueError('SOURCE_CHANGED_WHILE_READING')
 return dict(career=career_key(doc),snapshot=snapshot_id(doc),day=source['game_date'],build=source['build'],rows=out,status='TEST / COMMUNITY: unbestätigte Save-Layout-Felder (Fitness, Schärfe, Moral)',reader=getattr(fmsave,'__version__',None),warnings=len(notes),scope='Erste Mannschaft, eigene Liga-Saison; Save-Stand, nicht Live')
if __name__=='__main__':
 try:
  root=Path(sys.argv[1]).absolute();sys.path[:0]=[str(root.parent/'Programm'),str(root.parent/'Programm'/'vendor')];result=report(root)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError) as e:result=dict(error='Erweiterte Save-Daten nicht eindeutig lesbar: '+type(e).__name__)
 print(json.dumps(result,ensure_ascii=False,allow_nan=False))

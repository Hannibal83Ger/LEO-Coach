# SQL-LEO: Mini selects one allowlisted read query; SQLite/CPU computes.
from pathlib import Path
import sys,json,sqlite3,time,argparse
from contextlib import closing
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from leo_decision_core import DecisionCore,CoreError
from leo_mini_runtime import local_mini
from leo_inference_qa import require_go
LAB=ROOT/'SQL-LEO-Labor';DB=LAB/'DataCenter.sqlite'
def active_database():
 pointer=LAB/'Active-DataCenter.json'
 if not pointer.is_file():return DB
 d=json.loads(pointer.read_text('utf8'));target=(LAB/d['file']).resolve()
 if target.parent!=LAB.resolve() or not target.name.startswith('DataCenter-Revision-') or hashlib.sha256(target.read_bytes()).hexdigest()!=d['sha256']:raise CoreError('SQL active revision pointer invalid.')
 return target
QUERIES={'Q01':'Quellenstatus Datum Liga und Abdeckung','Q02':'Kommende Spiele und Gegner','Q03':'Letzte Spiele eines konkreten kommenden Gegners','Q04':'Gegnerprofil Angriff Abwehr Chancen je Wettbewerb','Q05':'Eigenes Team und Gegnerprofile vergleichen','Q06':'Fehlende Spielberichte und Datenlücken','Q07':'Ligaweite Angriffs-/Defensivübersicht belegter Teams','Q08':'Sind Raum-/Laufwege und Umschaltbewegungen vorhanden?','Q09':'Unklar; weitere Daten oder Big LEO nötig'}
class DataCenter:
 def __init__(self):
  self.path=active_database()
  if not self.path.is_file():raise CoreError('SQL Data Center missing; import pending.')
  with closing(self.connect()) as c:
   self.source=dict(c.execute('select * from source where id=1').fetchone())
   self.upcoming_ids={x[0] for x in c.execute('select opponent_team_id from upcoming')}
  if not self.source.get('revision') or not self.source.get('date'):raise CoreError('SQL source identity missing.')
 def connect(self):
  c=sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on');c.execute('pragma trusted_schema=off');return c
 def rows(self,sql,params=()):
  with closing(self.connect()) as c:return [dict(x) for x in c.execute(sql,params)]
 def overview(self):
  s=self.source;counts=self.rows('select count(*) fixtures,sum(case when played=1 then 1 else 0 end) played from fixture')[0]
  reports=self.rows('select count(*) team_reports,count(distinct fixture_key) reported from team_report')[0]
  return {'status':'AVAILABLE','source':{k:s.get(k) for k in ('revision','date','career_key','build','club_uid','team_id','league_competition_id','league_season_year','league_status','source_state','source_sha256')},'counts':{**counts,**reports},'coverage':json.loads(s.get('coverage_json') or '{}'),'limit':'Retained fixture/team reports only. Missing data is not zero.'}
 def upcoming(self):
  return {'status':'AVAILABLE','source_date':self.source['date'],'matches':self.rows('''select u.rank,u.opponent_team_id,f.date,f.competition_id,f.season_year,f.home_name,f.away_name,f.home_team_id,f.away_team_id from upcoming u join fixture f on f.key=u.fixture_key order by u.rank limit 5'''),'limit':'As-of saved schedule; future fixtures may change.'}
 def _opponent(self,opponent):
  if type(opponent) is not int or opponent not in self.upcoming_ids:raise CoreError('Opponent must be bound to upcoming fixture.')
 def recent(self,team,limit=8):
  return self.rows('''select f.date,f.competition_id,f.season_year,f.home_name,f.away_name,case when f.home_team_id=? then f.home_goals else f.away_goals end goals_for,case when f.home_team_id=? then f.away_goals else f.home_goals end goals_against,a.expected_goals xg,b.expected_goals xga,a.shots,b.shots opposing_shots,a.shots_on_target,a.passes_attempted,a.passes_completed,a.crosses_attempted,a.crosses_completed,a.progressive_passes,a.possession_percent,case when a.team_id is not null and b.team_id is not null then 1 else 0 end paired_report
 from fixture f left join team_report a on a.fixture_key=f.key and a.team_id=? left join team_report b on b.fixture_key=f.key and b.team_id=case when f.home_team_id=? then f.away_team_id else f.home_team_id end
 where f.played=1 and f.date<=? and (f.home_team_id=? or f.away_team_id=?) order by f.date desc,f.kickoff desc limit ?''',(team,team,team,team,self.source['date'],team,team,limit))
 def profile(self,team,limit=8):
  rows=self.rows('''with r as(select f.competition_id,f.season_year,f.date,case when f.home_team_id=? then f.home_goals else f.away_goals end gf,case when f.home_team_id=? then f.away_goals else f.home_goals end ga,a.expected_goals xg,b.expected_goals xga,a.shots sh,b.shots sha,a.shots_on_target sot,a.passes_attempted pa,a.passes_completed pc,a.crosses_attempted ca,a.crosses_completed cc,a.final_third_passes ft,a.progressive_passes pp,a.possession_percent poss,case when a.team_id is not null and b.team_id is not null then 1 else 0 end paired
  from fixture f left join team_report a on a.fixture_key=f.key and a.team_id=? left join team_report b on b.fixture_key=f.key and b.team_id=case when f.home_team_id=? then f.away_team_id else f.home_team_id end where f.played=1 and f.date<=? and (f.home_team_id=? or f.away_team_id=?) order by f.date desc,f.kickoff desc limit ?)
  select competition_id,season_year,count(*) matches,count(gf) scores_known,sum(gf) goals_for,sum(ga) goals_against,sum(paired) paired_reports,count(xg) xg_rows,count(xga) xga_rows,round(avg(xg),3) xg_per_report,round(avg(xga),3) xga_per_report,round(avg(sh),2) shots,round(avg(sha),2) against_shots,round(avg(sot),2) shots_on_goal,
  case when sum(pa)>0 then round(100.0*sum(pc)/sum(pa),1) end pass_pct,case when sum(ca)>0 then round(100.0*sum(cc)/sum(ca),1) end cross_pct,round(avg(ft),2) final_third_passes,round(avg(pp),2) progressive_passes,round(avg(poss),2) possession_pct
  from r group by competition_id,season_year order by matches desc''',(team,team,team,team,self.source['date'],team,team,limit))
  return {'team_id':team,'source_date':self.source['date'],'window':'last at most 8 retained played fixtures, separate competition/season','groups':rows,'limit':'Descriptive per competition. Missing counts remain unknown; no causal claims.'}
 def league(self):
  comp=self.source.get('league_competition_id');year=self.source.get('league_season_year')
  if type(comp) is not int or type(year) is not int:return {'status':'OPEN','reason':'League mapping unresolved.'}
  params=(comp,year,self.source['date'])
  rows=self.rows('''with sides as(select key,home_team_id team_id,home_name team_name,home_goals gf,away_goals ga,away_team_id opponent from fixture where competition_id=? and season_year=? and played=1 and date<=? union all select key,away_team_id team_id,away_name team_name,away_goals gf,home_goals ga,home_team_id opponent from fixture where competition_id=? and season_year=? and played=1 and date<=?)
  select s.team_id,max(s.team_name) team_name,count(*) fixtures,count(s.gf) scored_rows,sum(s.gf) goals_for,sum(s.ga) goals_against,count(a.team_id) own_reports,count(b.team_id) opposing_reports,sum(case when a.team_id is not null and b.team_id is not null then 1 else 0 end) paired_reports,round(avg(a.expected_goals),3) xg_per_report,round(avg(b.expected_goals),3) xga_per_report,round(avg(a.shots),2) shots,round(avg(b.shots),2) shots_against,round(avg(a.final_third_passes),2) final_third_passes
  from sides s left join team_report a on a.fixture_key=s.key and a.team_id=s.team_id left join team_report b on b.fixture_key=s.key and b.team_id=s.opponent group by s.team_id order by fixtures desc,team_name limit 36''',params+params)
  return {'status':'AVAILABLE' if rows else 'OPEN','league_competition_id':comp,'season_year':year,'scope_status':self.source.get('league_status'),'teams':rows,'limit':'Calendar-derived scope only if unconfirmed; fixture-derived counts are not official standings.'}
 def execute(self,code,opponent=None):
  if code not in QUERIES:raise CoreError('Query not allowlisted.')
  if code=='Q01':return self.overview()
  if code=='Q02':return self.upcoming()
  if code in ('Q03','Q04','Q05'):
   if opponent is None:return {'status':'OPEN','reason':'Bind upcoming opponent first; no guessed UID.'}
   self._opponent(opponent)
   if code=='Q03':return {'status':'AVAILABLE','opponent_team_id':opponent,'rows':self.recent(opponent)}
   if code=='Q04':return {'status':'AVAILABLE','opponent':self.profile(opponent)}
   return {'status':'AVAILABLE','own':self.profile(self.source['team_id']),'opponent':self.profile(opponent),'limit':'Compare same competition only; different opponents and samples matter.'}
  if code=='Q06':return {'status':'AVAILABLE','rows':self.rows('''select f.competition_id,f.season_year,count(*) played,sum(case when a.team_id is not null and b.team_id is not null then 1 else 0 end) paired,sum(case when a.team_id is null or b.team_id is null then 1 else 0 end) incomplete from fixture f left join team_report a on a.fixture_key=f.key and a.team_id=f.home_team_id left join team_report b on b.fixture_key=f.key and b.team_id=f.away_team_id where f.played=1 group by f.competition_id,f.season_year order by played desc limit 25'''),'limit':'Retained report coverage only.'}
  if code=='Q07':return self.league()
  if code=='Q08':
   from leo_matchlens_compute import research_packet
   packet=research_packet(as_of=self.source['date'])
   return {'status':'OPEN','save_tracking':'OPEN: the aggregate SQL save has no tracking. Separate MatchLens archive observations only.','archive_evidence':packet,'limit':'No league-wide movement, transition or intentionality inference; exact archived matches only.'}
  return {'status':'OPEN','reason':'Route to Big LEO or ask for missing information.'}
 def data_packet(self,code,opponent=None):
  return {'schema':'leo.sql.data.packet.v1','revision':self.source['revision'],'date':self.source['date'],'source_state':self.source['source_state'],'query':code,'result':self.execute(code,opponent),'production_writes':False,'core_changed':False}
def mini_select(question,transport):
 if not isinstance(question,str) or not question.strip() or len(question.encode())>800:raise CoreError('Question size.')
 # Scope orientation narrows the candidate list but does not choose the result. Big can ask for any other tool.
 q=question.casefold();allowed=QUERIES
 if ('ligaweit' in q or 'gesamte liga' in q or 'mannschaften unserer liga' in q or 'alle mannschaften' in q) and not ('einzelgegner' in q or 'nächsten gegner' in q):allowed={k:QUERIES[k] for k in ('Q01','Q06','Q07','Q08','Q09')}
 body={'model':'leo-eigen-qa','messages':[{'role':'system','content':'SQL-LEO: Wähle nur die wichtigste lesende Abfrage. Keine Antwort zur Sache. '+json.dumps(allowed,ensure_ascii=False)},{'role':'user','content':question}],'grammar':'root ::= '+' | '.join(json.dumps(x) for x in allowed),'temperature':0.0,'seed':492,'max_tokens':10,'chat_template_kwargs':{'enable_thinking':False}}
 raw=transport(body)
 try:
  ch=raw['choices'][0];code=ch['message']['content'].strip()
  return code if ch.get('finish_reason')=='stop' and code in allowed else 'Q09'
 except (KeyError,IndexError,TypeError):return 'Q09'
def pilot(dc,transport):
 up=dc.upcoming()['matches'];opp=up[0]['opponent_team_id'] if up else None
 tasks=[('D01','Welcher Datenstand und wie vollständig ist die Datenquelle?','Q01',None),('D02','Wer kommt als nächstes und wann?','Q02',None),('D03','Zeige die letzten Spiele des nächsten Gegners einzeln.','Q03',opp),('D04','Welche Angriffsstärke und Abwehrwerte zeigt der nächste Gegner nach Wettbewerben?','Q04',opp),('D05','Vergleiche unseren Verein und nächsten Gegner anhand vergleichbarer Spielberichte.','Q05',opp),('D06','Für welche gespielten Begegnungen fehlen die beidseitigen Statistiken?','Q06',None),('D07','Welche Mannschaften unserer Liga erzeugen und erlauben mehr Chancen?','Q07',None),('D08','Sind genaue Laufwege und Positionsframes dieser anderen Mannschaften vorhanden?','Q08',None)]
 out=[]
 for cid,q,expected,bound in tasks:
  t=time.monotonic();choice=mini_select(q,transport);packet=dc.data_packet(choice,bound);out.append({'id':cid,'choice':choice,'expected':expected,'correct':choice==expected,'data_status':packet['result']['status'],'seconds':round(time.monotonic()-t,2)})
  time.sleep(2)
 return out
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--go',action='store_true');ap.add_argument('--pilot',action='store_true');ap.add_argument('--allow-during-game',action='store_true');ap.add_argument('--report-only',action='store_true');a=ap.parse_args()
 if not a.go and not a.report_only:
  print(json.dumps({'status':'NOT_STARTED_AWAITING_GO','db_exists':active_database().is_file(),'code_count':len(QUERIES),'max_ram_gib':6,'model_started':False}));return 0
 if a.go:require_go(a.go)
 dc=DataCenter();up=dc.upcoming()['matches'];pack={'schema':'leo.sql-leo.pilot.v1','core_version':DecisionCore().version,'source':dc.overview(),'upcoming':dc.upcoming(),'opponents':[dc.execute('Q05',x['opponent_team_id']) for x in up],'league':dc.league(),'data_gaps':dc.execute('Q06'),'model_started':False,'production_writes':False}
 if a.go and a.pilot:
  started=time.monotonic()
  try:
   with local_mini(True,allow_during_game=a.allow_during_game) as (trans,profile):pack['mini_route_test']=pilot(dc,trans);pack['profile']=profile;pack['model_started']=True
  except (RuntimeError,OSError) as exc:pack['mini_route_test']=[];pack['mini_status']='BLOCKED';pack['mini_reason']=str(exc)[:180]
  pack['seconds']=round(time.monotonic()-started,2);pack['mini_correct']=sum(x['correct'] for x in pack['mini_route_test']);pack['mini_total']=len(pack['mini_route_test'])
 path=LAB/('SQL-LEO-Data-Center-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
 with path.open('x',encoding='utf8') as f:json.dump(pack,f,ensure_ascii=False,indent=2,allow_nan=False)
 print(json.dumps({'output':path.name,'source':pack['source'],'upcoming':pack['upcoming'],'mini_correct':pack.get('mini_correct'),'mini_total':pack.get('mini_total'),'seconds':pack.get('seconds'),'profile':pack.get('profile'),'league_status':pack['league'].get('scope_status'),'league_teams':len(pack['league'].get('teams',[]))},ensure_ascii=False))
if __name__=='__main__':main()

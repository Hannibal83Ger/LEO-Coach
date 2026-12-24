"""Read-only WPF session bridge. No observe/ingest/seal/start/model action."""
import argparse,hashlib,json,math,os,re,sqlite3,subprocess,sys
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent.parent;STORE=PROJECT/'LEO-Eigenmodell-Labor'/'SessionArchiv-Labor';RUNTIME=HERE/'KI'/'SkynetRuntime';COORD=RUNTIME/'leo_session_coordinator.py'
SCHEMA='leo.session.ui.v1'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def fail(msg):raise ValueError(msg)
def read_scope(career):
 if not re.fullmatch('[a-f0-9]{64}',career):fail('Karriere im App-Puffer nicht bestätigt.')
 # The app's own committed Reader projection is authoritative, never old SQL.
 data=HERE/'Backend'/'Daten';status=data/'datawatch-status.json';profile=data/'verified-club.json'
 before=(sha(status),sha(profile));s=read(status);d=read(profile)
 keys=('career_key','revision','date','build','club_uid','team_id')
 raw=json.dumps({k:v for k,v in d.items() if k!='integrity_sha256'},ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode('utf8')
 check=s.get('crosscheck',{})
 if s.get('result')!='committed' or any(s.get(k)!=d.get(k) for k in keys) or d.get('integrity_sha256')!=hashlib.sha256(raw).hexdigest() or s.get('career_key')!=career or check.get('scouting_conflicts')!=0 or check.get('archive_conflicts')!=0 or type(s.get('club_uid')) is not int or type(s.get('team_id')) is not int or not re.fullmatch('[a-f0-9]{64}',str(s.get('revision'))):fail('App-Reader-Karriere / Revision nicht bestätigt.')
 if before!=(sha(status),sha(profile)):fail('Reader-Quelle wechselte während Abfrage.')
 freshness='BESTAETIGTER_SAVE_STAND_NICHT_LIVE'
 return {'career':career,'club':s['club_uid'],'team_id':s['team_id'],'date':s['date'],'revision':s['revision'],'freshness':freshness,'source_state':'APP_READER_COMMITTED','proof':'Arbeitsstand der App ist separat von Live-Session; keine alte SQL-Quelle als aktuell.'}
def coord(cmd,scope):
 if not COORD.is_file():return None
 # Only two allowlisted read operations; no writes/env authorization inherited.
 assert cmd in ('status','current');env=os.environ.copy();env.pop('LEO_SESSION_ARCHIVE_AUTHORIZED',None)
 cp=subprocess.run([sys.executable,'-B','-X','utf8',str(COORD),'--root',str(STORE),cmd,'--career',scope['career'],'--club',str(scope['club']),'--revision',scope['revision']],env=env,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=12,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if cp.returncode!=0:return None
 try:return json.loads(cp.stdout)
 except ValueError:return None
def same(x,s):return isinstance(x,dict) and x.get('career')==s['career'] and x.get('club')==s['club'] and re.fullmatch('[a-f0-9]{32}',x.get('id','')) is not None and x.get('state') in ('ACTIVE','SEALED','LEGACY')
def current_id(x,s):
 if not isinstance(x,dict):return None
 # Current coordinator may wrap session in `session` or `current`; no other implicit fallback.
 for r in (x.get('session'),x.get('current'),x):
  if same(r,s) and r['state']=='ACTIVE':return r['id']
 return None
def meta(s):return {k:s[k] for k in ('id','career','club','opened','closed','state')}
def combos(db,mid,side):
 if side not in ('home','away'):return [],[]
 people={int(x['player_id']):str(x['name']) for x in db.execute('select player_id,uid,name from player where match_id=? and side=? and player_id=uid and uid between 1 and 2147483647',(mid,side))}
 raw=[dict(x) for x in db.execute('select seq,tick,player_id,receiver_id,completion,raw_json from event where match_id=? and side=? and type in (7,12) order by tick,seq',(mid,side))]
 rows=[x for x in raw if x['player_id'] in people and x['receiver_id'] in people and x['player_id']!=x['receiver_id']]
 pairs=Counter();triples=Counter();at=defaultdict(list)
 for r in rows:
  ids=(r['player_id'],r['receiver_id']);pairs[tuple(sorted(ids))]+=1;at[(r['tick'],r['player_id'])].append(r)
 for r in rows:
  try:
   a=json.loads(r['raw_json']);targets=[]
   if not a.get('trajectory'):continue
   for q in at.get((r['completion'],r['receiver_id']),[]):
    if q['tick']<=r['tick'] or q['receiver_id'] in (r['player_id'],r['receiver_id']):continue
    b=json.loads(q['raw_json'])
    if len(b.get('xy',[]))==2 and math.dist(a['trajectory'][-1],b['xy'])<=.05:targets.append(q)
   if len(targets)==1:triples[(r['player_id'],r['receiver_id'],targets[0]['receiver_id'])]+=1
  except (ValueError,TypeError,KeyError):continue
 def result(c):return [{'ids':list(k),'names':[people[i] for i in k],'count':v} for k,v in sorted(c.items(),key=lambda z:(-z[1],z[0]))[:20]]
 return result(pairs),result(triples)
def out(s,ar,selected=None):
 h=[x for x in ar.history(s['career'],s['club']) if same(x,s)];status=coord('status',s);live=coord('current',s);cid=current_id(live,s)
 current=next((x for x in h if x['id']==cid and x['state']=='ACTIVE'),None)
 if current is None:cid=None
 result={'schema':SCHEMA,'status':'READY' if current else 'PENDING_CURRENT','message':'Aktuelle Sitzung bestätigt.' if current else 'Keine aktuell beobachtete Sitzung bestätigt; Altarchive sind nur explizit auswählbar.','scope':s,'current':meta(current) if current else None,'history':[meta(x) for x in h],'selected':None,'summary':None,'matches':[],'goals':[],'retained_goals':[],'retained_fixtures':[],'coordinator_status':str(status.get('status') or status.get('state') or 'STATUS_READ')[:160] if isinstance(status,dict) else 'NOT_READY'}
 if isinstance(status,dict):result['coordinator_reason']=str(status.get('observation',{}).get('reason') or '')[:250]
 entry=next((x for x in h if x['id']==selected),None) if selected else current
 if selected and entry is None:fail('Gewählte Sitzung gehört nicht zur bestätigten Karriere/Verein.')
 if entry is None:return result
 # No historical match is ever selected implicitly; explicit id is checked against career history.
 from leo_session_archive import connect
 summary=ar.summary(entry['id']);assert same(summary['session'],s) and summary['session']['id']==entry['id']
 with connect(ar.session_path(entry['id']),True) as db:
  ar._identity(db,entry)
  matches=[dict(r) for r in db.execute('select match_id,sha,day,home_uid,away_uid,home_name,away_name,home_goals,away_goals,frames,event_count,goal_coverage,stats from match order by day desc,match_id limit 100')]
  for mt in matches:
   side='home' if mt['home_uid']==s['club'] else 'away' if mt['away_uid']==s['club'] else None;mt['native_players']=[dict(x) for x in db.execute('select uid,name from player where match_id=? and side=? and player_id=uid and uid between 1 and 2147483647 order by name,uid',(mt['match_id'],side))] if side else [];raw=json.loads(mt.pop('stats'));mt['native_stats']=[{'label':k,'home':raw.get('home',{}).get(k),'away':raw.get('away',{}).get(k)} for k in ('xg','shots','shotsOnTarget','passes','passesCompleted','finalThirdPasses','progressivePasses','crosses','crossesCompleted','tacklesAttempted','tacklesWon','aerials','aerialsWon','corners','fouls','offsides','possessionTime') ];mt['duo_combos'],mt['trio_combos']=combos(db,mt['match_id'],side)
  retained=[dict(r) for r in db.execute('select source_sha,fixture,day,opponent,gf,ga,event_coverage from retained_fixture order by day desc,source_sha,fixture limit 100')]
 goals=ar.goals(entry['id']);visible={x['match_id'] for x in matches};goals=[{k:g.get(k) for k in ('match_id','day','home_name','away_name','goal_coverage','seq','tick','period','display_tick','side','name')} for g in goals if g['match_id'] in visible]
 retained_keys={(x['source_sha'],x['fixture']) for x in retained};retained_goals=[g for g in ar.retained_goals(entry['id']) if (g['source_sha'],g['fixture']) in retained_keys][:2000]
 timeline=[{k:g.get(k) for k in ('match_id','day','tick','side','display_tick','period','before_goals','after_goals','home_goals','away_goals','linked_seq','link_status','name')} for g in ar.score_timeline(entry['id']) if g['match_id'] in visible][:2000]
 # Confirm identity again after reads; if current moved, do not expose old match rows under current.
 if not selected and current_id(coord('current',s),s)!=entry['id']:fail('Aktuelle Sitzung wechselte während Abfrage. Bitte aktualisieren.')
 result.update(status='READY',selected=meta(entry),selection_mode='EXPLICIT_HISTORY' if selected else 'CURRENT_ONLY',summary={k:summary.get(k,0) for k in ('matches','frames','events','assets','integrity','retained_fixtures','retained_events')},matches=matches,goals=goals[:2000],retained_fixtures=retained,retained_goals=retained_goals,score_timeline=timeline,message='Historische Sitzung ausdrücklich gewählt.' if selected else 'Aktuelle Sitzung bestätigt.')
 return result

def fixture():
 c='a'*64;i='b'*32;j='c'*32;s={'career':c,'club':101,'team_id':201,'date':'2030-01-01','revision':'d'*64,'freshness':'ORIGINAL_SIGNATURE_EXACT','source_state':'EXACT_ORIGINAL_CAPTURE'};old={'id':i,'career':c,'club':101,'opened':'2030-01-01T11:00:00+00:00','closed':'2030-01-01T12:00:00+00:00','state':'LEGACY'};active={'id':j,'career':c,'club':101,'opened':'2030-01-01T14:00:00+00:00','closed':None,'state':'ACTIVE'}
 assert current_id(old,s) is None and current_id({'session':active},s)==j and current_id(dict(active,career='f'*64),s) is None
 return {'schema':SCHEMA,'status':'READY','message':'Fixture: current only','scope':s,'current':active,'history':[active,old],'selected':active,'selection_mode':'CURRENT_ONLY','summary':{'matches':1,'frames':120,'events':8,'integrity':'ok','assets':[]},'matches':[{'match_id':'fixture-1','day':'2030-01-01','home_name':'Test A','away_name':'Test B','home_goals':1,'away_goals':0,'frames':120,'event_count':8,'goal_coverage':'MATCHED_SCORE'}],'goals':[{'match_id':'fixture-1','day':'2030-01-01','side':'home','name':'Testspieler','period':1,'display_tick':100,'tick':200,'seq':8,'goal_coverage':'MATCHED_SCORE'}],'coordinator_status':'FIXTURE'}
def main():
 p=argparse.ArgumentParser();p.add_argument('--career');p.add_argument('--session');p.add_argument('--fixture',action='store_true');a=p.parse_args()
 if a.fixture:return fixture()
 if a.session and not re.fullmatch('[a-f0-9]{32}',a.session):fail('Ungültige Sitzungs-ID.')
 s=read_scope(a.career or '');sys.path.insert(0,str(RUNTIME));from leo_session_archive import Archive
 return out(s,Archive(STORE),a.session)
if __name__=='__main__':
 try:r=main()
 except Exception as e:r={'schema':SCHEMA,'status':'BLOCKED','message':str(e)[:250],'history':[],'matches':[],'goals':[]}
 print(json.dumps(r,ensure_ascii=True,allow_nan=False))

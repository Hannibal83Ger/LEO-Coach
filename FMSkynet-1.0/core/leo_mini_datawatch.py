
"""Mini-LEO DataWatch: read-only evidence checks; never refreshes or edits FM/app."""
import argparse,datetime as dt,hashlib,json,math,os,sqlite3,sys,time,uuid
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
sys.path.insert(0,str(ROOT))
from leo_sql_mini import DataCenter
import leo_matchlens_compute as lens
STATE=ROOT/'SQL-LEO-Labor'/'Mini-DataWatch-v1.json'
PROFILE=ROOT/'Current-Scope-LOCAL'
APP=PROJECT/'Leo 4.5 Beta'/'Programm'/'Backend'/'Daten'
QA=PROJECT/'Leo 4.9.2 QA'/'Programm'/'Backend'/'Programm'
FIELDS=('career_key','revision','date','build','club_uid','team_id')
def small_json(path,max_bytes=2_000_000):
 with path.open('rb') as f:raw=f.read(max_bytes+1)
 if len(raw)>max_bytes:raise ValueError('JSON limit')
 return json.loads(raw.decode('utf-8-sig'))
def digest(data):
 return hashlib.sha256(json.dumps({k:v for k,v in data.items() if k!='integrity_sha256'},sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def signature(p):
 s=p.stat();return [s.st_size,s.st_mtime_ns]
def atom(path,data):
 tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8');os.replace(tmp,path)
def add(rows,name,status,detail):
 rows.append({'check':name,'status':status,'evidence':detail})
def count(c,sql):
 return c.execute(sql).fetchone()[0]
def sql_checks(dc,rows):
 with closing(dc.connect()) as c:
  quick=[r[0] for r in c.execute('pragma quick_check')];fk=c.execute('pragma foreign_key_check').fetchmany(10)
  add(rows,'sql_integrity','PASS' if quick==['ok'] and not fk else 'ERROR',{'quick_check':quick==['ok'],'foreign_key_conflicts_sample':len(fk)})
  cases={
   'fixture_identity':'select count(*) from fixture where home_team_id=away_team_id or home_team_id<=0 or away_team_id<=0 or played not in (0,1)',
   'report_binding':'select count(*) from team_report t left join fixture f on t.fixture_key=f.key where f.key is null or f.played<>1 or t.is_home not in (0,1) or t.team_id<>case when t.is_home=1 then f.home_team_id else f.away_team_id end',
   'stat_bounds':'select count(*) from team_report where shots<0 or shots_on_target<0 or shots_on_target>shots or passes_completed>passes_attempted or crosses_completed>crosses_attempted or tackles_completed>tackles_attempted or expected_goals<0 or possession_percent<0 or possession_percent>100',
   'upcoming_binding':'select count(*) from upcoming u left join fixture f on u.fixture_key=f.key where f.key is null or f.played<>0 or u.opponent_team_id not in(f.home_team_id,f.away_team_id) or u.opponent_team_id=(select team_id from source where id=1) or f.date<(select date from source where id=1)'
  }
  for k,v in cases.items():
   n=count(c,v);add(rows,k,'PASS' if n==0 else 'REVIEW',{'violating_rows':n,'meaning':'Candidate data/logic mismatch; not proof of game bug.'})

def lens_checks(rows):
 if not lens.DB.is_file():add(rows,'lens_cache','OPEN','No verified Lens archive yet');return
 with closing(sqlite3.connect(lens.DB.resolve().as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
  c.execute('pragma query_only=on');quick=[x[0] for x in c.execute('pragma quick_check')]
  errors=[];valid=0
  for sha,method,raw in c.execute('select sha256,method,report from validation'):
   d=json.loads(raw)
   if method!=lens.VERSION or d.get('status')!='PASS' or d.get('source_sha256')!=sha or d.get('values_equal')!=d.get('frames',-1)*154:errors.append('validation_identity');continue
   ps=[json.loads(r[0]) for r in c.execute('select packet from match_geometry where sha256=? and method=?',(sha,method))]
   if any(x['frames']<=0 or x['player_samples']!=x['frames']*11 or x['movement_samples']>x['player_samples'] or x['carrier_samples']>x['frames'] for x in ps):errors.append('sample_bounds');continue
   if any(sum(x['frames'] for x in ps if x['side']==side)!=d['frames'] for side in ('home','away')):errors.append('frame_coverage');continue
   valid+=1
  add(rows,'lens_cache','PASS' if quick==['ok'] and not errors else 'ERROR',{'validated_archives':valid,'quick_check':quick==['ok'],'errors':errors[:10]})

def club_projection(path,label,rows,expected):
 a=path/'datawatch-status.json';b=path/'verified-club.json'
 if not a.is_file() or not b.is_file():add(rows,label,'OPEN','No published projection');return None
 sa,sb=signature(a),signature(b);status=small_json(a);catalog=small_json(b)
 if sa!=signature(a) or sb!=signature(b):add(rows,label,'PENDING','Projection changing; retry next check');return None
 # Different revisions may be transient during normal atomic publication. Flag for review only, not a bug.
 same=all(status.get(k)==catalog.get(k) for k in FIELDS)
 integrity=catalog.get('integrity_sha256')==digest(catalog)
 identity=all(status.get(k)==expected.get(k) for k in ('career_key','club_uid','team_id','build'))
 cross=status.get('crosscheck',{});conflicts={k:cross.get(k) for k in ('scouting_conflicts','archive_conflicts')}
 roster=catalog.get('players') or [];uids=[p.get('uid') for p in roster];valid=len(roster)>0 and len(uids)==len(set(uids)) and all(type(x) is int and x>0 for x in uids)
 result='PASS' if same and integrity and identity and valid and status.get('result')=='committed' and all(v==0 for v in conflicts.values()) else 'REVIEW'
 add(rows,label,result,{'snapshot_date':status.get('date'),'same_revision':same,'integrity':integrity,'identity_matches':identity,'unique_roster':valid,'crosscheck':conflicts,'publication_result':status.get('result'),'coverage_missing':sorted(k for k,v in status.get('coverage',{}).items() if str(v).startswith('unavailable')),'historical':status.get('date')!=expected.get('date')})
 return status.get('date') if identity else None

def save_candidates(dc,m,previous,seconds):
 path=Path(m['original_signature']['path']).resolve()
 if path.suffix.lower()!='.fm' or path.is_relative_to(ROOT):raise ValueError('Unexpected known save path')
 def capture():
  # Only metadata in the explicitly known FM save directory; no other career contents read.
  out={}
  for p in path.parent.glob('*.fm'):
   if p.is_file():
    key=hashlib.sha256(str(p.resolve()).casefold().encode()).hexdigest()[:16]
    out[key]={'signature':signature(p),'bound':p.resolve()==path,'quicksave_name':('quick' in p.stem.casefold() or 'auto' in p.stem.casefold())}
  return out
 a=capture();time.sleep(seconds);b=capture()
 bound=next((x for x in b.values() if x['bound']),None)
 if bound is None:return {'status':'OPEN','reason':'Known source not found','candidates':[]}
 prior=[dc.source.get('source_size'),dc.source.get('source_mtime_ns')]
 if bound['signature']==prior:current='MATCHED_SQL_SIGNATURE'
 else:
  key=next(k for k,v in b.items() if v['bound'])
  current='NEW_SAVE_NEEDS_IDENTITY_VALIDATION' if a.get(key)==b[key] else 'SAVE_CHANGING'
 other=[]
 for key,v in b.items():
  if v['bound'] or v['signature'][1]<=prior[1]:continue
  other.append({'candidate_id':key,'stable_metadata':a.get(key)==v,'quicksave_name':v['quicksave_name'],'signature':v['signature'],'status':'UNBOUND_SAVE_CANDIDATE'})
 return {'status':current,'bound_signature':bound['signature'],'sql_signature':prior,'candidates':other,'changed_since_last_check':previous is not None and previous.get('bound_signature')!=bound['signature'],'metadata_only':True,'identity_validation_required':current!='MATCHED_SQL_SIGNATURE'}

def app_api(rows,expected):
 # Never start server; only existing local read client, no tokens logged.
 sys.path.insert(1,str(QA));from leo_dev_client import DeveloperAPIClient,default_discovery
 p=default_discovery()
 if not p.is_file():add(rows,'app_api','OPEN','API not enabled or discovery absent; no claim of app failure');return
 try:
  client=DeveloperAPIClient(p,timeout=1.5)
  h=client.request('GET','/health');v=client.request('GET','/version')
  add(rows,'app_api','PASS' if isinstance(h,dict) and isinstance(v,dict) else 'REVIEW',{'health_json':isinstance(h,dict),'version_json':isinstance(v,dict)})
 except Exception as e:add(rows,'app_api','OPEN',{'reason':type(e).__name__,'meaning':'Unavailable/timed out, not a confirmed bug.'})


def incident_signature(out):
 relevant=[(r['check'],r['status'],r['evidence']) for r in out['checks'] if r['status'] in ('REVIEW','ERROR','PENDING')]
 return hashlib.sha256(json.dumps(relevant,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest() if relevant else None

def record_incident(out,previous,path):
 sig=incident_signature(out)
 out['incident_signature']=sig
 if sig and previous.get('incident_signature')!=sig:
  # bounded journal of observations, no credentials or paths and no automatic fix
  history=small_json(path,262144) if path.is_file() else []
  incident={'checked_utc':out['checked_utc'],'source_revision':out['source_revision'],'source_date':out['source_date'],'signature':sig,'observations':[r for r in out['checks'] if r['status'] in ('REVIEW','ERROR','PENDING')],'review_status':'UNREVIEWED'}
  history.append(incident);atom(path,history[-50:])

def audit(persist=False,seconds=2):
 begin=time.monotonic();dc=DataCenter();m=small_json(PROFILE/'manifest.json')
 latest=small_json(STATE) if STATE.is_file() else {}
 rows=[]
 for name,fn in [('sql_checks',lambda:sql_checks(dc,rows)),('lens_checks',lambda:lens_checks(rows)),('private_projection',lambda:club_projection(PROFILE/'Fakten','private_projection',rows,dc.source)),('app_projection',lambda:club_projection(APP,'app_projection',rows,dc.source)),('app_api',lambda:app_api(rows,dc.source))]:
  try:fn()
  except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:add(rows,name,'REVIEW',{'exception':type(e).__name__})
 saves=save_candidates(dc,m,latest.get('save_watch'),seconds)
 if saves['status']!='MATCHED_SQL_SIGNATURE':add(rows,'save_freshness','PENDING',saves['status'])
 else:add(rows,'save_freshness','PASS','Known original matches SQL capture metadata; no whole-file rehash')
 if saves.get('candidates'):add(rows,'new_save_candidates','PENDING',{'count':len(saves['candidates']),'identity_required':True})
 out={'schema':'leo.mini.datawatch.v1','checked_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'source_date':dc.source['date'],'source_revision':dc.source['revision'],'checks':rows,'save_watch':saves,'counts':{k:sum(r['status']==k for r in rows) for k in ('PASS','OPEN','PENDING','REVIEW','ERROR')},'elapsed_s':round(time.monotonic()-begin,3),'production_writes':False,'auto_repair':False,'gpu_used':False,'limits':'Metadata stability is not save validity. Current app/API unavailable is OPEN rather than error; historical snapshots never treated as current. Candidate contradictions require independent reproduction.'}
 if persist:
  record_incident(out,latest,STATE.with_name('Mini-DataWatch-Incidents-v1.json'));atom(STATE,out)
 return out
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--audit',action='store_true');ap.add_argument('--debounce',type=int,default=2);a=ap.parse_args()
 if not 1<=a.debounce<=10:raise ValueError('Bounded debounce')
 if a.audit and os.environ.get('LEO_DATAWATCH_AUTHORIZED')!='1':raise RuntimeError('Explicit DataWatch audit authorization required')
 print(json.dumps(audit(a.audit,a.debounce),ensure_ascii=False))
if __name__=='__main__':main()

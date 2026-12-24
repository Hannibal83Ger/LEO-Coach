
"""Mini-LEO's common lab supervisor. Two sources, one AMD, never simultaneous."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from leo_sql_mini import DataCenter
from leo_sql_research_queue import queue
import leo_matchlens_compute as lens
import leo_mini_datawatch as watch
q=lens.q
from leo_session_coordinator import Coordinator,NATIVE

def session_status(scope):
 return Coordinator().read('status',scope['career_key'],scope['club_uid'],scope.get('revision'))

def status():
 dc=DataCenter();_,d,_=queue(dc);files=lens.candidates();done=lens.done_hashes()
 qa=watch.small_json(watch.STATE) if watch.STATE.is_file() else {}
 return {'schema':'leo.mini.research.v2','datawatch':{'checked_utc':qa.get('checked_utc'),'counts':qa.get('counts'),'save_status':qa.get('save_watch',{}).get('status'),'same_sql_revision':qa.get('source_revision')==dc.source['revision']},'sql':{'revision':d['revision'],'as_of':dc.source['date'],'done':sum(j['status']!='PENDING' for j in d['jobs']),'total':len(d['jobs'])},'lens':{'catalogue':'verified 2028 development archive only','done':sum(r['sha256'] in done for r,p in files),'total':len(files)},'session_archive':session_status(dc.source),'single_amd':True,'shared_lock_busy':q.LOCK.exists(),'stop':q.STOP.exists(),'production_writes':False,'core_updates':False,'note':'Independent evidence sources. Exact archive match IDs and revisions; no name-based joins.'}

def ensure_ready(revision):
 s=status()
 if s['sql']['revision']!=revision:raise q.Blocked('SQL revision changed; no new work')
 if s['shared_lock_busy'] or s['stop'] or any(q.INFERENCE_PATTERN.fullmatch(n) for n in q.process_names()):raise q.Blocked('FM priority: competing workload or STOP')
 if q.available_ram() is None or q.available_ram()<7*q.GIB:raise q.Blocked('RAM reserve')
 return s

def run_child(script,args,envflag):
 env=dict(os.environ);env[envflag]='1'
 # Worker itself owns and verifies its lease, hardware guards and child exit.
 # Never terminate a worker by arbitrary supervisor timeout.
 cp=subprocess.run([sys.executable,'-u','-B','-X','utf8',str(ROOT/script),*args],env=env,creationflags=q.FLAGS,text=True,encoding='utf8',errors='replace',stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if cp.returncode!=0:raise q.Blocked('Worker stopped: '+(cp.stderr or cp.stdout)[-1200:])
 try:return json.loads(cp.stdout.strip().splitlines()[-1])
 except (IndexError,ValueError) as exc:raise q.Blocked('Worker result not verified') from exc

def step(revision,sql_jobs,lens_jobs,pause):
 # Existing two wake schedules retain their fixed scope. This is a separate manual common entry,
 # never called automatically until those existing runs finish or are deliberately replaced.
 s=ensure_ready(revision);out=[]
 qa=watch.audit(True,2);out.append({'worker':'DATAWATCH','result':qa})
 if qa['counts']['ERROR']:raise q.Blocked('DataWatch integrity fault; no GPU work')
 if sql_jobs and s['sql']['done']<s['sql']['total']:
  n=min(sql_jobs,s['sql']['total']-s['sql']['done'])
  r=run_child('leo_sql_research_queue.py',['--go','--allow-during-game','--jobs',str(n),'--pause',str(pause)],'LEO_BIG_AUTHORIZED')
  if r.get('revision')!=revision or r.get('jobs_done')!=s['sql']['done']+n or r.get('profile',{}).get('device')!='amd':raise q.Blocked('SQL output identity or count mismatch')
  out.append({'worker':'SQL','result':r});time.sleep(pause)
 for i in range(lens_jobs):
  s=ensure_ready(revision)
  if s['lens']['done']>=s['lens']['total']:break
  r=run_child('leo_matchlens_compute.py',['--go','--next'],'LEO_MATCHLENS_AUTHORIZED')
  if r.get('report',{}).get('status')!='PASS':raise q.Blocked('Lens parity not verified')
  out.append({'worker':'LENS','result':r})
  if i+1<lens_jobs:time.sleep(pause)
 return {'status':status(),'workers':out}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--go',action='store_true');ap.add_argument('--startup',action='store_true');ap.add_argument('--session-observe',action='store_true');ap.add_argument('--session-scope',type=Path);ap.add_argument('--session-witness',type=Path);ap.add_argument('--capture-root',type=Path,default=NATIVE);ap.add_argument('--backlog-limit',type=int,default=4);ap.add_argument('--qa-only',action='store_true');ap.add_argument('--scene-match');ap.add_argument('--scene-goal',type=int);ap.add_argument('--scene-export',action='store_true');ap.add_argument('--scene-units',action='store_true');ap.add_argument('--revision');ap.add_argument('--sql-jobs',type=int,default=1);ap.add_argument('--lens-jobs',type=int,default=1);ap.add_argument('--pause',type=int,default=15);a=ap.parse_args()
 if a.startup:
  from leo_session_service import session_status as host_status,pulse
  result=pulse('startup',a.session_witness,None,a.capture_root,a.backlog_limit,archive_assets=True) if os.environ.get('LEO_SESSION_ARCHIVE_AUTHORIZED')=='1' else host_status()
  print(json.dumps(result,ensure_ascii=False));return
 if a.session_observe:
  if os.environ.get('LEO_SESSION_ARCHIVE_AUTHORIZED')!='1':raise q.Blocked('Explicit session archive authorization required')
  from leo_session_service import pulse
  print(json.dumps(pulse('pulse',a.session_witness,None,a.capture_root,a.backlog_limit,scope_path=a.session_scope),ensure_ascii=False));return
 if a.scene_match:
  import leo_scene_lab as scenes
  if a.scene_export:
   if os.environ.get('LEO_SCENE_AUTHORIZED')!='1' or a.scene_goal is None:raise q.Blocked('Explicit scene export authorization and exact goal sequence required')
   data=scenes.load_scene(a.scene_match,a.scene_goal);p=scenes.export(data)
   if a.scene_units:
    import leo_scene_units as units
    packet=units.prepare(p);dest=p.with_name(p.stem+'-units.html');tmp=dest.with_suffix('.tmp');tmp.write_text(units.render(packet),encoding='utf8');os.replace(tmp,dest);p=dest
   print(json.dumps({'status':'PASS','scene':p.name,'metrics':data['metrics']},ensure_ascii=False));return
  print(json.dumps(scenes.list_goals(a.scene_match),ensure_ascii=False));return
 if a.qa_only:
  if os.environ.get('LEO_DATAWATCH_AUTHORIZED')!='1':raise q.Blocked('DataWatch authorization required')
  print(json.dumps(watch.audit(True,2),ensure_ascii=False));return
 if not a.go:print(json.dumps(status(),ensure_ascii=False));return
 if os.environ.get('LEO_MINI_RESEARCH_AUTHORIZED')!='1' or not a.revision:raise q.Blocked('Explicit GO and immutable SQL revision required')
 if not 0<=a.sql_jobs<=3 or not 0<=a.lens_jobs<=3 or not 12<=a.pause<=30 or a.sql_jobs+a.lens_jobs<1:raise ValueError('Bounded work only')
 print(json.dumps(step(a.revision,a.sql_jobs,a.lens_jobs,a.pause),ensure_ascii=False))
if __name__=='__main__':main()

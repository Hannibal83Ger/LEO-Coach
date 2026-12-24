# Bounded background research queue, league-first. CPU evidence, Mini triage only.
from pathlib import Path
import sys,json,time,argparse,os,uuid,statistics
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from leo_sql_mini import DataCenter,LAB
from leo_mini_runtime import local_mini
from leo_inference_qa import require_go
from leo_decision_core import DecisionCore
CODES={'ATTACK':'chance creation or conversion investigation','DEFENCE':'conceded chances and defensive structure investigation','BOTH':'attack-defence interaction/transition; verify raw coverage','OBSERVE':'no sufficient notable deviation, collect more','DATA':'coverage or reference inadequate; request information'}
def league_packet(dc):
 data=dc.league()
 if data['status']!='AVAILABLE':return data
 teams=data['teams'];eligible=[t for t in teams if t.get('paired_reports',0)>=3 and t.get('xg_per_report') is not None and t.get('xga_per_report') is not None]
 # Contextual weighted mean from like-for-like league-candidate reports.
 def weighted(field):
  n=sum(x['paired_reports'] for x in eligible)
  return round(sum(x[field]*x['paired_reports'] for x in eligible)/n,3) if n else None
 return {**data,'reference':{'eligible_teams':len(eligible),'xg_for':weighted('xg_per_report'),'xga':weighted('xga_per_report')}}
def queue(dc):
 x=league_packet(dc);rev=dc.source['revision'];path=LAB/('Research-Queue-'+rev[:16]+'.json')
 if path.is_file():
  d=json.loads(path.read_text('utf8'))
  if d['revision']!=rev:raise ValueError('Queue revision mismatch')
  return path,d,x
 teams=x.get('teams',[]);up=[z['opponent_team_id'] for z in dc.upcoming()['matches']];team_ids={z['team_id'] for z in teams};order=[i for i in up if i in team_ids]
 order+=([dc.source['team_id']] if dc.source['team_id'] in team_ids and dc.source['team_id'] not in order else [])
 order += [z['team_id'] for z in teams if z['team_id'] not in order]
 return path,{'schema':'leo.sql.research.queue.v1','revision':rev,'source_date':dc.source['date'],'scope_status':x.get('scope_status'),'jobs':[{'team_id':i,'status':'PENDING'} for i in order],'results':[],'automatic_core_change':False},x
def atomic(path,obj):
 tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8');os.replace(tmp,path)
def triage(packet,transport):
 if packet['team']['paired_reports']<3 or packet['reference']['eligible_teams']<5 or packet['team']['xg_per_report'] is None or packet['team']['xga_per_report'] is None:return 'DATA'
 body={'model':'leo-eigen-qa','messages':[{'role':'system','content':'LEO: Wähle genau einen Untersuchungsbereich für diesen Liga-Beleg. Angriff, Abwehr, Wechselwirkung, weiter beobachten oder Daten fehlen. Keine Ursache behaupten; keine Zahlen erfinden. '+json.dumps(CODES)},{'role':'user','content':json.dumps(packet,ensure_ascii=False)}],'grammar':'root ::= '+' | '.join(json.dumps(x) for x in CODES),'max_tokens':10,'temperature':0.0,'seed':492,'chat_template_kwargs':{'enable_thinking':False}}
 raw=transport(body)
 try:
  ch=raw['choices'][0];v=ch['message']['content'].strip();return v if ch.get('finish_reason')=='stop' and v in CODES else 'DATA'
 except (KeyError,IndexError,TypeError):return 'DATA'
def run_batch(dc,transport,limit=3,pause=12):
 path,d,l=queue(dc);rows={t['team_id']:t for t in l.get('teams',[])}
 if not path.is_file():atomic(path,d)
 new=[]
 for job in [z for z in d['jobs'] if z['status']=='PENDING'][:limit]:
  t=rows.get(job['team_id'])
  if t is None:continue
  # Only aggregate team/league packet; no raw tracking from unrelated games.
  mini={k:t[k] for k in ('team_id','team_name','fixtures','goals_for','goals_against','paired_reports','xg_per_report','xga_per_report','shots','shots_against','final_third_passes')}
  packet={'source_date':dc.source['date'],'scope_status':l['scope_status'],'team':mini,'reference':l['reference'],'limit':'Aggregate retained reports; no direct tracking or causal claim.'}
  t0=time.monotonic();choice=triage(packet,transport)
  item={'team_id':job['team_id'],'attention':choice,'purpose':CODES[choice],'packet':packet,'seconds':round(time.monotonic()-t0,2),'status':'PENDING_HUMAN_REVIEW','core_changed':False}
  d['results'].append(item);job['status']='DONE_REVIEW_PENDING';atomic(path,d);new.append(item)
  if len(new)<limit:time.sleep(pause)
 return {'revision':d['revision'],'as_of':d['source_date'],'jobs_total':len(d['jobs']),'jobs_done':sum(j['status']!='PENDING' for j in d['jobs']),'batch':new,'queue_file':path.name,'no_core_promotion':True}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--go',action='store_true');ap.add_argument('--jobs',type=int,default=3);ap.add_argument('--pause',type=int,default=12);ap.add_argument('--allow-during-game',action='store_true');a=ap.parse_args()
 dc=DataCenter()
 if not a.go:
  p,d,_=queue(dc);print(json.dumps({'status':'PREVIEW_ONLY','revision':d['revision'],'date':d['source_date'],'jobs':len(d['jobs']),'model_started':False}));return 0
 require_go(a.go)
 if not 1<=a.jobs<=4 or not 10<=a.pause<=30:raise ValueError('Small batch / pause guard.')
 with local_mini(True,allow_during_game=a.allow_during_game) as (trans,profile):out=run_batch(dc,trans,a.jobs,a.pause)
 out['profile']=profile;print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':main()

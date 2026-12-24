"""LEO-FM/1 to verified frozen CPU fact projection. Local, no live or writes.
Historical rates refer to exact raw year, raw competition reference, own team.
Actual role and competition database ID are unknown; current attributes are separate.
"""
from pathlib import Path
from hashlib import sha256
import json, math, sys
from leo_fm_language_qa import Binding, compile_plan, METRICS
ROOT=Path(__file__).resolve().parent
ATTR={"ANT":"anticipation","DEC":"decisions","PAC":"pace","FIN":"finishing","CON":"concentration","STA":"stamina","VIS":"vision","TEC":"technique","COM":"composure"}
COUNT={"G":"goals","MIN":"minutes","XG":"expected_goals"}
RATE={"G90":"goals","A90":"assists","XG90":"expected_goals","XA90":"expected_assists","OFF90":"offsides"}
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
def digest(x):return sha256(canonical({k:v for k,v in x.items() if k!="integrity_sha256"})).hexdigest()
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def valid_int(x,lo,hi):return type(x) is int and lo<=x<=hi
def nonnegative(x):return finite(x) and x>=0
def miss(reason,context):return {"status":"OFFEN","value":None,"reason":reason,"context":context}
def exact(v,context,source,**extra):return {"status":"BELEGT","value":v,"context":context,"source":source,**extra}
def calc(v,context,source,**extra):return {"status":"BERECHNET","value":v,"context":context,"source":source,**extra}
class Session:
 def __init__(self,profile_root=None,mode='baseline',holdout_keys=()):
  base=ROOT if profile_root is None else Path(profile_root).resolve()
  if base!=ROOT and (base.parent!=ROOT or not base.name.startswith('Current-Scope-')):raise ValueError('PROFILE_SCOPE')
  if mode not in ('baseline','current') or (mode=='current')!=(base!=ROOT):raise ValueError('PROFILE_MODE')
  self.mode=mode;self.root=base/'Fakten';self.manifest=json.loads((base/'manifest.json').read_text('utf8'));self.ledger={}
  if mode=='current' and self.manifest.get('status')!='VERIFIED_READ_ONLY_CURRENT':raise ValueError('CURRENT_PROFILE_NOT_VERIFIED')
  self.holdout_keys={tuple(k) for k in holdout_keys}
  self._verify_files()
  self.doc=json.loads((self.root/'verified-club.json').read_text('utf8'))
  self.state=json.loads((self.root/'datawatch-status.json').read_text('utf8'))
  j=self.doc; s=self.state
  identity=('career_key','revision','date','build','club_uid','team_id')
  if s.get('result')!='committed' or j.get('integrity_sha256')!=digest(j) or any(j.get(k)!=s.get(k) for k in identity):raise ValueError("FROZEN_SCOPE_MISMATCH")
  self.scope='S1';self.revision=j['revision'];self.day=j['date'];self.players={};self.matches={}
  if mode=='current' and self.manifest.get('source_date')!=self.day:raise ValueError('CURRENT_PROFILE_DATE_MISMATCH')
  self.types={'T1':'TEAM'};self.by_uid={}
  if not isinstance(j.get('players'),list) or not isinstance(j.get('dossiers'),dict):raise ValueError("MISSING_PROFILES")
  for i,row in enumerate(j['players'],1):
   uid=row["uid"];a=f'P{i}';p=j['dossiers'].get(str(uid))
   if uid in self.by_uid or not p or p.get('uid')!=uid or p.get('name')!=row.get('name') or p.get('revision')!=self.revision or p.get('day')!=self.day or p.get('club')!=row.get('club',p.get('club')):raise ValueError("PLAYER_SCOPE_MISMATCH")
   self.by_uid[uid]=a;self.players[a]=p;self.types[a]='PLAYER'
  fs=[f for f in j.get('fixture_witness',[]) if f.get('played') is True and f.get('club_uid')==j['club_uid'] and f.get('team_id')==j['team_id'] and isinstance(f.get('day'),str) and f['day']<=self.day]
  keys=set()
  for i,f in enumerate(sorted(fs,key=lambda x:(x['day'],x.get('competition_id') or -1,x.get('opponent_team_id') or -1)),1):
   if mode=='current' and (f['day'],f.get('team_id'),f.get('opponent_team_id'),f.get('competition_id')) in self.holdout_keys:continue
   key=(f['day'],f.get('competition_id'),f.get('opponent_team_id'),f.get('home'))
   if key in keys:raise ValueError("AMBIGUOUS_MATCH_SCOPE")
   keys.add(key);a=f'M{i}';self.matches[a]=f;self.types[a]='MATCH'
  self.epoch={"career":j["career_key"],"revision":self.revision,"snapshot_day":self.day,"club_uid":j['club_uid'],"team_id":j['team_id'],"build":j['build']}
  self.hist={"window":"historical league, retained raw season year 2027","raw_season_year":2027,"raw_competition_reference":17,"kind":"league","team_scope":"club","team_slot":0} if mode=='baseline' else {'window':'current save league season rows at snapshot','kind':'league','team_scope':'club','team_uid':j['team_id'],'season_uid':None,'competition_uid':None,'scope_limit':'native season/competition ID may be unavailable; not historical or national team'}
 @property
 def binding(self):
  return Binding(self.scope,self.revision,self.types,self.ledger,demo=False)
 def _verify_files(self):
  for name in ('verified-club.json','datawatch-status.json'):
   b=(self.root/name).read_bytes()
   if sha256(b).hexdigest()!=self.manifest['files'][name]:raise ValueError("FROZEN_FILE_CHANGED")
 def catalog(self,include_matches=False):
  out={"scope":self.scope,"revision":self.revision,"date":self.day,"source":"frozen accepted QA projection; historical baseline" if self.mode=="baseline" else "verified read-only current save projection; pinned for this investigation","time_window":dict(self.hist),"profile_window":self.day,"players":[{"alias":a,"name":p["name"],"positions":p.get('positions')} for a,p in self.players.items()],"team":{"alias":"T1","name":"own first team","note":"aggregate metrics not available from this projection"},"metrics":{k:{"entity_types":v[0],"unit":v[1]} for k,v in METRICS.items()},"profile_map":{**ATTR,"CA":"current ability","PA":"potential ability","PRO":"professionalism"},"evidence_ids":list(self.ledger)}
  if include_matches:out["matches"]=[{"alias":a,"date":m['day'],"opponent":m['opponent'],"home":m.get("home")} for a,m in self.matches.items()]
  return out
 def _history(self,p):
  j=self.doc
  if self.mode=='current':
   rows=[r for r in p.get('season',[]) if r.get('player_uid')==p['uid'] and r.get('team_uid')==j['team_id'] and r.get('kind')=='league' and r.get('team_scope')=='club' and r.get('club_name')==p.get('club') and r.get('registered_club_name')==p.get('club')]
   return rows[0] if len(rows)==1 else None
  rows=[r for r in p.get('history',[]) if r.get('player_uid')==p['uid'] and r.get('club_uid')==j['club_uid'] and r.get('team_uid')==j['team_id'] and r.get('kind')=='league' and r.get('team_scope')=='club' and r.get('team_slot')==0 and r.get('season_year')==2027 and r.get('competition_reference')==17]
  return rows[0] if len(rows)==1 else None
 def value(self,a,m):
  unit=METRICS[m][1]
  pctx={**self.epoch,"window":"profile at confirmed snapshot","unit":unit,"metric":m}
  hctx={**self.epoch,**self.hist,"unit":unit,"metric":m}
  if a in self.players:
   p=self.players[a]
   if m in ATTR or m in ("CA","PA","PRO"):
    v=(p.get('attrs') or {}).get(ATTR[m]) if m in ATTR else ((p.get('personality') or {}).get('professionalism') if m=='PRO' else p.get('ability' if m=='CA' else 'potential'))
    if not valid_int(v,1,200 if m in ('CA','PA') else 20):return miss("Attribut/CA/PA nicht als gültiger Einzelwert vorhanden.",pctx)
    return exact(v,pctx,"confirmed dossier")
   h=self._history(p)
   if not h:return miss("Keine eindeutige eigene Ligazeile im definierten historischen Rohzeitraum.",hctx)
   src="confirmed dossier historic league row (raw year/ref; no native competition ID)" if self.mode=="baseline" else "confirmed current dossier league row (current save snapshot; native competition/season ID not assumed)"
   n=h.get("minutes")
   if m in COUNT:
    v=h.get(COUNT[m])
    return exact(v,hctx,src,minutes=n) if nonnegative(v) else miss("Wert nicht vorhanden.",hctx)
   if m in RATE:
    v=h.get(RATE[m])
    if not nonnegative(v) or not nonnegative(n) or n<=0:return miss("Roher Zähler oder positive Einsatzminuten fehlen.",hctx)
    return calc(v*90/n,hctx,src,numerator=v,denominator=n,formula="numerator * 90 / minutes")
   if m=='CROSSP':
    v=h.get('crosses_completed');n=h.get('crosses_attempted')
    if not nonnegative(v) or not nonnegative(n) or n<=0 or v>n:return miss("Keine belegten Flankenversuche/Erfolge.",hctx)
    return calc(v*100/n,hctx,src,numerator=v,denominator=n,formula="completed * 100 / attempts")
   if m=='RATING':
    v=h.get('average_rating');nr=h.get('rated_appearances')
    return exact(v,hctx,src,rated_appearances=nr) if finite(v) and 0<v<=10 and nonnegative(nr) and nr>0 else miss("Keine belegte Durchschnittsnote mit benoteten Einsätzen.",hctx)
   return miss("Metrik noch nicht an diese Quelle angebunden.",hctx)
  if a in self.matches:
   f=self.matches[a];ctx={**self.epoch,"window":"played match","match_day":f["day"],"competition_id":f.get('competition_id'),"opponent":f.get('opponent'),"unit":unit,"metric":m}
   if m=='DATE':return exact(f['day'],ctx,"fixture witness")
   if m in ('HOME_G','AWAY_G') and type(f.get('home')) is bool:
    field='gf' if ((m=='HOME_G')==f['home']) else 'ga';v=f.get(field)
    return exact(v,ctx,"fixture witness",own_home=f['home']) if valid_int(v,0,100) else miss("Torwert nicht vorhanden.",ctx)
   return miss("Keine xG-Ereignisquelle für dieses Spiel in dieser Projektion.",ctx)
  return miss("Aggregierter Teamwert nicht ausreichend belegt; keine Summe unvollständiger Kaderdaten.",hctx)
 def _record(self,subjects,result):
  if len(self.ledger)>=999:raise ValueError("LEDGER_LIMIT")
  k="R"+str(len(self.ledger)+1)
  self.ledger[k]={"scope":self.scope,"revision":self.revision,"status":result["status"],"subjects":list(subjects),"result":result}
  return k
 def run(self,command):
  self._verify_files()
  plan=compile_plan(command,self.binding)
  flags={"model_started":False,"adapter_connected":True,"production_writes":False,"data_read":False,"dispatch_executed":False,"publishable":False,"evidence_ids":[]}
  if not plan['ok']:return {**plan,**flags}
  action=plan['action'];q=plan['params']
  if action=='READ_METRIC':
   result=self.value(q['alias'],q['metric']);ref=self._record([q['alias']],result)
   return {**plan,**flags,"status":result['status'],"result":result,"evidence_ids":[ref],"data_read":True,"dispatch_executed":True}
  if action=='COMPARE_METRIC':
   l=self.value(q['left'],q['metric']);r=self.value(q['right'],q['metric'])
   sctx=l['context']; both=l['status']!='OFFEN' and r['status']!='OFFEN'
   # Separate matches may compare same metric as event outcomes; never conflate dates.
   same=sctx==r['context'] or (q['entity_type']=='MATCH' and sctx.get('unit')==r['context'].get('unit') and sctx.get('competition_id')==r['context'].get('competition_id') and sctx.get('competition_id') is not None)
   result={"status":"BERECHNET" if both and same and finite(l['value']) and finite(r['value']) else "OFFEN","left":l,"right":r,"value":l['value']-r['value'] if both and same and finite(l['value']) and finite(r['value']) else None,"meaning":"left minus right","same_definition_and_scope":same}
   ref=self._record([q['left'],q['right']],result)
   return {**plan,**flags,"status":result['status'],"result":result,"evidence_ids":[ref],"data_read":True,"dispatch_executed":True}
  if action=='HYPOTHESIS_PROPOSAL':
   return {**plan,**flags,"status":"PENDING_HUMAN_SEMANTIC_REVIEW","result":{"topic":q['topic'],"direction":q['direction'],"countercheck_required":True,"recommendation":None},"evidence_ids":q['evidence_ids']}
  if action=='PERK_INVESTIGATION_PLAN':
   return {**plan,**flags,"status":"PLAN_ONLY","result":{"measurements":q['candidate_measurements'],"availability":"Event-level opportunities not available in frozen club projection; no effect established.","recommendation":None}}
  return {**plan,**flags,"status":"ABSTAINED","result":{"recommendation":None,"reason":q.get('reason')}}
if __name__=="__main__":
 s=Session()
 if len(sys.argv)>1: print(json.dumps(s.run(sys.argv[1]),ensure_ascii=False))
 else: print(json.dumps(s.catalog(),ensure_ascii=False))

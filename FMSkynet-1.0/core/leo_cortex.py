"""Mini-LEO executive control. Model proposes routing, host validates.
No free-text output, no tool execution, no recommendation publication or writes."""
from leo_decision_core import DecisionCore,CoreError
import json,re,time
VALID_SOURCE={'CURRENT_VERIFIED','QA_BASELINE_PINNED','STALE','MISSING','UNKNOWN'}
def _raw_choice(raw):
 try:
  choice=raw['choices'][0];msg=choice['message']
  if choice.get('finish_reason')!='stop' or msg.get('tool_calls') or not isinstance(msg.get('content'),str):raise ValueError()
  val=msg['content'].strip()
  if len(val)>120:raise ValueError()
  return val
 except (KeyError,IndexError,TypeError,ValueError):raise CoreError('Mini output invalid or incomplete.')
def _grammar(name,values):return name+' ::= '+' | '.join(json.dumps(x) for x in values)
class MiniCortex:
 def __init__(self):self.core=DecisionCore();self.policy=self.core.executive_policy()
 def source_gate(self,scope,revision,source_state):
  if not isinstance(scope,str) or not scope or not isinstance(revision,str) or not revision:raise CoreError('Mini source identity missing.')
  if source_state not in VALID_SOURCE:raise CoreError('Mini source state invalid.')
  return source_state in ('CURRENT_VERIFIED','QA_BASELINE_PINNED')
 def _handoff(self,scope,revision,source_state,action,reason,modules,kind,status):
  trusted=self.source_gate(scope,revision,source_state)
  if kind not in ('TRAINER_QUESTION','OBSERVED_EVENT') or status not in ('SOURCE_BLOCKED','MODEL_HINT_PENDING_REVIEW','MINI_UNAVAILABLE_OR_INVALID'):raise CoreError('Mini handoff kind/status invalid.')
  if action not in self.policy['actions'] or reason not in self.policy['reasons']:raise CoreError('Mini action or reason invalid.')
  if not isinstance(modules,list) or len(modules)>self.policy['max_modules'] or len(set(modules))!=len(modules) or any(m not in self.core.pack['module_map'] for m in modules):raise CoreError('Mini module selection invalid.')
  if not trusted:action,reason,modules='REQUEST_DATA','SOURCE_STALE' if source_state=='STALE' else 'DATA_MISSING',[]
  if kind=='TRAINER_QUESTION' and action in ('IGNORE','OBSERVE'):action='ESCALATE'
  if reason in ('UNKNOWN','PROXY_ONLY','DATA_MISSING','SOURCE_STALE','CONFLICT') and action=='IGNORE':action='REQUEST_DATA'
  return {'schema':'leo.cortex.handoff.v1','status':status,'scope':scope,'revision':revision,'source_state':source_state,'kind':kind,'attention':action,'reason_code':reason,'suggested_modules':modules,'advisory_only':True,'evidence_authority':'CPU_SOURCE_ONLY','publishable':False,'core_changed':False,'must_not_restrict_big_tools':True}
 def _single(self,payload,instruction,allowed,transport):
  raw=transport({'model':'leo-eigen-qa','messages':[{'role':'system','content':instruction+' Antworte nur mit genau einem erlaubten Code.'},{'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))}],'grammar':_grammar('root',allowed),'temperature':0.0,'seed':492,'max_tokens':12,'chat_template_kwargs':{'enable_thinking':False}})
  result=_raw_choice(raw)
  if result not in allowed:raise CoreError('Mini single choice invalid.')
  return result
 def _decide(self,payload,scope,revision,source_state,kind,transport):
  if not self.source_gate(scope,revision,source_state):return self._handoff(scope,revision,source_state,'REQUEST_DATA','DATA_MISSING',[],kind,'SOURCE_BLOCKED')
  ids=sorted(self.core.pack['module_map'])
  try:
   if kind=='TRAINER_QUESTION':
    module=self._single(payload,'Wähle genau das wichtigste Fachmodul für die Frage. Keine Antwort zur Sache.',ids,transport)
    return self._handoff(scope,revision,source_state,'ESCALATE','UNKNOWN',[module],kind,'MODEL_HINT_PENDING_REVIEW')
   info={k:v for k,v in payload.items() if k!='modules'}
   action=self._single(info,'Wähle nur die nächste Aufmerksamkeit: IGNORE sicher normal; OBSERVE noch beobachten; REQUEST_DATA Daten fehlen; ESCALATE auffällig/komplex.',self.policy['actions'],transport)
   reason={'IGNORE':'NORMAL','OBSERVE':'UNKNOWN','REQUEST_DATA':'DATA_MISSING','ESCALATE':'NEW_PATTERN'}[action]
   modules=[]
   if action in ('REQUEST_DATA','ESCALATE'):
    mod=self._single(payload,'Wähle genau das wichtigste Fachmodul für die Beobachtung.',ids,transport);modules=[mod]
   return self._handoff(scope,revision,source_state,action,reason,modules,kind,'MODEL_HINT_PENDING_REVIEW')
  except (CoreError,ValueError,TypeError,KeyError,RuntimeError,OSError):
   return self._handoff(scope,revision,source_state,'ESCALATE','UNKNOWN',[],kind,'MINI_UNAVAILABLE_OR_INVALID')
 def plan_question(self,question,scope,revision,source_state,modules,transport):
  if not isinstance(question,str) or not question.strip() or len(question.encode('utf8'))>1600:raise CoreError('Question size.')
  catalog=[{'id':m['id'],'name':m['name']} for m in modules if m.get('id') in self.core.pack['module_map']]
  if len(catalog)!=59 or len({m['id'] for m in catalog})!=59:raise CoreError('Incomplete module catalog.')
  return self._decide({'kind':'TRAINER_QUESTION','question':question,'source_state':source_state,'modules':catalog},scope,revision,source_state,'TRAINER_QUESTION',transport)
 def triage_event(self,event,transport):
  if not isinstance(event,dict):raise CoreError('Event shape.')
  scope,revision,state=event.get('scope'),event.get('revision'),event.get('source_state')
  # The host, not Mini, supplies the observation and evidence reference. Never invent zero.
  if event.get('measurement_level') not in ('DIRECT','PROXY','UNKNOWN') or not isinstance(event.get('observation'),str) or not event['observation'].strip() or len(event['observation'].encode('utf8'))>900:raise CoreError('Invalid event observation.')
  if event.get('measurement_level')=='UNKNOWN':return self._handoff(scope,revision,state,'REQUEST_DATA','DATA_MISSING',[],'OBSERVED_EVENT','SOURCE_BLOCKED')
  refs=event.get('evidence_ids')
  if not isinstance(refs,list) or not refs or len(refs)>8 or any(not isinstance(x,str) or not re.fullmatch(r'[RQ][1-9][0-9]{0,2}',x) for x in refs):return self._handoff(scope,revision,state,'REQUEST_DATA','DATA_MISSING',[],'OBSERVED_EVENT','SOURCE_BLOCKED')
  catalog=[{'id':m,'method':self.core.pack['module_map'][m]} for m in sorted(self.core.pack['module_map'])]
  p=self._decide({'kind':'OBSERVED_EVENT','observation':event['observation'],'measurement_level':event['measurement_level'],'evidence_ids':refs,'modules':catalog},scope,revision,state,'OBSERVED_EVENT',transport)
  if event['measurement_level']=='PROXY' and p['attention']=='IGNORE':return self._handoff(scope,revision,state,'OBSERVE','PROXY_ONLY',p['suggested_modules'],'OBSERVED_EVENT',p['status'])
  return p
 def validate_handoff(self,handoff,scope,revision):
  if not isinstance(handoff,dict) or handoff.get('schema')!='leo.cortex.handoff.v1' or handoff.get('scope')!=scope or handoff.get('revision')!=revision:raise CoreError('Mini handoff scope/revision mismatch.')
  if handoff.get('advisory_only') is not True or handoff.get('publishable') is not False:raise CoreError('Mini authority violation.')
  # Reconstruct the allowlisted fields so arbitrary model strings cannot inject.
  legal=self._handoff(scope,revision,handoff['source_state'],handoff['attention'],handoff['reason_code'],handoff['suggested_modules'],handoff['kind'],handoff['status'])
  if legal!=handoff:raise CoreError('Mini handoff noncanonical.')
  return legal
 def review(self,big,scope,revision,source_state,transport):
  if not self.source_gate(scope,revision,source_state):return {'status':'SOURCE_BLOCKED','attention':'REQUEST_DATA','reason_code':'SOURCE_STALE','publishable':False}
  refs=big.get('tool_evidence',[])
  if not isinstance(refs,list) or not any(e.get('status')=='CPU_READ_OK' and e.get('current_match_evidence',True) for e in refs):
   return {'status':'HOST_REVIEW','attention':'REQUEST_DATA','reason_code':'DATA_MISSING','publishable':False}
  # Historical data can be included as historical, but not elevated to current evidence.
  packets=big.get('cortex_evidence',[])
  summary={'draft':str(big.get('draft',''))[:650],'evidence':refs[:6],'bounded_source_packets':packets[:4]}
  raw=json.dumps(summary,ensure_ascii=False,separators=(',',':'))
  if len(raw.encode('utf8'))>3500:summary['bounded_source_packets']=[]
  try:
   action=self._single(summary,'Prüfe Entwurf gegen vorhandene Belege: PASS_TO_HUMAN, REQUEST_DATA, FLAG_CONFLICT oder UNCERTAIN. Kein endgültiges Urteil.',self.policy['review_actions'],transport)
   reason={'PASS_TO_HUMAN':'NORMAL','REQUEST_DATA':'DATA_MISSING','FLAG_CONFLICT':'CONFLICT','UNCERTAIN':'UNKNOWN'}[action]
   return {'status':'PENDING_HUMAN_SEMANTIC_REVIEW','attention':action,'reason_code':reason,'publishable':False}
  except (CoreError,ValueError,RuntimeError,OSError):return {'status':'MINI_REVIEW_UNAVAILABLE','attention':'UNCERTAIN','reason_code':'UNKNOWN','publishable':False}

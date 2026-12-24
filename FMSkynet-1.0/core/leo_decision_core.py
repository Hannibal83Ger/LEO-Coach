"""LEO model-independent versioned decision core.
Only explicit trainer-approved policy, no engine weights. The Core is read-only
at runtime. Experience and revision proposals never change policy automatically.
"""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parent
POLICY=ROOT/'Core'/'LEO-Decision-Core-v1.4.json'
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
class CoreError(RuntimeError):pass
class DecisionCore:
 def __init__(self):
  self.path=POLICY
  j=json.loads(self.path.read_text('utf8'))
  digest=hashlib.sha256(canon({k:v for k,v in j.items() if k!='integrity_sha256'})).hexdigest()
  if j.get('schema')!='leo.decision.core.v1' or j.get('integrity_sha256')!=digest:raise CoreError("Core integrity invalid.")
  if j.get('engine_formula_changes') is not False or j.get('model_independent') is not True:raise CoreError("Core policy altered.")
  if hashfile(ROOT/'Core'/'Modulregister-Original-v1.json')!=j['previous_register_sha256']:raise CoreError("Previous register not intact.")
  self.policy=j; self.version=j['version']; self.rules={r['id']:r for r in j['principles']}
  if set(self.rules)!={f'C{i:02}' for i in range(1,17)}:raise CoreError("Core principles incomplete.")
  self.previous_path=ROOT/'Core'/'LEO-Decision-Core-v1.json'
  if hashfile(self.previous_path)!=j['previous_core_file_sha256']:raise CoreError("Previous Core changed.")
  previous=json.loads(self.previous_path.read_text('utf8'))
  if previous['principles']!=j['principles'] or previous['knowledge_layers']!=j['knowledge_layers']:raise CoreError("Previous principles changed.")
  prior=ROOT/'Core'/'LEO-Decision-Core-v1.3.1.json'
  if j['prior_release_file']!=prior.name or hashfile(prior)!=j['prior_release_sha256']:raise CoreError('Previous release invalid.')
  if 'research_evidence_index' in j or j['research_memory_policy'].get('results_are_core_rules') is not False:raise CoreError('Research results must be separate.')
  pack_path=ROOT/'Core'/'LEO-DiagnosticProtocols-v1.4.json'
  if j['method_pack_file']!=pack_path.name or hashfile(pack_path)!=j['method_pack_sha256']:raise CoreError("Diagnostic protocol integrity invalid.")
  self.pack=json.loads(pack_path.read_text('utf8'))
  if self.pack['schema']!='leo.diagnostic.protocols.v1' or self.pack['version']!=self.version:raise CoreError("Diagnostic protocol version invalid.")
  self.protocols={x['id']:x for x in self.pack['protocols']}
  if {x['id'] for x in self.pack['research_principles']}!={f'R{i:02}' for i in range(1,9)}:raise CoreError('Research principles incomplete.')
 def executive_policy(self):
  p=self.policy.get('executive_control')
  if not p or p.get('schema')!='leo.executive.control.v1' or p.get('max_modules')!=3:raise CoreError('Executive control policy invalid.')
  return p
 def micro_rule(self,protocol_id):
  if protocol_id not in self.pack['micro_rules']:raise CoreError('Unknown micro-rule.')
  return self.pack['micro_rules'][protocol_id]
 def diagnostic_protocol(self,protocol_id,detail=False):
  if protocol_id not in self.protocols:raise CoreError("Unknown diagnostic protocol.")
  p=self.protocols[protocol_id]
  out={k:p[k] for k in ('id','compact','required_evidence','countercheck','output')}
  if detail:out['technical']=list(p['technical'])
  return out
 def context_for(self,kind="FACT_ONLY"):
  if kind=='FACT_ONLY':keys=['C02','C04','C14','C15']
  elif kind=='SCOUTING':keys=['C01','C02','C03','C07','C08','C09','C15','C16']
  elif kind=='TACTIC':keys=['C01','C02','C04','C05','C06','C07','C08','C09','C15','C16']
  else:keys=['C02','C04','C10','C11','C12','C13','C14','C15']
  out={'version':self.version,'rule_ids':keys,'principles':[self.rules[k]['check'] for k in keys]}
  if kind!='FACT_ONLY':
   protocol={'SCOUTING':'SCOUTING','TACTIC':'DECISION','MATCH_DIAGNOSIS':'MATCH','RESEARCH':'RESEARCH','OPPONENT':'OPPONENT','FUNCTIONAL_DIAGNOSIS':'FUNCTION'}.get(kind,'SOURCE')
   out['diagnostic_recipe']=self.diagnostic_protocol(protocol)
  return out
 def check_plan(self,plan,binding):
  if not plan.get('ok'):return {'status':'REJECTED','version':self.version}
  if plan.get('scope')!=binding.scope or plan.get('revision')!=binding.revision:raise CoreError("Scope/revision mismatch.")
  a=plan.get('action')
  if a not in ('READ_METRIC','COMPARE_METRIC','HYPOTHESIS_PROPOSAL','PERK_INVESTIGATION_PLAN','ABSTAIN'):
   raise CoreError("Unknown action.")
  if a=='HYPOTHESIS_PROPOSAL':
   refs=plan.get('params',{}).get('evidence_ids',[])
   if not refs or any(x not in binding.evidence or binding.evidence[x]['status']=='OFFEN' for x in refs):raise CoreError("No valid evidence.")
   return {'status':'REVIEW_ONLY','version':self.version,'causality':'not established'}
  return {'status':'ALLOWED_READ_OR_PLAN','version':self.version,'policy':'no recommendation promoted'}
 def review_decision(self,proposal,ledger,scope,revision):
  """Checks the decision contract, not its semantic truth. No recommendation released."""
  if not isinstance(proposal,dict):raise CoreError("Invalid proposal.")
  act=proposal.get('action')
  if act not in self.policy['allowed_decisions']:raise CoreError("Action not in Core policy.")
  errors=[]
  if proposal.get('scope')!=scope or proposal.get('revision')!=revision:errors.append("SCOPE")
  if not proposal.get('goal'):errors.append("GOAL")
  refs=proposal.get('evidence_ids')
  if not isinstance(refs,list):refs=[];errors.append("EVIDENCE_SHAPE")
  if any(k not in ledger or ledger[k].get('scope')!=scope or ledger[k].get('revision')!=revision or ledger[k].get('status')=='OFFEN' for k in refs):errors.append("EVIDENCE_SCOPE")
  if act not in ('OBSERVE','HOLD') and not refs:errors.append("EVIDENCE_MISSING")
  kind=proposal.get('kind')
  if act!='FACT_ONLY':
   if not proposal.get('reason'):errors.append("REASON")
   if act in ('CHANGE','INTERNAL_SOLUTION','NO_TRANSFER','NO_CHANGE'):
    for key in ('alternative','opportunity_cost','risk','reversal_condition','countercheck'):
     if not proposal.get(key):errors.append(key.upper())
    if kind=='SCOUTING' and not proposal.get('own_roster_reference'):errors.append("OWN_ROSTER_REFERENCE")
    if kind=='TACTIC' and not proposal.get('downstream_effects'):errors.append("DOWNSTREAM_EFFECTS")
   if act in ('OBSERVE','HOLD') and not proposal.get('next_observation'):errors.append("NEXT_OBSERVATION")
  if kind in ('MATCH_DIAGNOSIS','FUNCTIONAL_DIAGNOSIS','RESEARCH'):
   for field in ('observation','reference','sample_unit','measurement_limit','countercheck'):
    if not isinstance(proposal.get(field),str) or not proposal[field].strip():errors.append(field.upper())
   if kind in ('FUNCTIONAL_DIAGNOSIS','RESEARCH'):
    for field in ('counterhypothesis','reverse_probe','measurement_check','predefined_threshold','prior_result_review'):
     if not isinstance(proposal.get(field),str) or not proposal[field].strip():errors.append(field.upper())
   level=proposal.get('measurement_level')
   if level not in ('DIRECT','PROXY','UNKNOWN'):errors.append('MEASUREMENT_LEVEL')
   if proposal.get('temporal_order') not in ('OWN_FIRST','OPPONENT_FIRST','SIMULTANEOUS','NOT_APPLICABLE','UNKNOWN'):errors.append('TEMPORAL_ORDER')
   if level=='UNKNOWN' and act not in ('OBSERVE','HOLD'):errors.append('UNKNOWN_MEASUREMENT_REQUIRES_OBSERVE_OR_HOLD')
  if proposal.get('causal_claim') is True:errors.append("CAUSAL_CLAIM_REQUIRES_INDEPENDENT_REVIEW")
  return {'status':'OPEN' if errors else 'PENDING_HUMAN_SEMANTIC_REVIEW','errors':errors,'version':self.version,'action':act,'publishable':False,'core_changed':False}
 def revision_proposal(self,rule_id,rationale,counterexamples,affected,scope,revision):
  if rule_id not in self.rules or not isinstance(rationale,str) or not rationale.strip() or not isinstance(counterexamples,list) or not counterexamples or not isinstance(affected,list) or any(x not in self.rules for x in affected):
   raise CoreError("A revision proposal needs existing rule, reasoning, counterexamples and affected rules.")
  return {'schema':'leo.core.revision.proposal.v1','core_version':self.version,'rule_id':rule_id,'rationale':rationale,'counterexamples':counterexamples,'scope':scope,'revision':revision,'dependent_rules':affected,'status':'PENDING_HUMAN_REVIEW','core_changed':False,'automatic_promotion':False}
 def module_method(self,module_id):
  """Read on demand; no lesson solution in model retrieval."""
  cls=ROOT/'Public-Methods'/'Module-Methods.json'
  if hashfile(cls)!=self.policy['classification_sha256']:raise CoreError("Workbook classification changed.")
  d=json.loads(cls.read_text('utf8'));m=next((x for x in d['modules'] if x['module_id']==module_id),None)
  if not m:raise CoreError("Unknown module.")
  out={'module_id':module_id,'name':m['workbook_name'],'method':m['method'],'countercheck':m['countercheck'],'existing_tools':m['existing_tools'],'availability':m['availability'],'source_lines':m['source_lines'],'kind':'STANDARD_PROCEDURE_NOT_ENGINE_PROOF'}
  pid=self.pack['module_map'].get(module_id)
  if pid:out['diagnostic_recipe']=self.diagnostic_protocol(pid)
  out['suggested_tools']=self.pack['tool_guidance'][module_id]
  out['tool_guidance']='Optional suggestions only; select or supplement freely; no automated inference of a result.'
  return out

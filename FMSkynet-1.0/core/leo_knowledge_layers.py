"""Versioned Core, append-only experience/revision suggestions, session work memory.
All write entry points default to disabled. No model can promote a Core version
or certify its own memory; human review is a separate release operation.
"""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
from leo_decision_core import DecisionCore,CoreError,canon,ROOT
class KnowledgeLayers:
 def __init__(self):
  self.core=DecisionCore(); self.root=ROOT/'Knowledge'
 def working(self,session):
  # Context is bound to the Session object and discarded with it.
  return {'scope':session.scope,'revision':session.revision,'ledger':dict(session.ledger),'runtime_only':True}
 def _append(self,folder,record,host_authorized=False):
  if host_authorized is not True:raise CoreError("Host has not allowed a private research-journal write.")
  base=(self.root/folder).resolve(strict=True)
  if base.parent!=self.root.resolve() or folder not in ('LongTerm','ReviewInbox'):raise CoreError("Knowledge target outside approved journal.")
  data=canon(record);key=hashlib.sha256(data).hexdigest()
  target=base/(key+'.json')
  if target.exists():
   if target.read_bytes()!=data:raise CoreError("Journal content conflict.")
  else:
   with target.open('xb') as f:f.write(data)
  return {'record_id':key,'status':record['status'],'core_changed':False}
 def propose_experience(self,scope,revision,claim,source_refs,context,conditions,outcome):
  if not scope or not revision or not isinstance(claim,str) or not claim.strip() or not source_refs or not context or not conditions:
   raise CoreError("Incomplete experience proposal.")
  return {'schema':'leo.experience.proposal.v1','scope':scope,'revision':revision,'claim':claim,'source_refs':list(source_refs),'context':context,'conditions':list(conditions),'outcome':outcome,'status':'PENDING_REVIEW','core_version':self.core.version,'core_changed':False}
 def store_experience(self,record,host_authorized=False):
  if record.get('schema')!='leo.experience.proposal.v1' or record.get('status')!='PENDING_REVIEW' or record.get('core_version')!=self.core.version:raise CoreError("Experience not a pending proposal.")
  return self._append('LongTerm',record,host_authorized)
 def store_revision(self,record,host_authorized=False):
  if record.get('schema')!='leo.core.revision.proposal.v1' or record.get('status')!='PENDING_HUMAN_REVIEW' or record.get('core_version')!=self.core.version or record.get('automatic_promotion') is not False:raise CoreError("Revision not pending.")
  return self._append('ReviewInbox',record,host_authorized)

"""Follow-up: verify tool identity and dated finances; test memory retrieval in a new session."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import freier_akademie_agent as a
from core import ROOT,data_source,model_source,call
from coach import spec,I,S
OUT=ROOT/"Selbstlern-Morgen-Gedachtnis-v3.json"
V2=ROOT/"Selbstlern-Agent-QS-Akademie-v2.json"
class Tools(a.AgentTools):
 def identity(self):
  raw=call(self.c,"leo_lineup",{});team=raw.get("team") or {}
  rows=(raw.get("selection") or {}).get("starters",[])
  names={r["club_name"] for r in rows if r.get("club_uid")==team.get("club_uid") and r.get("team_id")==team.get("team_id") and r.get("club_name")}
  if len(names)!=1:raise ValueError("Vereinsname nicht eindeutig")
  return {**team,"club_name":next(iter(names))}
 def execute(self,name,args):
  if name=="stand":
   result=super().execute(name,args)
   return {"eigener_verein":self.identity(),"identity_note":"Gegnernamen im Spielarchiv sind nicht der eigene Verein.",**result}
  if name=="verein":
   d=super().execute(name,args);finance=d.pop("finance",[]) or []
   ends=sorted(finance,key=lambda x:x.get("month",""))[-2:]
   return {"eigener_verein":self.identity(),**d,"finance_months_latest":ends,"financial_scope":"Historische Monatswerte. Der datierte Kontostand im Kaderkatalog ist nicht der Kontostand desselben Monats. Kein aktuelles Budget ohne aktuellen Beleg."}
  if name=="finanzen":
   d=call(self.c,"leo_club_dashboard",{}).get("data",{});fin=sorted(d.get("finance",[]),key=lambda x:x.get("month",""))
   return {"eigener_verein":self.identity(),"catalogue_date":d.get("date"),"catalogue_balance":d.get("balance"),"latest_verified_months":fin[-3:],"limit":"Monatswerte nur für den bezeichneten Monat; nicht aktuelles Transferbudget. Marktwerte sind keine Ablöse. Individueller Gehaltszeitraum unbestätigt."}
  return super().execute(name,args)
def feedback(mem):
    """No private trainer feedback shipped."""
    return None
def main():
    raise SystemExit("The original follow-up required a private test corpus. Configure your own reviewed cases.")
if __name__=="__main__":main()

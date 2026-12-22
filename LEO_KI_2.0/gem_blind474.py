"""Blind scouting comparison of four user-development cases, no answer memory."""
from pathlib import Path
import sys,json,time,uuid,argparse,hashlib,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import model_source,request,dumps
from gem_tools474 import BLIND_TOOLS,execute
ROOT=Path(__file__).resolve().parent
CASES=[("YOUTH_DEMO","Find a youth player with role fit and mental foundation, using evidence when available."),("TRANSFER_DEMO","Compare an internal option against a potential signing, without inventing wages or fees.")]
SYSTEM="""Du bist LEO, des Trainers eigenständig denkender Co-Trainer und Sportdirektor. Du hast die neuen lesenden GEM-, Kader- und Profilwerkzeuge für denselben übernommenen Save. Untersuchungen und hypothetische Empfehlungen sind erwünscht. Wähle selbst die Werkzeuge, prüfe Alternativen und erkläre, was die Zahlen tragen und was offen ist. Keine vorgegebenen Kandidaten. Marktwert ist keine Ablöse, aktueller Lohn keine künftige Forderung, Wechselinteresse unbekannt. Weise auf fehlende Informationen hin; du darfst auch keinen Transfer empfehlen. GEM- und Mentalbasiswerte sind TEST, keine Erfolgsgarantie. Keine Spielstandsänderung. Du hast keine früheren Trainerantworten oder Fallakten in diesem Test."""
def run_case(engine,label,question,out,save,max_seconds=120):
 port,key,ctx,device=engine
 messages=[{"role":"system","content":SYSTEM},{"role":"user","content":question}]
 row={"case":label,"question":question,"initial_messages":messages.copy(),"tool_catalog":BLIND_TOOLS,"device":device,"context":ctx,"calls":[],"turns":[],"answer":None,"finish":None}
 out["runs"].append(row);save()
 start=time.monotonic();schema={t["function"]["name"]:t["function"]["parameters"] for t in BLIND_TOOLS}
 scope=None;seen=set()
 for turn in range(9):
  remaining=max_seconds-(time.monotonic()-start)
  if remaining<=3:row["finish"]="time_limit";break
  more=remaining>25 and len(row["calls"])<5 and turn<8
  if not more:
   messages=messages+[{"role":"user","content":"Bitte jetzt deine Empfehlung mit den tatsächlich vorhandenen Belegen und offenen Fragen abschließen."}]
  body={"model":"leo2","messages":messages,"temperature":.50,"top_p":.9,"seed":42,"max_tokens":900,"chat_template_kwargs":{"enable_thinking":False},"parallel_tool_calls":False}
  if more:body.update(tools=BLIND_TOOLS,tool_choice="auto")
  try:
   ans=request(port,"/v1/chat/completions",body,key,timeout=max(1,int(remaining)))
   ch=ans["choices"][0];msg=ch["message"]
  except Exception as e:row["finish"]="error";row["error"]=str(e)[:250];break
  row["turns"].append({"message":msg,"usage":ans.get("usage"),"finish":ch.get("finish_reason")})
  calls=msg.get("tool_calls") or []
  if not calls:
   row["answer"]=msg.get("content") or "";row["finish"]=ch.get("finish_reason");break
  if not more:row["finish"]="budget_exhausted";break
  messages.append({"role":"assistant","content":msg.get("content") or "","tool_calls":calls})
  for item in calls:
   f=item.get("function",{});tool=f.get("name");a={};ok=False;data=None;t=time.monotonic()
   try:
    a=json.loads(f["arguments"])
    if tool not in schema or set(a)-set(schema[tool]["properties"]) or set(schema[tool]["required"])-set(a):raise ValueError("Keine solche Blindtestfunktion")
    if len(row["calls"])>=5:raise ValueError("Werkzeugbudget erreicht")
    ck=dumps([tool,a])
    if ck in seen:raise ValueError("Identischer Abruf bereits vorhanden")
    seen.add(ck);data=execute(tool,a,blind=True)
    identity=data.get("identity_context")
    if identity:
     if scope is not None and scope!=identity:raise ValueError("Datenstand gewechselt")
     scope=identity
    if data.get("state")=="NICHT VERFÜGBAR":raise ValueError(data.get("reason","Nicht verfügbar"))
    ok=True
   except Exception as e:data={"error":str(e)[:250]}
   row["calls"].append({"tool":tool,"args":a,"success":ok,"seconds":round(time.monotonic()-t,2),"result":data})
   compact=data
   if len(dumps(data))>5600 and isinstance(data.get("rows"),list):
    compact={**data,"rows":data["rows"][:5],"note":str(data.get("note",""))+" · maximal 5 kompakte Zeilen"}
   messages.append({"role":"tool","tool_call_id":item.get("id",""),"content":dumps(compact)})
   print(label,len(row["calls"]),tool,ok,flush=True);save()
 row["seconds"]=round(time.monotonic()-start,2);row["scope"]=scope
 row["valid_calls"]=sum(x["success"] for x in row["calls"]);save()
 print("FINISH",label,row["finish"],row["valid_calls"],row["seconds"],flush=True)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--prepare",action="store_true");ap.add_argument("--seconds",type=int,default=120);ap.add_argument("--cases",type=int,default=4);args=ap.parse_args()
 assert "gem_lernfaelle" not in [x["function"]["name"] for x in BLIND_TOOLS]
 if args.prepare:
  print(json.dumps({"ready":True,"model_started":False,"cases":[a for a,_ in CASES],"tools":[t["function"]["name"] for t in BLIND_TOOLS],"answer_key_provided":False},ensure_ascii=False));return
 model=ROOT/"models"/"Qwen3.5-9B-Q4_K_M.gguf"
 path=ROOT/("GEM-Blindabnahme-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]+".json")
 out={"status":"running","model":model.name,"seed":42,"cases_count":min(args.cases,len(CASES)),"answer_key_provided":False,"independent_search":True,"note":"Entwicklungsfälle: LLM sieht keine menschlichen Antworttexte. Neue GEM-Fachlogik wurde an diesen Fällen entwickelt; deshalb keine unabhängige Generalisierungsabnahme der Logik.","runs":[]}
 def save():
  tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(path)
 save()
 try:
  with model_source(model=model,context=8192,allow_partial=False) as engine:
   for label,q in CASES[:args.cases]:run_case(engine,label,q,out,save,args.seconds)
  out["status"]="complete"
 except Exception as e:out["status"]="failed";out["error"]=str(e)[:300]
 finally:save();print(path.name,out["status"],flush=True)
if __name__=="__main__":main()

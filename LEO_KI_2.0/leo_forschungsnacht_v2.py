"""LEO research night v2: transactional snapshots, isolated paired transfer checks."""
from pathlib import Path
import sys,time,uuid,sqlite3,json,hashlib,shutil,argparse
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parent))
import leo_forschung_agent as f
import freier_akademie_agent as a
import akademie_morgen as b
from core import ROOT,data_source,model_source,call
from leo_research_index import DB as RESEARCH_DB
PARAMS={"model":"Qwen3.5-9B-Q4_K_M.gguf","context_requested":24576,"temperature":.65,"top_p":.9,"presence_penalty":.7,"repetition_penalty":1.05,"max_tokens":2500,"thinking":False,"seed":42,"parallel_tool_calls":False,"max_seconds_per_investigation":120,"max_tool_calls":30,"runner":"freier_akademie_agent.run"}
TABLES=("entries","kg_edges","kg_edge_events","kg_experiences","kg_sources","kg_research_module","kg_modules","kg_tools","kg_cards","kg_version")
def sha(p):
 h=hashlib.sha256()
 with open(p,"rb") as f:
  for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
 return h.hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def hash_obj(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def rows_by_key(db,table):
 if table not in TABLES:raise ValueError("table")
 cols=db.execute(f"pragma table_info({table})").fetchall()
 if not cols:return {}
 names=[x[1] for x in cols];pk=[x[1] for x in sorted([q for q in cols if q[5]],key=lambda q:q[5])]
 result={}
 for row in db.execute(f"select * from {table}"):
  d=dict(zip(names,row));k=canonical([d[v] for v in pk]) if pk else hash_obj(d);result[k]=d
 return result
def inspect_db(path):
 with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
  if db.execute("pragma integrity_check").fetchone()[0]!="ok":raise RuntimeError("SQLite snapshot integrity")
  counts={x[0]:db.execute('select count(*) from "'+x[0].replace('"','""')+'"').fetchone()[0] for x in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")}
 return {"bytes":path.stat().st_size,"sha256":sha(path),"tables":counts}
def snapshot(connection,dest):
 if dest.exists():raise FileExistsError(dest)
 # sqlite backup copies all tables/scopes consistently, including committed WAL pages.
 connection.commit()
 with closing(sqlite3.connect(dest)) as target:
  connection.backup(target)
  target.commit()
 result=inspect_db(dest);result["name"]=dest.name
 return result
def read_copy(src,dest):
 if dest.exists():raise FileExistsError(dest)
 shutil.copy2(src,dest)
 if sha(src)!=sha(dest):raise RuntimeError("Copy checksum differs")
 return inspect_db(dest)
def diff(before,after):
 result={}
 with closing(sqlite3.connect(before.resolve().as_uri()+"?mode=ro",uri=True)) as x,closing(sqlite3.connect(after.resolve().as_uri()+"?mode=ro",uri=True)) as y:
  for table in TABLES:
   aa,bb=rows_by_key(x,table),rows_by_key(y,table)
   added=[bb[k] for k in sorted(set(bb)-set(aa))]
   removed=[aa[k] for k in sorted(set(aa)-set(bb))]
   changed=[{"before":aa[k],"after":bb[k]} for k in sorted(set(aa)&set(bb)) if aa[k]!=bb[k]]
   if added or removed or changed:result[table]={"added":added,"changed":changed,"removed":removed}
 return result
def summarize_delta(d):
 entries=d.get("entries",{}).get("added",[])
 types={}
 for x in entries:types[x["kind"]]=types.get(x["kind"],0)+1
 events=d.get("kg_edge_events",{}).get("added",[])
 proposed_rejections=[]
 for x in events:
  payload=json.loads(x["payload"])
  if payload.get("vorgeschlagen")=="WIDERLEGT" or payload.get("status")=="WIDERLEGT":proposed_rejections.append({"edge":x["edge"],"actor":x["actor"],"event":payload})
 edge_rows=d.get("kg_edges",{}).get("added",[])
 reviewed_rejections=[x for x in edge_rows if x["status"]=="WIDERLEGT"]+[x["after"] for x in d.get("kg_edges",{}).get("changed",[]) if x["after"]["status"]=="WIDERLEGT"]
 return {"new_memory_types":types,"new_edges":edge_rows,"proposed_rejections_not_independently_proven":proposed_rejections,"reviewed_rejections":reviewed_rejections,"open_question_entries":[x for x in entries if x["kind"]=="frage"],"note":"All tool-recorded entries and graph changes are in delta; full raw answers retained separately, including questions expressed only in prose."}
def environment_fingerprint(c):
 # Same source and data stand for both arms; sampled endpoints detect changes,
 # without claiming an atomic snapshot of all possible live data.
 calls=("leo_status","leo_archive_status","leo_career_snapshots","leo_club_dashboard","leo_lineup","leo_tactics")
 result={name:hash_obj(call(c,name,{})) for name in calls}
 from compass_tools46 import validate_scope
 result["kompass_scouting_revision"]=validate_scope(c)
 return result
def code_manifest(weights=None):
 names=("leo_forschungsnacht_v2.py","leo_forschung_agent.py","leo_research_index.py","research_classic46.py","leo_wissensnetz.py","freier_akademie_agent.py","core.py","LEO-Modulregister-v1.json","LEO-Forschungswissen-kompakt-v2.json","LEO-Forschung.sqlite","LEO-Forschungsindex-v1.sqlite","REFERENZ-9B-v1-20261222.zip")
 d={name:sha(ROOT/name) for name in names}
 import compass_tools46 as c46
 d["compass_tools46.py"]=sha(ROOT/"compass_tools46.py")
 d["data_identity46.py"]=sha(ROOT/"data_identity46.py")
 d["gem_tools474.py"]=sha(ROOT/"gem_tools474.py")
 d["gem_blind474.py"]=sha(ROOT/"gem_blind474.py")
 from gem_tools474 import PG as gem_pg
 for name in ("gem_age475.py","gem_llm_bridge474.py","gem_nations474.py","gem_practice473.py","scouting.py","gem_intelligence.py"):
  d["GEM/"+name]=sha(gem_pg/name)
 d["LEO-Fehlerursachen-Katalog-UID46-v1.json"]=sha(ROOT/"LEO-Fehlerursachen-Katalog-UID46-v1.json")
 for name in ("team_compass46.py","ability_compass46.py","gem_play42.py","gem_profiles.py","gem_intelligence.py","next_opponent465.py","synergy_lab467.py"):
  d["Kompass/"+name]=sha(c46.STAGE/name)
 if weights is not None:d[weights.name]=sha(weights)
 return d
def pair_stats(run):
 trace=run["tool_trace"]
 return {"finish":run["finish"],"success_calls":run["valid_calls"],"seconds":run["seconds"],"self_stopped":run.get("self_stopped"),"actual_memory_reads":[{"tool":x["name"],"args":x["args"],"output":x.get("data_sent")} for x in trace if x["success"] and x["name"] in ("erfahrungen_suchen","erfahrung_lesen","forschung_kataloge","modul_lesen","verbindungen_suchen","verbindung_lesen")],"source_tools":[x["name"] for x in trace if x["success"] and x["name"] in ("forschung_abruf","forschung_werkzeuge","wissen_suche","akademie_karte","statistikvergleich")],"note":"Compare actual factual quality and grounded decisions separately; tool count/retrieval is not proof of better learning."}
def write_reports(folder,report,delta,summary):
 (folder/"gedaechtnis-delta.json").write_text(json.dumps(delta,ensure_ascii=False,indent=2),encoding="utf-8")
 (folder/"gedaechtnis-zusammenfassung.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
 lines=["# LEO Forschungsnacht – Rohantworten","","> Unveränderte Modellantworten, nicht als Fakten freigegeben.",""]
 for run in report["runs"]:
  lines+=["## "+run["label"]+(" / "+run["memory_arm"] if "memory_arm" in run else ""),"","Auftrag: "+run["question"],"",run.get("answer") or "[Keine abgeschlossene Antwort]","","Werkzeuge: "+", ".join(x["name"] for x in run["tool_trace"]),""]
 (folder/"Rohantworten.md").write_text("\n".join(lines),encoding="utf-8")
 lines=["# Gedächtnis-Paarvergleich","",f"Vorher: {report['before']['sha256']}",f"Nachher: {report['after']['sha256']}","",f"Untersuchungen: {report['learning_runs']} · Lernphase {report['learning_seconds']:.1f} s",f"Neue Gedächtniseinträge: {summary['new_memory_types']}",f"Selbst vorgeschlagene neue Graphverbindungen: {len(summary['new_edges'])}",f"Vorgeschlagene Widerlegungen (nicht unabhängig bestätigt): {len(summary['proposed_rejections_not_independently_proven'])}","", "| Frage | Arm | Ende | erfolgreiche Abrufe | s |","|---|---|---|---:|---:|"]
 for x in report["runs"]:
  if "memory_arm" in x:lines.append(f"| {x['question_id']} | {x['memory_arm']} | {x['finish']} | {x['valid_calls']} | {x['seconds']:.2f} |")
 lines+=["","Modell nach Lernphase neu geladen; getrennte Dialoge und Kopien je Frage/Arm. Keine Musterlösung injiziert. Beide Fragestellungen waren nicht Teil des Lernprompts; die Forschungsdaten selbst waren zugänglich, daher kein streng blinder Daten-Holdout.","", "Quellen-Fingerprint je Arm geprüft; eine Veränderung macht den Paarvergleich nicht isoliert interpretierbar. Die Ergebnisse sind anschließend fachlich zu beurteilen, nicht anhand bloßer Werkzeugzahl."]
 (folder/"Paarvergleich.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--prepare",action="store_true");ap.add_argument("--learn-minutes",type=int)
 args=ap.parse_args()
 if args.learn_minutes is not None and not 5<=args.learn_minutes<=90:raise ValueError("5 bis 90 Minuten")
 f.setup()
 if args.prepare or args.learn_minutes is None:
  print(json.dumps({"ready":True,"model_started":False,"plan":"Full SQLite before/after backup, 4 isolated paired questions after genuine model restart, complete delta including question/edge history", "parameters":PARAMS,"transfer_question_count":len(f.TRANSFER),"deadline_minutes_default":60},ensure_ascii=False));return
 label="Forschungsnacht-v2-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
 folder=ROOT.parent/"System"/"Testdaten"/"Forschungsnaechte"/label;folder.mkdir(parents=True)
 before=folder/"Gedaechtnis-vorher.sqlite";after=folder/"Gedaechtnis-nachher.sqlite"
 weights=ROOT.parent/"System"/"Runtime"/"Modelle"/"KI-2"/PARAMS["model"]
 report={"label":label,"model_parameters":PARAMS,"budget_minutes":args.learn_minutes,"runs":[],"status":"preparing","files_before":code_manifest(weights)}
 def save():
  tmp=folder/"Nachtprotokoll.tmp";tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(folder/"Nachtprotokoll.json")
 save();a.OUT=folder/"Nachtprotokoll.json"
 with data_source() as c:
  scope=a.scoped(c);m=a.Memory(a.DB,scope);report["scope"]=scope
  try:
   a.seed(m);b.feedback(m);f.ResearchGraph(m)
   report["before"]=snapshot(m.db,before);report["source_before_learning"]=environment_fingerprint(c);report["status"]="learning";save()
   start=time.monotonic();failures=0;n=0
   with model_source(False,weights,context=PARAMS["context_requested"]) as engine:
    report["learning_engine"]={"context":engine[2],"device":engine[3]};save()
    while time.monotonic()-start<args.learn_minutes*60-120 and failures<3 and not (folder/"STOP").exists():
     n+=1;a.run(c,engine,m,label+f"-LERN-{n:03d}",f.PROMPT,report,save,study=True)
     failures=failures+1 if report["runs"][-1]["finish"] not in ("stop","length") else 0
   report["learning_runs"]=n;report["learning_seconds"]=round(time.monotonic()-start,2);report["after"]=snapshot(m.db,after)
   data=diff(before,after);summary=summarize_delta(data)
   (folder/"gedaechtnis-delta.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
   (folder/"gedaechtnis-zusammenfassung.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
   if (folder/"STOP").exists():
    report["status"]="stopped_after_learning";save();write_reports(folder,report,data,summary);print("STOPPED",str(folder),flush=True);return
   report["source_before_transfer"]=environment_fingerprint(c);report["status"]="transfer";save()
   # Genuine new model server after the learning server closed.
   # Each arm uses a fresh SQLite copy; even model-authored notes cannot alter backups or live memory.
   with model_source(False,weights,context=PARAMS["context_requested"]) as engine:
    report["transfer_engine"]={"context":engine[2],"device":engine[3]};save()
    for qi,question in enumerate(f.TRANSFER,1):
     order=[("original",before),("extended",after)] if qi%2 else [("extended",after),("original",before)]
     for arm,path in order:
      working=folder/f"Transfer-{qi}-{arm}-Arbeitskopie.sqlite";read_copy(path,working)
      trial=a.Memory(working,scope);fingerprint=environment_fingerprint(c)
      try:
       # Neutral shared label prevents the arm name becoming a model cue.
       a.run(c,engine,trial,f"TRANSFER-{qi}",question,report,save,study=True)
       x=report["runs"][-1];x["memory_arm"]=arm;x["question_id"]=qi;x["memory_snapshot_sha256"]=sha(path);x["source_before"]=fingerprint;x["source_after"]=environment_fingerprint(c);x["assessment"]=pair_stats(x);save()
      finally:trial.close()
   report["source_after_transfer"]=environment_fingerprint(c)
   report["files_after"]=code_manifest(weights)
   report["immutable_checks"]={"before_snapshot":sha(before)==report["before"]["sha256"],"after_snapshot":sha(after)==report["after"]["sha256"],"code_and_data":all(report["files_before"][k]==v for k,v in report["files_after"].items()),"live_memory_did_not_change_during_transfer":not bool(diff(after,a.DB))}
   fps=[report["source_before_transfer"],report["source_after_transfer"]]+[v for x in report["runs"] if "memory_arm" in x for v in (x["source_before"],x["source_after"])]
   report["source_fingerprint_stable"]=all(x==fps[0] for x in fps)
   report["status"]="complete";save();write_reports(folder,report,data,summary)
   print("REPORT",str(folder),flush=True)
  finally:m.close()
if __name__=="__main__":main()

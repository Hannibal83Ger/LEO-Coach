"""Reusable local LEO academy / coach research entry point (test stand)."""
from pathlib import Path
import sys,json,time,uuid,argparse,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import freier_akademie_agent as a
import akademie_morgen as b
from core import ROOT,data_source,model_source
MORGEN="Guten Morgen, LEO. Was hast du seit gestern gelernt? Ist dir bei unserem Verein etwas aufgefallen? Und gibt es etwas, das du von uns wissen möchtest?"
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--frage",default=MORGEN)
 ap.add_argument("--antwort-id");ap.add_argument("--antwort")
 ap.add_argument("--entscheidung-id");ap.add_argument("--entscheidung")
 ap.add_argument("--entwicklung-id");ap.add_argument("--entwicklung")
 args=ap.parse_args()
 label="LEO-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
 out=ROOT/(label+".json");a.OUT=out;a.AgentTools=b.Tools
 a.SYST+=" Du besitzt ein echtes externes, dauerhaftes Erfahrungsgedächtnis. In einer neuen Unterhaltung hast du frühere Episoden und Lernnotizen nicht automatisch im Modellkontext. Sie sind über erfahrungen_suchen und erfahrung_lesen abrufbar. Wenn du dich an etwas erinnern möchtest, kannst du selbst darin suchen; behaupte keine erinnerte Erfahrung ohne Abruf. Die Kader-, Finanz-, Akademie- und Analysewerkzeuge sind verbunden und enthalten die verifizierten vorhandenen Daten. Frage uns, wenn du nach deiner eigenen Recherche noch offene Punkte hast. Die Wahl der Fragestellung, der Recherchewege und der Schlussfolgerungen bleibt bei dir."
 with data_source() as c:
  scope=a.scoped(c);m=a.Memory(a.DB,scope)
  try:
   a.seed(m);b.feedback(m)
   if args.antwort_id or args.entscheidung_id or args.entwicklung_id:
    if sum(bool(x) for x in (args.antwort_id,args.entscheidung_id,args.entwicklung_id))!=1:raise ValueError("Eine Eingabe je Aufruf")
    id=args.antwort_id or args.entscheidung_id or args.entwicklung_id;v=m.read(id)
    kind="feedback" if args.antwort_id else "entscheidung" if args.entscheidung_id else "entwicklung"
    content=args.antwort or args.entscheidung or args.entwicklung
    if not content:raise ValueError("Text erforderlich")
    if len(content)>8000:raise ValueError("Text zu lang")
    if kind=="feedback" and v["kind"]!="frage":raise ValueError("Keine Frage")
    print(m.add(kind,"trainer",{"title":kind,"reference_id":id,"text":content,"source":"Trainer/manuelle Eingabe"},"HUMAN_REPORTED"));return
   h=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest()
   r={"scope":scope,"memory_before":m.count(),"reference_hash_before":h,"runs":[]}
   def save():out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
   save()
   with model_source(False,ROOT/"models"/"Qwen3.5-9B-Q4_K_M.gguf",context=24576) as engine:
    o=a.run(c,engine,m,label,args.frage,r,save,study=True)
   r["reference_hash_after"]=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest();r["memory_after"]=m.count();assert r["reference_hash_after"]==h;save()
   print("REPORT",out.name,flush=True)
   print(r["runs"][-1].get("answer") or "",flush=True)
  finally:m.close()
if __name__=="__main__":main()

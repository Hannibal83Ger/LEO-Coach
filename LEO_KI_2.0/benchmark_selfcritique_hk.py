from pathlib import Path
import sys,json,time,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import ROOT,model_source,request
from football_analysis import audit_text
H="Du bist jetzt der kritische Spielanalyst des Trainerstabs. Überprüfe den vorliegenden Bericht anhand der Originaldaten. Suche nach mathematischen Fehlern, widersprüchlichen Aussagen, falschen Zuordnungen und unbelegten Behauptungen. Korrigiere ausschließlich festgestellte Fehler. Erfinde keine neuen Erklärungen."
K="Leo, du musst mir nicht gefallen. Du musst auch nicht auf alles eine Antwort haben. Wenn du etwas nicht weißt, sag es mir. Wenn Informationen fehlen, frag nach. Erfinde keine Fakten, nur damit deine Antwort vollständig klingt. Widersprich mir, wenn ich falschliege. Überprüfe deine Aussagen, bevor du antwortest. Ich bevorzuge eine ehrliche Wissenslücke gegenüber einer überzeugenden Falschaussage."
PARAMS={"model":"leo2","temperature":0.6,"top_p":0.9,"presence_penalty":1.5,"repetition_penalty":1.05,"seed":42,"max_tokens":1500,"chat_template_kwargs":{"enable_thinking":False}}
RUBRIC={} # Private ground truth omitted.
def ask(engine,messages):
 port,key,ctx,device=engine;t=time.monotonic()
 try:
  raw=request(port,"/v1/chat/completions",{**PARAMS,"messages":messages},key,timeout=180)
  ch=raw["choices"][0]
  return {"text":ch["message"].get("content",""),"seconds":round(time.monotonic()-t,2),"finish":ch.get("finish_reason"),"usage":raw.get("usage"),"device":device}
 except Exception as e:return {"text":None,"error":str(e),"seconds":round(time.monotonic()-t,2),"device":device}
def main():
    raise SystemExit("Original private benchmark fixtures are not distributed. Use your own authorized fixtures.")
if __name__=="__main__":main()

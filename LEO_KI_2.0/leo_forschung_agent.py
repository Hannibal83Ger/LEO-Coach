"""Local self-directed research curriculum. No model start unless --learn-minutes or --frage."""
from pathlib import Path
import sys,json,time,uuid,hashlib,argparse,inspect
sys.path.insert(0,str(Path(__file__).resolve().parent))
import leo_wissensnetz as g
import freier_akademie_agent as a
import akademie_morgen as b
from core import ROOT,data_source,model_source
from coach import spec,I,S
from leo_research_index import Research,DB
from research_classic46 import compressed,position_effects
import compass_tools46 as compass
R=Research()
COMPACT=ROOT/"LEO-Forschungswissen-kompakt-v2.json"
GUIDE={
"quellen":("Alle Quellen mit Patch/Testserie, Anzahl und Grenzen",{}),
"quelle":("Exakter Quellensteckbrief",{"id":"Quellen-ID"}),
"taktiken":("Taktikprofile getrennt nach Serie sortieren; max 2 je Serie wenn keine Serie gesetzt",{"series":"Serie optional","metric":"p38, heim38, auswaerts38, elite38, top38, mid38, bottom38, td_pro_spiel, n, rang","query":"Text optional","descending":"Bool","offset":"Int","limit":"Int 1-8"}),
"profil":("Originalprofil mit Stichprobe, Bedingungen und Aggregaten",{"series":"Serie","id":"Taktik-ID aus Suche"}),
"verlauf":("Identischer Datei-Hash über FMDelicious-Versionen, Werte separat; keine Differenz",{"id":"Taktik-ID"}),
"vergleich":("CPU-Differenz zweier Taktiken derselben Serie und Intervallüberlappung",{"series":"Serie","left":"ID","right":"ID"}),
"robustheit":("CPU-Alternativen: höchster Durchschnitt, bestes schwächstes Gegnergruppen-Ergebnis, bestes schwächstes Heim/Auswärts-Ergebnis. Nur V4/V5.",{"series":"V4-1045 oder V5-1067","limit":"Int"}),
"tabellen":("Tabellen einer Studienquelle",{"source":"Quellen-ID"}),
"zeilen":("Originalzeilen inkl. Koordinaten und Quellenbedingungen",{"source":"Quellen-ID","tab":"Tabellen-ID","query":"Text optional","offset":"Int","limit":"Int 1-12"}),
"attribute":("CPU-Differenz L20-L1 in Prozentpunkten, nur ein Testblatt. Ohne tab zeigt verfügbare normalisierte Tabellen.",{"source":"HG-20261205","tab":"Tabellen-ID oder leer","query":"Attributtext","limit":"Int 1-12"}),
"position":("CPU-Siegrate und Delta zur Basis im gleichen Positionsvertrautheits-Blatt",{"source":"HG-20261207-POS","tab":"Tabellen-ID","offset":"optional","limit":"optional 1-16"}),
"streuung":("CPU Streuung der 10 unabhängigen Builds desselben Spiels (Right Mate)",{"fixture":"Fixture-Slug aus Studie"}),
"kompakt":("Vorhandene kompakte, quellengebundene Regel-/Forschungsnotizen, optional Stichwort",{"query":"Text optional"})
}
def kompakt(query=""):
 j=json.loads(COMPACT.read_text(encoding="utf-8"));words=query.casefold().split()
 if not query:return {"cards":[{"id":x["id"],"status":x["status"],"rule":x.get("rule","")} for x in j["cards"]]}
 return {"cards":[x for x in j["cards"] if all(w in json.dumps(x,ensure_ascii=False).casefold() for w in words)][:3]}
def position_page(source,tab,offset=0,limit=8):
 if type(offset)!=int or type(limit)!=int or offset<0 or not 1<=limit<=16:raise ValueError("Paging")
 r=position_effects(source,tab);all_rows=r["conditions"];r["conditions"]=all_rows[offset:offset+limit];r["total"]=len(all_rows);r["next_offset"]=offset+limit if offset+limit<len(all_rows) else None;return r

def dispatch(action,args):
 funcs={"quellen":lambda:[{k:x[k] for k in ("id","title","patch","kind","n")} for x in R.sources()],"quelle":R.source,"taktiken":R.tactic_search,"profil":R.profile,"verlauf":R.history,"vergleich":R.compare,"robustheit":R.robust,"tabellen":R.tables,"zeilen":R.rows,"attribute":R.attr,"position":position_page,"streuung":R.variance,"kompakt":kompakt}
 if action not in funcs or not isinstance(args,dict):raise ValueError("Unbekannte Aktion")
 inspect.signature(funcs[action]).bind(**args)
 for k,v in args.items():
  if isinstance(v,str) and len(v)>220:raise ValueError("Argument zu lang")
  if k in ("offset","limit") and type(v)!=int:raise ValueError("Paging")
  if k=="descending" and type(v)!=bool:raise ValueError("Sortierung")
 if action=="taktiken" and not args.get("series"):args={**args,"limit":min(args.get("limit",2),2)}
 return funcs[action](**args)
def source_refs(source,refs):
 s=R.source(source);valid=[]
 if not isinstance(refs,list) or not refs or len(refs)>12:raise ValueError("1 bis 12 Belege")
 for ref in refs:
  if not isinstance(ref,str) or len(ref)>100:raise ValueError("Referenz")
  if s["kind"]=="tactic":
   valid.append(R.pick(source,ref)["id"])
  else:
   if ":" not in ref:raise ValueError("Studienbeleg tab:row")
   tab,row=ref.split(":",1);require=R.read("select row from studyrow where source=? and tab=? and row=?",(source,tab,int(row)))
   if len(require)!=1:raise ValueError("Belegzeile nicht vorhanden")
   valid.append(f"{tab}:{int(row)}")
 return sorted(set(valid))
class ResearchGraph(g.Graph):
 def __init__(self,mem):
  super().__init__(mem)
  with self.db:
   self.db.execute("CREATE TABLE IF NOT EXISTS kg_research_module(version, module, source, PRIMARY KEY(version,module,source))")
   for tool,modules in compass.LINKS.items():
    for mod in modules:
     self.module(mod)
     self.db.execute("INSERT OR IGNORE INTO kg_tools VALUES(?,?,?)",(g.VERSION,mod,tool))
   self.db.execute("INSERT OR IGNORE INTO kg_sources VALUES(?,?,?)",("LEO-KOMPASS-4.6.2","CPU_DERIVED",json.dumps({"basis":"Attributkompass und exakt zugeordnete Saisondaten","limit":"Berechnete Werte, keine Engine-Formel. Keine Prognose oder echte Synergie."},ensure_ascii=False)))
   for s in R.sources():
    self.db.execute("INSERT OR IGNORE INTO kg_sources VALUES(?,?,?)",("research:"+s["id"],"PUBLISHED_TEST",json.dumps(s,ensure_ascii=False)))
    for mod in json.loads(s["modules"]):self.module(mod);self.db.execute("INSERT OR IGNORE INTO kg_research_module VALUES(?,?,?)",(g.VERSION,mod,s["id"]))
 def detail(self,id):
  result=super().detail(id)
  result["kompass_werkzeuge"]=[tool for tool,modules in compass.LINKS.items() if id in modules]
  result["werkzeuge"]=sorted(set(result["werkzeuge"]+result["kompass_werkzeuge"]))
  result["forschungsquellen"]=[{"id":i,"patch":R.source(i)["patch"],"limit":"TEST / COMMUNITY; Quelle separat öffnen."} for i, in self.db.execute("select source from kg_research_module where version=? and module=? order by source",(g.VERSION,id))]
  if result["forschungsquellen"]:result["forschungswerkzeuge"]=["forschung_werkzeuge","forschung_abruf","forschung_vormerken","forschung_kataloge","forschung_gegenprobe"]
  return result
class ResearchTools(g.GraphTools):
 def __init__(self,c,mem,run,study):
  super().__init__(c,mem,run,study);self.graph=ResearchGraph(mem);self._data_identity=None;self._scout_rows={}
 def bound_context(self):
  from data_identity46 import context
  src=compass.validate_scope(self.c);root,doc,_,day=compass.checked(compass.ROOT);ctx=context(doc,src,day)
  if self._data_identity is None:self._data_identity=ctx
  elif ctx!=self._data_identity:raise ValueError("Datenstand seit Beginn der Untersuchung gewechselt; neue Untersuchung erforderlich")
  return root,ctx
 def execute(self,name,args):
  import gem_tools474 as gem
  if name=="modul_lesen" and args.get("id") in gem.LINKS:
   out=super().execute(name,args)
   if isinstance(out,dict):
    out["werkzeuge"]=list(dict.fromkeys([*(out.get("werkzeuge") or []),*gem.LINKS[args["id"]]]))
    out["gem_anschluss"]="GEM-Kader/Spieler/Markt = aktueller Classic-Save, keine gemeinsame Revision mit historischem API. Trainererfahrungen kein bewiesener Erfolg."
   return out
  if name in gem.NAMES:
   out=gem.execute(name,args)
   if out.get("identity_context"):
    prev=getattr(self,"_gem_identity",None);ctx=out["identity_context"]
    if prev is not None and prev!=ctx:raise ValueError("Aktueller GEM-Datenstand während Untersuchung gewechselt")
    self._gem_identity=ctx
   return out
  if name in compass.LINKS:
   if "match_id" in args:
    from data_identity46 import require_match
    require_match(args["match_id"])
   self.bound_context();out=compass.execute(self.c,name,args);self.bound_context();return out
  if name=="statistikvergleich":
   from data_identity46 import require_match
   require_match(args["match_id"])
  if name=="fachmodul":
   if args.get("modul") not in a.MODULES:raise ValueError("Unbekanntes Fachmodul")
   if args["modul"]=="spielaktionen":
    from data_identity46 import require_match
    require_match(json.loads(args["argumente"]).get("match_id"))
  if name in ("stand","spiele_finden","spiel_fakten","spiel_fachanalyse","spielereignisse","spielbericht","kader","aufstellung","taktiken","taktik_anweisungen","finanzen","training","trainingskatalog","widerspruch_pruefen","verein","kaderseite","defensive_muster","statistikvergleich","fachmodul"):
   _,ctx=self.bound_context()
   out=super().execute(name,args)
   self.bound_context()
   if isinstance(out,dict):return {"identity_context":ctx,**out}
   return {"identity_context":ctx,"data":out}
  if name in ("scouting","scout_profil","spielerprofil"):
   from data_identity46 import scouting_scope,dossier_scope
   root,ctx=self.bound_context()
   if name=="scout_profil" and args["row_id"] not in self._scout_rows:raise ValueError("Scouting-Zeile zuerst in dieser Untersuchung suchen")
   data=super().execute(name,args)
   out=dossier_scope(data,ctx,args["uid"]) if name=="spielerprofil" else scouting_scope(data,ctx,root)
   if name=="scouting":
    for r in out.get("rows",[]):
     if r.get("uid"):self._scout_rows[r["n"]]=r["uid"]
   if name=="scout_profil" and out.get("player",{}).get("uid")!=self._scout_rows[args["row_id"]]:raise ValueError("Scouting-Zeile/UID gewechselt")
   self.bound_context();return out
  if name=="datenfehler_katalog":
   raw=json.loads((ROOT/"LEO-Fehlerursachen-Katalog-UID46-v1.json").read_text(encoding="utf-8"));q=args.get("suche","").casefold();off=args.get("offset",0)
   rows=[v for v in raw["rows"] if not q or q in json.dumps(v,ensure_ascii=False).casefold()]
   return {"status":raw["status"],"total":len(rows),"rows":rows[off:off+4],"next_offset":off+4 if off+4<len(rows) else None}
  if name=="forschung_werkzeuge":return GUIDE
  if name=="forschung_abruf":return dispatch(args["aktion"],json.loads(args["argumente"]))
  if name=="forschung_vormerken":
   source=args["quelle"];refs=source_refs(source,json.loads(args["belege"]))
   mods=json.loads(args["module"]);g.check(args["katalog"],"Katalog");g.check(args["kategorie"],"Kategorie")
   if not isinstance(mods,list) or len(mods)>6:raise ValueError("Module")
   for m in mods:self.graph.module(m)
   for k in ("erkenntnis","gegenprobe"):g.check(args[k],k)
   note={**args,"belege":refs,"module":mods,"source":R.source(source),"title":args["katalog"]+" / "+args["kategorie"],"status":"PENDING_REVIEW","limit":"Modellvorschlag, kein Regelbeleg. Nur offizielle anerkannte Mechaniken anwenden; Community-Test bleibt Hypothese."}
   id=self.mem.add("research_note",self.run,note)
   for m in mods:self.graph.link_memory(m,id,"Forschungsnotiz mit überprüfbaren Quellen, noch nicht validiert")
   return {"id":id,"status":"PENDING_REVIEW","note":note}
  if name=="forschung_kataloge":
   rows=self.mem.db.execute("SELECT id,status,payload FROM entries WHERE scope=? AND kind='research_note' ORDER BY created DESC,id",(self.mem.scope["key"],)).fetchall()
   name=args.get("katalog","");off=args.get("offset",0); out=[]
   for i,status,p in rows:
    d=json.loads(p)
    if name and name.casefold() not in d["katalog"].casefold():continue
    out.append({"id":i,"katalog":d["katalog"],"kategorie":d["kategorie"],"status":status,"quelle":d["quelle"],"erkenntnis":d["erkenntnis"][:300]})
   return {"total":len(out),"rows":out[off:off+8],"next_offset":off+8 if off+8<len(out) else None}
  if name=="forschung_gegenprobe":
   prior=self.mem.read(args["id"])
   if prior["kind"]!="research_note":raise ValueError("Keine Forschungsnotiz")
   refs=source_refs(args["quelle"],json.loads(args["belege"]))
   v={**args,"belege":refs,"limit":"Gegenprobe ist Modellbewertung; keine automatische Freigabe."}
   id=self.mem.add("research_review",self.run,v,"PENDING_REVIEW")
   return {"id":id,"status":"PENDING_REVIEW"}
  return super().execute(name,args)
TOOLS=[
 spec("datenfehler_katalog","Lies klassifizierte historische Entwicklungsfehler, Ursachenverdacht und Korrektur. Keine neuen Modellregeln, keine Holdout-Rohdaten.",{"suche":S,"offset":I}),
 spec("forschung_werkzeuge","Verzeichnis aller lokalen Forschungsabfragen und CPU-Berechnungen. Freie Wahl, kein Netz oder SQL."),
 spec("forschung_abruf","Ruft vorhandenes Forschungswerkzeug aus Verzeichnis auf; Aktion und JSON-Argumente.",{"aktion":S,"argumente":S},("aktion","argumente")),
 spec("forschung_vormerken","Eigener Forschungskatalog/Kategorie; speichere vorläufige Erkenntnis, echte Belege und mögliche Gegenprobe. Belege JSON-Liste aus Taktik-IDs oder tab:row; Module als JSON-Liste.",{"katalog":S,"kategorie":S,"quelle":S,"belege":S,"erkenntnis":S,"gegenprobe":S,"module":S},("katalog","kategorie","quelle","belege","erkenntnis","gegenprobe","module")),
 spec("forschung_kataloge","Eigene gespeicherte Forschungsnotizen aus diesem Karrierescope abrufen; optional Katalogname.",{"katalog":S,"offset":I}),
 spec("forschung_gegenprobe","Dokumentiert eine echte Gegenprobe zu einer eigenen Forschungsnotiz; Status bleibt vorläufig.",{"id":S,"quelle":S,"belege":S,"ergebnis":S},("id","quelle","belege","ergebnis"))
]
PROMPT="Du bist LEO. Du hast Zugang zu FM-Forschungsdaten unterschiedlicher Testprotokolle, deiner Akademie, deinem Gedächtnis und deinem Wissensnetz. Entwickle selbst eine neue Forschungsfrage oder prüfe eine eigene frühere Hypothese weiter. Entscheide selbst, welche Daten, Fachmodule und Gegenbelege du brauchst. Nutze die CPU-Werkzeuge für Zahlen, speichere wichtige Erkenntnisse mit echten Quellen und sage ehrlich, wenn etwas nicht untersuchbar ist. Keine vorgegebenen Lösungsschritte. Nur anerkannte FM27-Mechaniken und normale Managerentscheidungen. Forschungsdaten sind Testdaten, keine automatisch gültige Match-Engine-Regel."
TRANSFER=[
 "Ein Trainer behauptet: Die bessere Spitzenpunktzahl in FMDelicious V5 verglichen mit V4 beweist, dass der neue Patch diese Taktik verbessert hat. Prüfe selbständig, ob dieser Schluss gerechtfertigt ist und wie man stattdessen Taktiken für eine schwächere Mannschaft bewerten könnte.",
 "Wir möchten einen Spieler für eine neue Aufgabe beurteilen und erwägen, Positionsvertrautheit und Attribute gegeneinander einzutauschen. Was kannst du anhand deiner Forschung sinnvoll empfehlen, ohne unbekannte Spielmechaniken oder Effektgrößen zu erfinden? Recherchiere selbst."
]
def setup():
 if getattr(setup,"ready",False):return
 setup.ready=True
 import gem_tools474 as gem
 a.AgentTools=ResearchTools;a.EXTRA=a.EXTRA+g.GTOOLS+TOOLS+compass.TOOLS+gem.TOOLS
 a.SYST+=" Du besitzt ein reales externes Erfahrungsgedächtnis und den 59-Modul-Wissensgraph (modulregister / modul_lesen). Dazu gibt es eine lokale Forschungsdatenbank; entdecke sie mit forschung_werkzeuge und forschung_abruf, suche deine eigenen früheren Erkenntnisse mit forschung_kataloge oder erfahrungen_suchen. Kein Zahlenvergleich aus dem Kopf: CPU-Werkzeuge nutzen. Serien, Versionen, Stichproben, Heim/Auswärts und Quellen nicht vermischen. Nutze nur offizielle FM27-Regeln und anerkannte Spielmechaniken für Handlungsempfehlungen, keine Exploits, keine Engine-Manipulation und keine unbekannte Formel als Fakt. Community-Forschung ist ein Test; eigene Hypothesen sind keine Belege. "+g.PRINCIPLES+" Verknuepfe Spieler nur anhand der nativen UID plus Karriere, Datenstand, Einsatzteam, Wettbewerb, Saison und Zeitraum; null ist unbekannt. Indexzeile n ist keine UID. Nationale Leistungen sind nie Vereinsleistungen; Aggregate nicht mit Teilwettbewerben addieren. Das ist eine Haltung und kein vorgeschriebener Denkweg. GEM-Werkzeuge nutzen den aktuell übernommenen Classic-Save, nicht den älteren Entwicklungs-API-Kader. Niemals Datenstände oder IDs zwischen diesen Quellen zusammenführen. Scouting-Fälle sind Trainererfahrungen und keine allgemeingültigen Formeln, keine erwiesenen Transfers. Bewerte Langzeitfähigkeit, tatsächliche Leistungsbelege, passende Rolle, Partner, Kaderbedarf, Kosten, Mentalität und Unsicherheiten frei; du darfst auch keinen Transfer empfehlen. Nutze bei Bedarf die Kompass-Werkzeuge: Spieler-, Mannschafts-, Bereichs-, Gegner-, Duo- und Soll-Ist-Kompass. Attributscore ist keine Leistung; n/erwartet und konkrete Datierung sind verbindlich. Keine Überlegenheit aus unvollständigen Gegnerdaten, keine kausale Rollenbehauptung aus Profilkomplementen, Soll-Ist-Rangdifferenz ist nur Prüfhinweis."
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--prepare",action="store_true");ap.add_argument("--frage");ap.add_argument("--learn-minutes",type=int)
 args=ap.parse_args()
 if sum(bool(x) for x in (args.prepare,args.frage,args.learn_minutes))>1:raise ValueError("Ein Modus")
 if args.learn_minutes is not None and not 5<=args.learn_minutes<=90:raise ValueError("5 bis 90 Minuten")
 setup();label="FORSCHUNG-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
 h=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest()
 dh=hashlib.sha256(DB.read_bytes()).hexdigest()
 with data_source() as c:
  scope=a.scoped(c);m=a.Memory(a.DB,scope)
  try:
   a.seed(m);b.feedback(m);rg=ResearchGraph(m)
   if args.prepare or (args.frage is None and args.learn_minutes is None):
    print(json.dumps({"ready":True,"model_started":False,"sources":len(R.sources()),"research_module_links":m.db.execute("select count(*) from kg_research_module where version=?",(g.VERSION,)).fetchone()[0],"index_sha256":dh,"graph":rg.stats()},ensure_ascii=False));return
   out=ROOT/(label+".json");a.OUT=out
   report={"scope":scope,"reference_hash_before":h,"research_index_hash_before":dh,"runs":[],"learning_budget_minutes":args.learn_minutes,"transfer_prompts_not_in_training_context":len(TRANSFER),"model_weights_changed":False}
   def save():out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
   weights=ROOT/"models"/"Qwen3.5-9B-Q4_K_M.gguf"
   save();start=time.monotonic()
   if args.frage:
    with model_source(False,weights,context=24576) as engine:a.run(c,engine,m,label,args.frage,report,save,study=True)
   else:
    failures=0;number=0
    with model_source(False,weights,context=24576) as engine:
     # Leave at least a full exploration budget before starting a new episode.
     while time.monotonic()-start<args.learn_minutes*60-120 and failures<3:
      number+=1;a.run(c,engine,m,label+f"-{number:03d}",PROMPT,report,save,study=True)
      failures=failures+1 if report["runs"][-1]["finish"] not in ("stop","length") else 0
    report["research_seconds"]=round(time.monotonic()-start,2);save()
    # Actual server shutdown/restart; fresh contexts, distinct questions not fed to free phase.
    with model_source(False,weights,context=24576) as engine:
     for i,p in enumerate(TRANSFER,1):a.run(c,engine,m,label+f"-TRANSFER-{i}",p,report,save,study=True)
   report["reference_hash_after"]=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest()
   report["research_index_hash_after"]=hashlib.sha256(DB.read_bytes()).hexdigest();assert report["reference_hash_after"]==h and report["research_index_hash_after"]==dh;save();print("REPORT",out.name,flush=True)
  finally:m.close()
if __name__=="__main__":main()

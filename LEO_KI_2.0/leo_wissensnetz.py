"""SQLite module knowledge graph and freely exploring LEO agent. Test stand only."""
from pathlib import Path
import sys,json,time,uuid,hashlib,argparse
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parent))
import freier_akademie_agent as a
import akademie_morgen as b
from core import ROOT,data_source,model_source
from coach import spec,I,S
CATALOG=ROOT/"LEO-Modulregister-v1.json"
VERSION="LEO-Wissensnetz-v1"
GLOBAL="GLOBAL_ORIENTATION"
STATES=("BELEGT","BERECHNET","HYPOTHESE","IN PRÜFUNG","WIDERLEGT","NICHT UNTERSUCHBAR")
PRINCIPLES="Beobachten → Vergleichen → Überprüfen → Schlussfolgern → Anwenden → Weiterentwickeln → Selbstkorrektur. Effektivität vor Stil vor Individualität. Kopf wie ein Rechenzentrum, Augen wie Heatmaps."
GROUPS={"0":"Grundmodule","1":"Taktische Intelligenz","2":"Spielanalyse","3":"Spieler und Mannschaft","4":"Training","5":"Scouting und Vereinsführung","6":"FM-spezifisches Wissen"}
def now():return datetime.now(timezone.utc).isoformat()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()[:24]
def check(s,name):
 if not isinstance(s,str) or not s.strip() or len(s)>1200:raise ValueError(name+" ungültig")
 return s.strip()
def load():
 if not CATALOG.exists():
  rows=[]
  for i in range(1,5):rows.extend(json.loads((ROOT/f"Modulregister-Teil-{i}-v1.json").read_text(encoding="utf-8")))
  with CATALOG.open("x",encoding="utf-8") as file:json.dump({"version":VERSION,"source":"Trainer freigegebenes Astra-Dokument vom 22.12.2026","principles":PRINCIPLES,"modules":rows},file,ensure_ascii=False,indent=2)
 return json.loads(CATALOG.read_text(encoding="utf-8"))["modules"]
class Graph:
 def __init__(self,mem,rows=None):
  self.mem=mem;self.db=mem.db;self.scope=mem.scope["key"];self.rows=rows if rows is not None else load()
  if self.scope==GLOBAL:raise ValueError("Karrierescope")
  self.db.executescript("""
  CREATE TABLE IF NOT EXISTS kg_version(version TEXT PRIMARY KEY,digest TEXT NOT NULL,created TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS kg_modules(version TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,grp TEXT NOT NULL,availability TEXT NOT NULL,profile TEXT NOT NULL,PRIMARY KEY(version,id));
  CREATE TABLE IF NOT EXISTS kg_tools(version TEXT NOT NULL,module TEXT NOT NULL,tool TEXT NOT NULL,PRIMARY KEY(version,module,tool));
  CREATE TABLE IF NOT EXISTS kg_cards(version TEXT NOT NULL,module TEXT NOT NULL,card TEXT NOT NULL,PRIMARY KEY(version,module,card));
  CREATE TABLE IF NOT EXISTS kg_sources(id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS kg_edges(id TEXT PRIMARY KEY,version TEXT NOT NULL,scope TEXT NOT NULL,origin TEXT NOT NULL,a TEXT NOT NULL,b TEXT NOT NULL,statement TEXT NOT NULL,status TEXT NOT NULL,source TEXT NOT NULL,created TEXT NOT NULL);
  CREATE INDEX IF NOT EXISTS kg_edges_scope ON kg_edges(version,scope,a,b);
  CREATE TABLE IF NOT EXISTS kg_edge_events(id TEXT PRIMARY KEY,edge TEXT NOT NULL,scope TEXT NOT NULL,actor TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,created TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS kg_experiences(version TEXT NOT NULL,scope TEXT NOT NULL,module TEXT NOT NULL,memory_id TEXT NOT NULL,relation TEXT NOT NULL,created TEXT NOT NULL,PRIMARY KEY(version,scope,module,memory_id));
  """)
  self.seed()
 def seed(self):
  raw=digest(self.rows);prior=self.db.execute("SELECT digest FROM kg_version WHERE version=?",(VERSION,)).fetchone()
  if prior and prior[0]!=raw:raise RuntimeError("Modulregisterversion verändert; neue Version erforderlich")
  ids={x["id"] for x in self.rows}
  if len(self.rows)!=59 or len(ids)!=59:raise ValueError("Register unvollständig")
  with self.db:
   self.db.execute("INSERT OR IGNORE INTO kg_version VALUES(?,?,?)",(VERSION,raw,now()))
   self.db.execute("INSERT OR IGNORE INTO kg_sources VALUES(?,?,?)",("ASTRA-MODULE","CONCEPTUAL",canonical({"title":"Vom Trainer freigegebenes modulares Wissens- und Verknüpfungssystem","scope":"Konzeptionelle Orientierung, keine empirischen Fußballbelege"})))
   for x in self.rows:
    self.db.execute("INSERT OR IGNORE INTO kg_modules VALUES(?,?,?,?,?,?)",(VERSION,x["id"],x["name"],x["id"][1],x["status"],canonical(x)))
    self.db.executemany("INSERT OR IGNORE INTO kg_tools VALUES(?,?,?)",[(VERSION,x["id"],t) for t in x["tools"]])
    self.db.executemany("INSERT OR IGNORE INTO kg_cards VALUES(?,?,?)",[(VERSION,x["id"],t) for t in x["cards"]])
    targets=set(x["edges"])
    if x.get("links") in ("Alle Module","Alle Fachmodule"):targets|={i for i in ids if i!=x["id"] and (x["links"]=="Alle Module" or i[1]!="0")}
    for y in sorted(targets):
     if y not in ids or y==x["id"]:raise ValueError("Ungültige Verknüpfung")
     aa,bb=sorted([x["id"],y]);edge=digest([VERSION,GLOBAL,aa,bb,"orientation"])
     self.db.execute("INSERT OR IGNORE INTO kg_edges VALUES(?,?,?,?,?,?,?,?,?,?)",(edge,VERSION,GLOBAL,"ORIENTIERUNG",aa,bb,"Fachliche Nachbarschaft zur freien Recherche; keine Kausalbehauptung.","HYPOTHESE","ASTRA-MODULE",now()))
 def module(self,i):
  r=self.db.execute("SELECT profile FROM kg_modules WHERE version=? AND id=?",(VERSION,i)).fetchone()
  if not r:raise ValueError("Unbekannte Modul-ID")
  return json.loads(r[0])
 def list(self,search=""):
  terms=search.casefold().split();groups={}
  for x in self.rows:
   hay=(x["id"]+" "+x["name"]+" "+x["task"]+" "+x["data"]).casefold()
   if terms and not all(t in hay for t in terms):continue
   st={"VORHANDEN":"V","TEILWEISE":"T","FEHLT":"F"}[x["status"]]
   groups.setdefault(x["id"][1],[]).append(x["id"]+" "+x["name"]+" ["+st+"]")
  return {"gruppen":{GROUPS[g]:"; ".join(xs) for g,xs in groups.items()},"legende":"V=Grundfunktion vorhanden; T=Teilabdeckung; F=Fähigkeit fehlt, Hilfsdaten ggf. vorhanden. Keine Aussage über fachliche Abnahme.","prinzip":PRINCIPLES,"hinweis":"Wähle selbst, welche Steckbriefe oder Werkzeuge du brauchst."}
 def detail(self,i):
  x=self.module(i)
  e=self.db.execute("SELECT DISTINCT CASE WHEN a=? THEN b ELSE a END FROM kg_edges WHERE version=? AND scope IN (?,?) AND (a=? OR b=?) ORDER BY 1",(i,VERSION,GLOBAL,self.scope,i,i)).fetchall()
  notes=self.db.execute("SELECT memory_id,relation FROM kg_experiences WHERE version=? AND scope=? AND module=? ORDER BY created DESC LIMIT 8",(VERSION,self.scope,i)).fetchall()
  return {"id":i,"name":x["name"],"aufgabe":x["task"],"funktionsstatus":x["status"],"daten":x["data"],"werkzeuge":x["tools"],"wissenskarten":x["cards"],"nachbarn":[k[0] for k in e],"voraussetzungen":"Aktiven Karrierescope, Datum und Spielzuordnung prüfen; Werkzeugargumente gemäß Katalog.","grenzen":x["limit"],"fehlerquellen":x["limit"],"erfahrungen":[{"memory_id":k,"relation":v,"status":self.mem.read(k)["status"]} for k,v in notes],"offene_forschungsfrage":"Welche der genannten Grenzen lässt sich mit vorhandenen Belegen prüfen? Eigene Frage frei wählen.","eigene_verbindungen":self.edges(i,0,own=True)["rows"],"hinweis":"Nachbarschaft ist kein vorgeschriebener Denkweg oder Beweis."}
 def edges(self,i="",offset=0,own=False):
  if i:self.module(i)
  if type(offset)!=int or not 0<=offset<=10000:raise ValueError("Offset")
  sql="SELECT id,origin,a,b,statement,status,source FROM kg_edges WHERE version=? AND scope IN (?,?) AND (?='' OR a=? OR b=?)"
  if own:sql+=" AND scope=?"
  args=(VERSION,GLOBAL,self.scope,i,i,i)+((self.scope,) if own else ())
  rows=self.db.execute(sql+" ORDER BY CASE origin WHEN 'LEO' THEN 0 ELSE 1 END,a,b,id",args).fetchall()
  return {"total":len(rows),"offset":offset,"next_offset":offset+8 if offset+8<len(rows) else None,"rows":[dict(zip(("id","origin","von","zu","aussage","status","quelle"),r)) for r in rows[offset:offset+8]]}
 def edge(self,i):
  r=self.db.execute("SELECT id,origin,a,b,statement,status,source,scope FROM kg_edges WHERE version=? AND id=? AND scope IN (?,?)",(VERSION,i,GLOBAL,self.scope)).fetchone()
  if not r:raise ValueError("Keine solche Verbindung in deinem Scope")
  events=self.db.execute("SELECT actor,kind,payload,created FROM kg_edge_events WHERE edge=? AND scope=? ORDER BY created,id",(i,self.scope)).fetchall()
  return {**dict(zip(("id","origin","von","zu","aussage","status","quelle","scope"),r)),"verlauf":[{"actor":v[0],"kind":v[1],"details":json.loads(v[2]),"date":v[3]} for v in events[-8:]],"hinweis":"Nur menschlich oder unabhängig geprüfte Quellen rechtfertigen Freigabe. Eigene Aussagen sind kein Beweis."}
 def propose(self,aa,bb,statement,source,run):
  self.module(aa);self.module(bb)
  if aa==bb:raise ValueError("Selbstverbindung unzulässig")
  statement=check(statement,"Aussage");source=check(source,"Belegideen")
  edge=digest([VERSION,self.scope,aa,bb,statement])
  with self.db:
   self.db.execute("INSERT OR IGNORE INTO kg_edges VALUES(?,?,?,?,?,?,?,?,?,?)",(edge,VERSION,self.scope,"LEO",aa,bb,statement,"HYPOTHESE","MODEL_CLAIM",now()))
   self.event(edge,"LEO","VORSCHLAG",{"run":run,"genannte_belege":source,"proof":"nicht unabhängig geprüft"},commit=False)
  return self.edge(edge)
 def event(self,i,actor,kind,payload,commit=True):
  k=digest([self.scope,i,actor,kind,payload])
  self.db.execute("INSERT OR IGNORE INTO kg_edge_events VALUES(?,?,?,?,?,?,?)",(k,i,self.scope,actor,kind,canonical(payload),now()))
  if commit:self.db.commit()
  return k
 def test_note(self,i,probe,result,refs,suggested,run):
  e=self.edge(i)
  if e["scope"]!=self.scope or e["origin"]!="LEO":raise ValueError("Nur eigene Karrierehypothesen prüfbar; Orientierung bleibt unverändert")
  if suggested not in STATES:raise ValueError("Status unbekannt")
  for k,v in (("probe",probe),("result",result),("refs",refs)):check(v,k)
  with self.db:
   self.event(i,"LEO","PRUEFVORSCHLAG",{"run":run,"probe":probe,"result":result,"genannte_quellen":refs,"vorgeschlagen":suggested,"proof":"nicht unabhängig geprüft"},commit=False)
   if e["status"] in ("HYPOTHESE","IN PRÜFUNG"):self.db.execute("UPDATE kg_edges SET status='IN PRÜFUNG' WHERE id=? AND scope=?",(i,self.scope))
  return self.edge(i)
 def human_review(self,i,status,refs,reason):
  e=self.edge(i)
  if e["scope"]!=self.scope or e["origin"]!="LEO" or status not in STATES:raise ValueError("Status oder Scope ungültig")
  for k,v in (("refs",refs),("reason",reason)):check(v,k)
  with self.db:
   self.event(i,"HUMAN","REVIEW",{"status":status,"quellen":refs,"begruendung":reason},commit=False)
   self.db.execute("UPDATE kg_edges SET status=? WHERE id=? AND scope=?",(status,i,self.scope))
  return self.edge(i)
 def link_memory(self,i,mid,relation):
  self.module(i);learned=self.mem.read(mid);relation=check(relation,"Relation")
  with self.db:self.db.execute("INSERT OR IGNORE INTO kg_experiences VALUES(?,?,?,?,?,?)",(VERSION,self.scope,i,mid,relation,now()))
  return {"module":i,"memory_id":mid,"status":learned["status"],"hinweis":"Verknüpfung ist kein Beweis."}
 def stats(self):
  return {"modules":self.db.execute("SELECT count(*) FROM kg_modules WHERE version=?",(VERSION,)).fetchone()[0],"availability":dict(self.db.execute("SELECT availability,count(*) FROM kg_modules WHERE version=? GROUP BY availability",(VERSION,)).fetchall()),"orientation_edges":self.db.execute("SELECT count(*) FROM kg_edges WHERE version=? AND scope=?",(VERSION,GLOBAL)).fetchone()[0],"career_edges":dict(self.db.execute("SELECT status,count(*) FROM kg_edges WHERE version=? AND scope=? GROUP BY status",(VERSION,self.scope)).fetchall()),"module_tool_links":self.db.execute("SELECT count(*) FROM kg_tools WHERE version=?",(VERSION,)).fetchone()[0],"module_card_links":self.db.execute("SELECT count(*) FROM kg_cards WHERE version=?",(VERSION,)).fetchone()[0]}
GTOOLS=[
 spec("modulregister","Kompakte Übersicht des Wissensnetzes mit Modul-IDs und Funktionsstatus. Optional freier Suchbegriff, keine vorgeschriebenen Schritte.",{"suche":S}),
 spec("modul_lesen","Steckbrief eines Fachmoduls mit echten Werkzeugnamen, Karten, Nachbarn, Datenlücken und Erfahrungen.",{"id":S},("id",)),
 spec("verbindungen_suchen","Listet optionale Nachbarschaften und eigene Hypothesen mit Status, pro Modul oder alle; Seite via Offset.",{"modul":S,"offset":I}),
 spec("verbindung_lesen","Liest genau eine Verbindung und ihren Prüfverlauf; Orientierungsbezüge sind keine Fakten.",{"id":S},("id",)),
 spec("verbindung_vorschlagen","Speichert eine selbst entdeckte, noch ungeprüfte Hypothese zwischen zwei Modul-IDs. Belegideen und Herkunft nennen.",{"von":S,"zu":S,"hypothese":S,"belegideen":S},("von","zu","hypothese","belegideen")),
 spec("verbindung_pruefung","Dokumentiert eigene Prüfung/Gegenprobe, Ergebnis, Quellen und vorgeschlagenen Status. Ungeprüfte Resultate bleiben IN PRÜFUNG.",{"id":S,"gegenprobe":S,"ergebnis":S,"quellen":S,"status":{"type":"string","enum":list(STATES)}},("id","gegenprobe","ergebnis","quellen","status")),
 spec("modul_erfahrung_verknuepfen","Verknüpft einen bereits vorhandenen Erfahrungsgedächtnis-Eintrag desselben Karriere-Scope mit einem Modul, ohne ihn zu validieren.",{"modul":S,"erfahrung_id":S,"bezug":S},("modul","erfahrung_id","bezug")),
]
class GraphTools(b.Tools):
 def __init__(self,c,mem,run,study):
  super().__init__(c,mem,run,study);self.graph=Graph(mem)
 def execute(self,name,args):
  g=self.graph
  if name=="modulregister":return g.list(args.get("suche",""))
  if name=="modul_lesen":return g.detail(args["id"])
  if name=="verbindungen_suchen":return g.edges(args.get("modul",""),args.get("offset",0))
  if name=="verbindung_lesen":return g.edge(args["id"])
  if name=="verbindung_vorschlagen":return g.propose(args["von"],args["zu"],args["hypothese"],args["belegideen"],self.run)
  if name=="verbindung_pruefung":return g.test_note(args["id"],args["gegenprobe"],args["ergebnis"],args["quellen"],args["status"],self.run)
  if name=="modul_erfahrung_verknuepfen":return g.link_memory(args["modul"],args["erfahrung_id"],args["bezug"])
  return super().execute(name,args)
DEFAULT="Erkunde unseren Verein eigenständig. Nutze das neue Wissensnetz so, wie es dir hilft. Entdecke eine für dich interessante fachliche Verbindung, überprüfe sie mit den verfügbaren Daten oder Wissenskarten, suche nach möglichen Gegenbelegen und dokumentiere, was du tatsächlich herausfindest. Die Entscheidung, womit du beginnst und wann du genug weißt, bleibt bei dir."
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--frage",default=DEFAULT);ap.add_argument("--register",action="store_true");ap.add_argument("--modul")
 ap.add_argument("--review-id");ap.add_argument("--status",choices=STATES);ap.add_argument("--quellen");ap.add_argument("--begruendung")
 args=ap.parse_args()
 label="WISSENSNETZ-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
 out=ROOT/(label+".json")
 a.OUT=out;a.AgentTools=GraphTools;a.EXTRA=a.EXTRA+GTOOLS
 a.SYST+=" Du besitzt ein externes Erfahrungsgedächtnis (erfahrungen_suchen, erfahrung_lesen) und ein dauerhaftes Wissensnetz mit 59 Fachmodulen. Das Modulregister und Steckbriefe kannst du bei Bedarf abrufen: Grundmodule M01–08, Taktik M10–19, Spielanalyse M20–29, Spieler und Mannschaft M30–39, Training M40–45, Scouting/Verein M50–58, FM-Wissen M60–65. Entdecke eigene Verbindungen und prüfe sie mit Daten. Konzeptionelle Nachbarschaften sind Orientierung und keine Belege. Deine eigenen Verbindungen sind ungeprüfte Hypothesen; sichere Gegenbelege und Datenlücken. "+PRINCIPLES+" Das ist eine Grundhaltung, kein vorgeschriebener Ablauf. Nutze die verfügbaren Werkzeuge selbst, bevor du nach abrufbaren Daten fragst. Keine Lösung oder Werkzeug-Reihenfolge ist vorgegeben."
 with data_source() as c:
  scope=a.scoped(c);m=a.Memory(a.DB,scope)
  try:
   a.seed(m);b.feedback(m);g=Graph(m)
   if args.register:print(json.dumps(g.list(),ensure_ascii=False,indent=2));return
   if args.modul:print(json.dumps(g.detail(args.modul),ensure_ascii=False,indent=2));return
   if args.review_id:
    if not all((args.status,args.quellen,args.begruendung)):raise ValueError("Manuelle Statusprüfung benötigt Quellen und Begründung")
    print(json.dumps(g.human_review(args.review_id,args.status,args.quellen,args.begruendung),ensure_ascii=False,indent=2));return
   h=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest()
   r={"scope":scope,"graph_version":VERSION,"graph_before":g.stats(),"reference_hash_before":h,"runs":[]}
   def save():out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
   save()
   with model_source(False,ROOT/"models"/"Qwen3.5-9B-Q4_K_M.gguf",context=24576) as engine:
    a.run(c,engine,m,label,args.frage,r,save,study=True)
   r["graph_after"]=g.stats();r["reference_hash_after"]=hashlib.sha256((ROOT/"REFERENZ-9B-v1-20261222.zip").read_bytes()).hexdigest();assert r["reference_hash_after"]==h;save()
   print("REPORT",out.name,flush=True);print(r["runs"][-1].get("answer") or "",flush=True)
  finally:m.close()
if __name__=="__main__":main()

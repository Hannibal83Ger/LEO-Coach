"""Local GEM-to-LEO-KI read-only tool transport (stdin/stdout JSON)."""
from pathlib import Path
from contextlib import closing
import json,sys,sqlite3
sys.path.insert(0,str(Path(__file__).resolve().parent))
import scouting as scouting
from wolke_store import active_scout
from source_plan341 import accepted
from module_sync import committed
from gem_intelligence import Options,adjusted_attributes
from gem_practice473 import PRACTICE,YOUTH,FINISH,LINK,shortlist
from gem_nations474 import REGIONS,load,matches,label
from role_panel import natural
from league_reference471 import ref_context,squad_context,squad_compare
ROOT=Path(__file__).resolve().parents[3]/"LEO-Coach-4.7-Klassik"/"Backend"/"Daten"
BASE=ROOT.parents[2]
# FIXED project data; no arbitrary filename from tool arguments.
CASE_FILE=BASE/"Daten"/"LEO-GEM-Lernfaelle.jsonl"
FIELDS=("decisions","anticipation","composure","concentration","offtheball","positioning","teamwork","workrate","professionalism","determination","ambition","consistency","importantmatches","pressure","injuryproneness","acceleration","pace","strength","stamina","balance","agility","naturalfitness","finishing","passing","vision","firsttouch","technique","dribbling","crossing","heading","jumpingreach","tackling","marking","reflexes","handling","aerialreach")
def connect():
 d=sqlite3.connect((ROOT/"Scouting.sqlite").resolve().as_uri()+"?mode=ro",uri=True,timeout=12);d.row_factory=sqlite3.Row;d.execute("PRAGMA query_only=ON");return d
def scope(db):
 src=active_scout(ROOT,db);doc=accepted(ROOT);state=committed(ROOT,db,allow_inherited_read=True)
 if not src or not state or state[0]!=src or Path(state[1]).resolve()!=Path(doc["source"]["file"]).resolve():raise ValueError("Keine gebundene aktuelle GEM-Revision")
 stat=json.loads(db.execute("select stats from sources where id=?",(src,)).fetchone()[0])
 return {"career_key":stat["loc"],"source_revision":src,"data_day":doc["source"]["game_date"],"build":doc["source"]["build"],"club_uid":doc["team"]["club_uid"],"team_uid":doc["team"]["team_id"],"scope":"Aktueller LEO-Classic-Save, NICHT der historische KI-Entwicklungskatalog"}
def integer(args,key,lo,hi,default=None):
 v=args.get(key,default)
 if v is not None and (type(v)!=int or not lo<=v<=hi):raise ValueError("Ungültiges "+key)
 return v
POSITION_ALIAS={"sturm":"stc","stürmer":"stc","stuermer":"stc","st":"stc","mittelstürmer":"stc","mittelstuermer":"stc","knipser":"stc","striker":"stc","centre forward":"stc","center forward":"stc","torwart":"gk","tw":"gk","innenverteidiger":"dc","iv":"dc","rechtsverteidiger":"dr","rv":"dr","linksverteidiger":"dl","lv":"dl","defensives mittelfeld":"dm","zentraler mittelfeldspieler":"mc","zentrales mittelfeld":"mc","zm":"mc","offensives mittelfeld":"amc","om":"amc","rechter flügel":"amr","rechtsaußen":"amr","linker flügel":"aml","linksaußen":"aml","alle":"","any":""}
def position_code(v):
 if not isinstance(v,str):raise ValueError("Position als Text")
 q=v.strip().casefold();q=q.split("/",1)[0].strip() if "/" in q else q;p=POSITION_ALIAS.get(q,q)
 if p not in ("","gk","dc","dl","dr","dm","mc","amc","aml","amr","ml","mr","stc","wbl","wbr","sw"):raise ValueError("Position: z.B. STC/Stürmer, DC/IV, DM, MC, AMC, DR/RV, DL/LV, AML, AMR oder leer.")
 return p
def allowed(a,keys):
 if not isinstance(a,dict) or set(a)-set(keys):raise ValueError("Unzulässige Argumente")
def profile(db,c,uid):
 r=db.execute("select * from players where src=? and tag=?",(c["source_revision"],str(uid))).fetchall()
 if len(r)!=1:raise ValueError("Spieler-ID nicht eindeutig in dieser Revision")
 p=r[0];attrs=adjusted_attributes(p["raw"]);raw=dict(json.loads(p["raw"]))
 n=load(ROOT,db,c["source_revision"],readonly=True).get(str(uid))
 perf=db.execute("select doc from gem_season where src=? and uid=?",(c["source_revision"],str(uid))).fetchone()
 from gem_age475 import for_player,scope as age_scope,gender_status
 age=for_player(ROOT,db,c["source_revision"],uid) if type(p["age"])==int and p["age"]<=20 else None
 gender=gender_status(age_scope(ROOT,db,c["source_revision"]),uid)
 return {"uid":uid,"game_uid":n.get("game_uid") if n else None,"name":p["name"],"club":p["club"],"position":p["position"],"age":p["age"],"CA":p["ca"],"PA":p["pa"],"current_market_value":p["value_high"],"current_weekly_wage":raw.get("Vertrag · Wage"),"attributes":{k:attrs[k] for k in FIELDS if k in attrs},"nationality":label(n),"age_comparison_TEST":age,"competition_category":gender,"season":json.loads(perf[0]) if perf else None,"contract_end":raw.get("Vertrag · End"),"scope_note":"Saisonwerte sind nicht belegte einzelne Rolle; fehlend bleibt unbekannt."}
def execute(name,args):
 with closing(connect()) as db:
  c=scope(db);src=c["source_revision"]
  if name=="gem_lernfaelle":
   allowed(args,("case_id",))
   requested=args.get("case_id")
   cases=[]
   if CASE_FILE.is_file():
    for line in CASE_FILE.read_text(encoding="utf-8").splitlines():
     if not line.strip():continue
     d=json.loads(line)
     if d.get("source",{}).get("career_id")!=c["career_key"]:continue
     if requested and d.get("case_id")!=requested:continue
     # Trainer-confirmed direction, not observed success. No match archive.
     entry={"case_id":d["case_id"],"status":d.get("status"),"source":d.get("source"),"trainer_rule":d.get("trainer_rule"),"decision_pairs":d.get("decision_pairs"),"hypotheses":d.get("hypotheses_for_later_validation"),"outcome":d.get("follow_up",{}).get("outcome")}
     if requested:
      entry["candidates"]=[{k:v for k,v in x.items() if k!="attributes"} for x in d.get("candidates",d.get("players",[]))]
     cases.append(entry)
   return {"identity_context":c,"cases":cases,"note":"Trainerpräferenzen und Entwicklungshypothesen; keine bestätigten Transferergebnisse und keine universelle Formel."}
  if name=="gem_kader_aktuell":
   allowed(args,("position","name"))
   pos=position_code(args.get("position",""));text=args.get("name","").casefold()
   if pos not in ("","gk","dc","dl","dr","dm","mc","amc","aml","amr","ml","mr","stc","wbl","wbr","sw") or len(text)>80:raise ValueError("Ungültiger Kaderfilter")
   data=load(ROOT,db,src,readonly=True)
   rows=[]
   for r in db.execute("select p.*,g.doc as season from players p left join gem_season g on g.src=p.src and g.uid=p.tag where p.src=? order by p.ca desc",(src,)):
    n=data.get(str(r["tag"]))
    if not n or n["club_uid"]!=c["club_uid"] or (pos and pos not in natural(r["position"])) or (text and text not in r["name"].casefold()):continue
    perf=json.loads(r["season"]) if r["season"] else {};a=adjusted_attributes(r["raw"]);raw=dict(json.loads(r["raw"]))
    rows.append({"uid":int(r["tag"]),"game_uid":n["game_uid"],"name":r["name"],"age":r["age"],"positions":r["position"],"CA":r["ca"],"PA":r["pa"],"wage":raw.get("Vertrag · Wage"),"contract_end":raw.get("Vertrag · End"),"minutes":perf.get("minutes"),"goals":perf.get("goals"),"assists":perf.get("assists"),"npxg":perf.get("non_penalty_expected_goals"),"key_passes":perf.get("key_passes"),"key_attrs":{k:a[k] for k in ("decisions","anticipation","composure","strength","finishing","passing","vision","firsttouch","pace","offtheball","professionalism","consistency") if k in a}})
   return {"identity_context":c,"total":len(rows),"rows":rows[:20],"note":"Eigener registrierter Klubkader; Alters- und Mannschaftsslot nicht aus Minuten ableiten. Kein bestätigtes A/B oder Wechselinteresse."}
  if name=="gem_profil_aktuell":
   allowed(args,("uid","revision"))
   if args.get("revision")!=src:raise ValueError("Revision zuerst im aktuellen GEM-Suchwerkzeug bestimmen.")
   return {"identity_context":c,"player":profile(db,c,integer(args,"uid",1,10**15))}
  if name!="gem_suche_aktuell":raise ValueError("Unbekanntes Werkzeug")
  allowed(args,("position","max_age","min_ca","min_pa","max_market","max_wage","region","dual","focus","partner_uid","offset","limit","target_league_uid","transferziel","min_delta"))
  pos=position_code(args.get("position",""))
  if pos not in ("","gk","dc","dl","dr","dm","mc","amc","aml","amr","ml","mr","stc","wbl","wbr","sw"):raise ValueError("Ungültige Position")
  focus={"praxis":PRACTICE,"jugend":YOUTH,"knipser":FINISH,"verbinder":LINK}.get(args.get("focus","praxis"))
  if focus is None:raise ValueError("Ungültiger Fokus")
  region=args.get("region","Alle");dual=args.get("dual","Ja")
  if region not in REGIONS or dual not in ("Ja","Nein"):raise ValueError("Ungültige Nationalitätsoption")
  partner=None
  if (pid:=integer(args,"partner_uid",1,10**15)) is not None:
   r=db.execute("select n from players where src=? and tag=?",(src,str(pid))).fetchall()
   if len(r)!=1:raise ValueError("Partner im aktuellen Datenstand nicht eindeutig")
   partner=r[0][0]
  max_age=integer(args,"max_age",12,100,20 if focus==YOUTH else 28)
  cap=integer(args,"max_market",1,10**9);wage=integer(args,"max_wage",0,10**7)
  opt=Options(focus=focus,region=region,dual=dual,min_ca=integer(args,"min_ca",1,200),min_pa=integer(args,"min_pa",1,200),wage=wage,target=partner)
  # Use actual target league if explicitly known for this revision.
  from league_reference471 import open_ref,latest
  lid=integer(args,"target_league_uid",1,10**9)
  with closing(open_ref()) as rd:
   ref=latest(rd,ROOT)
  lvl=ref_context(ROOT,(ref["source"],lid,ref["gender"]),pos,"2. Liga / Championship") if ref and lid is not None else ref_context(ROOT,"AUTO",pos,"2. Liga / Championship")
  rows=scouting.gem_candidates(db,src,"",None,cap,max_age,False,(pos,"",""),"role",options=opt,critical_level=lvl,root=ROOT,readonly=True)
  goal=args.get("transferziel");gap=integer(args,"min_delta",0,100,0)
  if goal:
   from league_reference471 import GOALS
   if goal not in GOALS or not pos:raise ValueError("Transferziel braucht eine gültige Position")
   ctx=squad_context(ROOT,pos)
   if ctx:
    for r in rows:
     pr=db.execute("select raw,tag from players where src=? and n=?",(src,r["n"])).fetchone()
     r["squad471"]=squad_compare(pr["raw"],pos,ctx,int(pr["tag"]),c["data_day"],goal,gap,r,())
   # No silent elimination when data is missing; model sees separate status.
  def rank(a):
   age=(a.get("age475") or {}).get("index")
   return (age if age is not None else -1,a["gemfit"]) if focus==YOUTH else (a["gemfit"],0)
  ranked=shortlist(sorted(rows,key=rank,reverse=True))
  if scope(db)!=c:raise ValueError("Datenstand während GEM-Suche gewechselt")
  off=integer(args,"offset",0,26,0);limit=integer(args,"limit",1,8,5)
  compact=[]
  for r in ranked[off:off+limit]:
   z=r.get("practice473") or {};n=r.get("nationality474") or {}
   adv=r.get("advanced") or {};f=adv.get("financial") or {}
   y=z.get("youth_basis") or {}
   compact.append({"uid":int(r["uid"]) if str(r.get("uid")).isdigit() else None,"game_uid":n.get("game_uid"),"name":r["name"],"club":r["club"],"pos":r["position"],"age":r["age"],"CA":r["ca"],"PA":r["pa"],"market":r.get("value_high"),"wage":f.get("wage"),"fee_evidence":f.get("known"),"fee_type":f.get("type"),"GEM_TEST":round(r["gemfit"]*5,1),"GEM_AGE_TEST":(r.get("age475") or {}).get("index"),"age_comparison_TEST":r.get("age475"),"mental_TEST":y.get("score"),"development_risks":y.get("risk"),"performance_TEST":z.get("performance_score"),"minutes":z.get("minutes"),"npG90":z.get("npG90"),"league":(z.get("league") or {}).get("league"),"status":z.get("status"),"nationality":n.get("label"),"partner_TEST":(z.get("pair") or {}).get("score"),"squad":r.get("squad471")})
  return {"identity_context":c,"qualifying_before_limit":len(rows),"shortlist_total":len(ranked),"offset":off,"next_offset":off+limit if off+limit<len(ranked) else None,"rows":compact,"note":"Maximal 26. Marktwerte sind keine Ablöse; Wechselinteresse und künftiges Gehalt offen. GEM_TEST ist klassisch; GEM_AGE_TEST ist Perzentil gleicher Altersjahrgang, Position und Kategorie. 90 = etwa oberste 10 Prozent, keine Erfolgschance. Keine Vermischung von Kategorien. Eigene Auswahl und Gegenargumente erwuenscht."}
if __name__=="__main__":
 try:
  request=json.loads(sys.stdin.read(10000))
  print(json.dumps(execute(request["tool"],request.get("args",{})),ensure_ascii=False,separators=(",",":")))
 except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,RuntimeError) as e:
  print(json.dumps({"state":"NICHT VERFÜGBAR","reason":str(e)[:300]},ensure_ascii=False));sys.exit(2)

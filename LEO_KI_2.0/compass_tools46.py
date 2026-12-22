"""Read-only CPU compass tools for LEO brain. Fixed local active career, no model invocation."""
import sys
from pathlib import Path
from data_identity46 import context,record,require_match,assert_match_header,dossier_scope
from core import dumps
from core import PG,call
from coach import spec,I,S
STAGE=Path(__file__).resolve().parent.parent/"LEO-Coach-4.6-Klassik-Abnahme"/"Backend"/"Programm"
sys.path.append(str(STAGE))
from team_compass46 import checked,players,team_report,duo_report,opponent_report,compare_performance
ROOT=PG.parent/"Daten"
TOOLS=[
 spec("kompass_synergie","Charakter, Rollenkomplement, gemeinsame belegte Wirkung und Entwicklung fuer zwei native UIDs; 35/30/20/15 Testscore, keine Erfolgswahrscheinlichkeit. Nur Entwicklungsarchiv.",{"uid_a":I,"uid_b":I},("uid_a","uid_b")),
 spec("kompass_kombinationen","Direkte Zuspieler-Abnehmer, Skillset-Kombinationen, Flanken/Pass-Abschluss, eigene Kombi-Suchprofile; Positionswege und Zuschpielart optional, nur freigegebene Entwicklungs-Spiele.",{"sender_pos":S,"receiver_pos":S,"art":{"type":"string","enum":["Pass","Flanke"]},"offset":I}),
 spec("kompass_naechster_gegner","Taktischer Matchplan des naechsten zukuenftigen Katalogtermins: Flanken, Seiten, Tiefe, Ball am Fuss, Pressing, Luftduelle. Nur UID-gepruefte Namenskatalog-Kandidaten, keine vorhergesagte Elf. Nur freigegebene Entwicklungs-Historie.",{"taktik_id":I}),
 spec("kompass_wettbewerbe","Datiert belegte Saisonleistungen eines Spielers per UID getrennt nach Vereinsgesamt, Liga, Pokal, Nationalmannschaft und sonstigen Spielen. Keine Auswertung ueber unbekannte Wettbewerbs-IDs.",{"uid":I},("uid",)),
 spec("kompass_verbund","Verknuepft alle sechs Kompasse um genau eine Spieler-UID. Optionale Taktik, Partner-UID und Entwicklungsspiel; keine Vermischung von Attributen, Vereinsleistung oder historischer Spielleistung.",{"uid":I,"taktik_id":I,"partner_uid":I,"match_id":I,"position":S},("uid",)),
 spec("kompass_spieler","Berechnete 0–100 Attributfähigkeiten (kein CA und keine Spielleistung) eines Spielers per nativer UID.",{"uid":I},("uid",)),
 spec("kompass_mannschaft","Gespeicherte Startelf: Feldspieler- und Torwartkompass, Abdeckung n/erwartet. Kein Taktik-Automatikschluss."),
 spec("kompass_bereich","Bereichskompass für ausdrücklich ausgewählte gespeicherte Taktik und Phase MB/OB. Unbekannte Positionsslots bleiben unbekannt. Restverteidigung nur nominelles OB-Abwehr+DM-Personal.",{"taktik_id":I,"phase":{"type":"string","enum":["mb","ob"]}},("taktik_id","phase")),
 spec("kompass_gegner","Vergleich der berichteten Starter eines archivierten Spiels. Datum und Abdeckung kontrolliert; bei unvollständiger Elf keine Überlegenheitsbehauptung.",{"match_id":I},("match_id",)),
 spec("kompass_duo","Profile und ergänzende Attributstärken zweier Spieler aus demselben Index. Optionale Match-ID: belegte direkte Passverbindungen beider Spieler, keine kausale Synergie.",{"uid_a":I,"uid_b":I,"match_id":I,"side":{"type":"string","enum":["own","other"]}},("uid_a","uid_b")),
 spec("kompass_soll_ist","Attributrang und Leistungsrang gleicher natürlicher Position in saveweiter Liga-Saison-Stichprobe. Keine Leistungsprognose; keine Mischung anderer Revisionen. Optional natürliche Position und ausdrücklich historischer Abnahmestand derselben Karriere.",{"uid":I,"position":S,"stand":{"type":"string","enum":["aktuell","historische_abnahme"]}},("uid",))
]
LINKS={
 "kompass_synergie":["M10","M11","M20","M21","M22","M23","M30","M32","M36","M39","M50","M51"],
 "kompass_kombinationen":["M10","M20","M21","M22","M23","M28","M30","M32","M36","M39","M50","M51","M52"],
 "kompass_naechster_gegner":["M06","M10","M11","M20","M21","M22","M23","M27","M37","M39","M45"],
 "kompass_wettbewerbe":["M28","M30","M32","M33","M40","M50","M51","M52"],
 "kompass_verbund":["M30","M31","M32","M33","M37","M39","M10","M20","M21","M22","M23","M27","M36","M45","M50","M51","M52","M06","M07"],
 "kompass_spieler":["M30","M31","M32","M33","M50","M51","M28"],
 "kompass_mannschaft":["M37","M39","M10","M20","M21","M22","M23"],
 "kompass_bereich":["M10","M11","M12","M14","M16","M17","M20","M21","M22","M39","M19"],
 "kompass_gegner":["M27","M06","M45","M20","M21"],
 "kompass_duo":["M11","M36","M39","M51"],
 "kompass_soll_ist":["M28","M29","M30","M32","M33","M34","M36","M40","M41","M50","M51","M52","M06","M07"]
}
def key_rows(rows):return [[x["label"],x["value"],x["n"],x["expected"]] for x in rows]
def validate_scope(client):
 packet=call(client,"leo_lineup",{})
 _,doc,src,day=checked(ROOT)
 expected=packet.get("source") or {}
 if packet.get("state")!="available" or packet.get("team")!=doc["team"] or any(expected.get(k)!=doc["source"].get(k) for k in ("game_date","build","saved_at","captured_at")):raise RuntimeError("API- und DB-Scope nicht identisch.")
 return src
def observed_pair(client,match_id,a,b,side):
 require_match(match_id)
 anchor=call(client,"leo_match_reports",{"match_id":match_id,"kind":"teams","limit":2});assert_match_header(anchor,match_id)
 rows=[];offset=0;fixture=None;revision=None;coverage=None;total=None
 for _ in range(25):
  p=call(client,"leo_match_evidence",{"match_id":match_id,"side":side,"kind":"events","offset":offset,"limit":100})
  if p.get("state")!="available" or p.get("observed") is not True:
   return {"state":"Keine belegten Ereignisse"}
  assert_match_header(p,match_id,anchor,side)
  if p.get("offset")!=offset or (total is not None and p.get("total")!=total):raise ValueError("Pagination identity")
  total=p.get("total")
  if fixture is None:fixture,revision,coverage=p["fixture"],p["revision"],p["coverage"]
  elif (p["fixture"],p["revision"],p["coverage"])!=(fixture,revision,coverage):
   raise ValueError("Spielereignisse während des Abrufs gewechselt")
  rows.extend(p["rows"])
  if p.get("next_offset") is None:break
  if type(p["next_offset"])!=int or p["next_offset"]<=offset:raise ValueError("Paging")
  offset=p["next_offset"]
 else:return {"state":"Ereignisabfrage begrenzt; keine Teilzählung als Gesamtwert"}
 if total!=len(rows) or len({r.get("event_id") for r in rows})!=len(rows):raise ValueError("Incomplete/duplicate events")
 if call(client,"leo_match_reports",{"match_id":match_id,"kind":"teams","limit":2})!=anchor:raise ValueError("Spielrevision gewechselt")
 revision=anchor["revision"]
 if not {a,b}<={r.get("uid") for r in rows}|{r.get("rid") for r in rows}:return {"state":"Beide Spieler nicht eindeutig auf ausgewaehlter Seite in Ereignissen belegt","fixture":fixture,"revision":revision,"side":side}
 if coverage.get("passes") is None:return {"state":"Passereignisse nicht belegt"}
 def good(r):
  return r.get("kind") in ("Pass","Flanke") and r.get("completed") is True and r.get("counted") is True and not r.get("duplicate")
 ab=[r for r in rows if good(r) and r.get("uid")==a and r.get("rid")==b]
 ba=[r for r in rows if good(r) and r.get("uid")==b and r.get("rid")==a]
 return {"state":"BELEGT: gezählte direkte zugeordnete Einzelpässe","fixture":fixture,"revision":revision,"side":side,"a_to_b":len(ab),"b_to_a":len(ba),"key_passes":sum(r.get("key") is True for r in ab+ba),"pass_coverage":coverage["passes"],"limit":"Nur aufgezeichnete angekommene zugeordnete Pässe. 0 bedeutet keine entsprechenden Ereignisse im Datenbestand, nicht zwingend keine Passverbindung im Spiel oder mangelnde Synergie."}

def execute(client,name,args):
 if "match_id" in args:require_match(args["match_id"])
 src=validate_scope(client)
 _,doc,_,day=checked(ROOT);ctx=context(doc,src,day)
 expected_revision=src
 if name in ("kompass_synergie","kompass_kombinationen"):
  from synergy_lab467 import report
  from manual_tactics import snapshot_id
  from data_identity46 import DEV_IDS
  req={"revision":snapshot_id(doc),"mode":"duo" if name=="kompass_synergie" else "combo"}
  if name=="kompass_synergie":req.update(uid_a=args["uid_a"],uid_b=args["uid_b"])
  else:req.update(sender_pos=args.get("sender_pos"),receiver_pos=args.get("receiver_pos"),supply_kind=args.get("art"))
  x=report(ROOT,req,allowed_ids=DEV_IDS)
  if validate_scope(client)!=src:raise ValueError("Datenstand gewechselt")
  x["identity_context"]=ctx
  if name=="kompass_synergie":
   x["match_rows"]=[{k:v for k,v in r.items() if k!="coverage"} for r in x["match_rows"]]
  else:
   off=args.get("offset",0);n=6
   for key in ("direct_pairs","combination_profiles","skill_variants","search_presets"):
    x[key+"_total"]=len(x[key]);x[key]=x[key][off:off+n]
   x["next_offset"]=off+n if any(x[key+"_total"]>off+n for key in ("direct_pairs","combination_profiles","skill_variants","search_presets")) else None
  return x
 if name=="kompass_naechster_gegner":
  from next_opponent465 import report
  from manual_tactics import snapshot_id
  from data_identity46 import DEV_IDS
  x=report(ROOT,{"revision":snapshot_id(doc),"tactic_index":args.get("taktik_id",-1)},allowed_history_ids=DEV_IDS)
  if validate_scope(client)!=src:raise ValueError("Datenstand gewechselt")
  x["identity_context"]=ctx
  return x
 if name=="kompass_wettbewerbe":
  x=dossier_scope(call(client,"leo_player_dossier",{"uid":args["uid"]}),ctx,args["uid"])
  if x.get("state")!="available":return {"state":x.get("state"),"identity_context":ctx,"uid":args["uid"]}
  keys=("identity","kind","label","registered_club_name","competition_reference","season_year","starts","substitute_appearances","minutes","average_rating","goals","assists","expected_goals","expected_assists","shots","shots_on_target","progressive_passes","key_passes","possession_lost")
  out={"identity_context":ctx,"uid":args["uid"],"name":x["player"]["name"],"rows":[{k:r.get(k) for k in keys} for r in x["player"].get("season",[])],"warning":x["warning"]}
  if validate_scope(client)!=src:raise ValueError("Datenstand gewechselt")
  return out
 if name=="kompass_verbund":
  return linked(client,args,ctx)
 if name=="kompass_spieler":
  uid=args["uid"];root,doc,source,day=checked(ROOT);p=players(root,source,[uid]).get(uid)
  if p is None:raise ValueError("Spieler nicht eindeutig belegt")
  out={"day":day,"source_revision":source,"uid":uid,"name":p["name"],"position":p["position"],"scores":[[x["label"],x["value"],x["coverage"],x["complete"]] for x in p["scores"].values() if x["applicable"]],"status":"BERECHNET, Attribute nicht Leistung"}
 elif name=="kompass_mannschaft":
  x=team_report(ROOT)
  out={k:x[k] for k in ("day","source_revision","team","startelf_count","missing_players","method","tactics","players")}
  out["field"]=key_rows(x["field"]);out["keeper"]=key_rows(x["keeper"]);out["spalten"]=["Kategorie","Mittelwert","n","erwartet"]
 elif name=="kompass_bereich":
  phase=args["phase"]
  x=team_report(ROOT,args["taktik_id"])
  out={k:x[k] for k in ("day","source_revision","tactic","method")}
  out["phase"]=phase;out["areas"]=[{"key":g["key"],"label":g["label"],"uids":[p["uid"] for p in g["players"]],"rows":key_rows(g["rows"])} for g in x["areas"][phase]]
  out["spalten"]=["Kategorie","Mittelwert","n","erwartet"]
  if phase=="ob":
   y=x["restverteidigung_personal"];out["restverteidigung_personal"]={"uids":[p["uid"] for p in y["players"]],"rows":key_rows(y["rows"]),"limit":y["limit"]}
 elif name=="kompass_gegner":
  p=call(client,"leo_match_reports",{"match_id":args["match_id"],"kind":"players","limit":100})
  if p.get("state")!="available" or p.get("next_offset") is not None:raise ValueError("Spielerberichte unvollständig oder nicht verfügbar")
  assert_match_header(p,args["match_id"])
  x=opponent_report(ROOT,fixture=p["fixture"],reports=p["rows"],revision=p["revision"]["digest"])
  out={k:x[k] for k in ("attribute_day","source_revision","fixture","archive_revision","complete_comparison","status","limit","comparisons")}
  out["coverage"]={k:{"reported":v["reported_starters"],"expected":11,"missing":v["missing"],"player_uids":[p["uid"] for p in v["players"]]} for k,v in x["sides"].items()}
 elif name=="kompass_duo":
  x=duo_report(ROOT,args["uid_a"],args["uid_b"])
  out={k:x[k] for k in ("day","source_revision","a","b","a_stronger","b_stronger","shared_under60","reciprocal_complement","status","limit")}
  out["rows"]=[[r["label"],r["a"],r["b"],r["delta_a_minus_b"]] for r in x["rows"]]
  out["spalten"]=["Kategorie","A","B","A-B"]
  if "match_id" in args:out["observed_pair"]=observed_pair(client,args["match_id"],args["uid_a"],args["uid_b"],args.get("side","own"))
 elif name=="kompass_soll_ist":
  root=ROOT
  historical=args.get("stand","aktuell")=="historische_abnahme"
  if historical:
   from wolke_store import career_key
   old_root=STAGE.parent/"Daten"
   _,active_doc,_,active_day=checked(ROOT)
   _,old_doc,expected_revision,old_day=checked(old_root)
   if old_day>active_day or career_key(old_doc)!=career_key(active_doc) or old_doc["team"]!=active_doc["team"]:
    raise ValueError("Historischer Stand gehört nicht eindeutig zur aktuellen Karriere")
   root=old_root
  x=compare_performance(root,args["uid"],args.get("position"))
  out={k:v for k,v in x.items() if k!="compass"}
  if historical:out["historisch"]=True;out["aktiver_stand"]=active_day;out["warnung"]="Historischer Vergleich, nicht aktuelle Leistung."
  out["compass"]=[[r["label"],r["value"],r["complete"]] for r in x["compass"]]
 else:raise ValueError("Unbekanntes Kompasswerkzeug")
 if name=="kompass_soll_ist" and out.get("club_observation"):
  ob=out["club_observation"];ob["identity"]=record({**ctx,"data_day":ob["day"],"source_revision":None},player_uid=args["uid"],club_uid=ctx["managed_club_uid"],team_kind="club",minutes=ob["values"].get("minutes"),period="club catalogue aggregate",source="verified_club_catalogue",coverage="dated aggregate, not a match")
 if checked(ROOT)[2]!=src or out["source_revision"]!=expected_revision or validate_scope(client)!=src:raise RuntimeError("Scouting-Stand während des Abrufs gewechselt")
 return {**out,"identity_context":{**ctx,"source_revision":expected_revision,"data_day":out.get("day",out.get("attribute_day",day))}}


def linked(client,args,ctx):
 u=args["uid"];x=execute(client,"kompass_spieler",{"uid":u});team=execute(client,"kompass_mannschaft",{})
 def scope_check(y):
  if y["identity_context"]!=ctx:raise ValueError("Kompass-Scope gewechselt")
 scope_check(x);scope_check(team)
 in_xi=[p for p in team["players"] if p.get("uid")==u]
 result={"identity_context":ctx,"player":record(ctx,player_uid=u,club_uid=ctx["managed_club_uid"] if len(in_xi)==1 else None,team_uid=ctx["managed_team_uid"] if len(in_xi)==1 else None,source="attribute_index",coverage="see individual axis completeness"),"name":x["name"],"natural_position":x["position"],"attribute_scores":x["scores"],"team_context":{"scope":"saved selection, not match","in_starting_xi":len(in_xi)==1,"starter_uids":[p["uid"] for p in team["players"]],"field":team["field"]}}
 perf=execute(client,"kompass_soll_ist",{"uid":u,**({"position":args["position"]} if "position" in args else {})});scope_check(perf)
 if perf["player"]["uid"]!=u:raise ValueError("Soll-Ist UID mismatch")
 result["soll_ist"]={"state":perf["state"],"cohort_natural_position":perf.get("position"),"comparison":perf.get("comparisons"),"league_sample":perf.get("league_sample"),"club_observation":perf.get("club_observation"),"competition_tool":"kompass_wettbewerbe by same uid; separate dated scope","limit":"Separate dated observation; not an actual role or forecast"}
 if "taktik_id" in args:
  result["bereich"]={}
  for phase in ("mb","ob"):
   data=execute(client,"kompass_bereich",{"taktik_id":args["taktik_id"],"phase":phase});scope_check(data)
   result["bereich"][phase]={"tactic":data["tactic"],"player_groups":[g for g in data["areas"] if u in g["uids"]],"role_status":"selected tactics not actual match roles"}
 if "match_id" in args:
  mid=args["match_id"];p=call(client,"leo_match_reports",{"match_id":mid,"kind":"players","limit":100});f,r=assert_match_header(p,mid)
  if p.get("next_offset") is not None:raise ValueError("Spielerberichte unvollstaendig")
  hits=[v for v in p["rows"] if v.get("id")==u];entry=hits[0] if len(hits)==1 and hits[0].get("side") in ("own","other") else None
  o=execute(client,"kompass_gegner",{"match_id":mid});scope_check(o)
  if o["fixture"]!=f or o["archive_revision"]!=r["digest"]:raise ValueError("Gegnerkompass revision mismatch")
  side=entry.get("side") if entry else None
  result["gegner"]={"fixture":f,"archive_revision":r["digest"],"status":o["status"],"coverage":o["coverage"],"player_match":record({**ctx,"data_day":r["save_day"],"source_revision":None},player_uid=u,team_uid=f["team"] if side=="own" else f["opponent"] if side=="other" else None,match_id=mid,branch=f["branch"],match_day=f["day"],archive_revision=r["digest"],position=entry.get("match_position") if entry else None,minutes=entry.get("minutes") if entry else None,period="match",source="completed_match_archive",coverage="unique reported participant" if entry else "player participation unverified"),"player_stats":{k:entry.get(k) for k in ("goals","assists","rating","passes_attempted","passes_completed")} if entry else None}
 if "partner_uid" in args:
  a={"uid_a":u,"uid_b":args["partner_uid"]}
  if "match_id" in args and side is not None:a.update(match_id=mid,side=side)
  d=execute(client,"kompass_duo",a);scope_check(d);result["duo"]={"uid_a":d["a"]["uid"],"uid_b":d["b"]["uid"],"a_stronger":d["a_stronger"],"b_stronger":d["b_stronger"],"shared_under60":d["shared_under60"],"status":d["status"],"observed_pair":d.get("observed_pair")}
 if validate_scope(client)!=ctx["source_revision"]:raise ValueError("Datenstand gewechselt")
 result["limit"]="UID verbindet Identitaet, nicht gleichartige Leistungen. Separate records, keine Mischung von Tagen, Teams, Rollen, Wettbewerben oder unvollstaendiger Abdeckung. Native Saison/Wettbewerb/Rolle null wenn unbelegt."
 return result

"""Native WPF projection for the common team compass, no model/network."""
from pathlib import Path
import sys,json
from team_compass46 import team_report,duo_report,opponent_report,compare_performance
from source_plan341 import accepted
from manual_tactics import snapshot_id

def number(n):return "—" if n is None else f"{n:.1f}".replace(".",",")
def axis(rows):
 return [{"label":r["label"],"value":number(r["value"]),"detail":f'{r["n"]}/{r["expected"]} belegt',"score":r["value"]} for r in rows]
def section(title,rows=(),note=""):return {"title":title,"note":note,"rows":list(rows)}
def name_list(ps):return " · ".join(str(x.get("name") or "?") for x in ps)
def payload(root,mode,req):
 rev=snapshot_id(accepted(root))
 if req.get("revision")!=rev:raise ValueError("Spielstand gewechselt")
 sections=[];alternatives=[];phase=req.get("phase","ob")
 if mode=="team":
  i=req.get("tactic_index",-1);x=team_report(root,None if i<0 else i)
  head="Mannschaftskompass"
  sections.append(section("Startelf · Feldspieler",axis(x["field"]),name_list([p for p in x["players"] if p.get("position")!="GK"])))
  sections.append(section("Torwart",axis(x["keeper"])))
  if "areas" in x:
   head+=" · "+x["tactic"]["name"]
   for group in x["areas"][phase]:
    sections.append(section(("MIT BALL" if phase=="mb" else "OHNE BALL")+" · "+group["label"],axis(group["rows"]),name_list(group["players"]) or "Keine belegte Besetzung"))
   rp=x["restverteidigung_personal"]
   if phase=="ob":sections.append(section("Nominelle Restverteidigung (OB-Personal)",axis(rp["rows"]),name_list(rp["players"])+" · "+rp["limit"]))
  note=x["method"]+" · Taktik nur ausgewählt, nicht nachgewiesen aktiv.";day=x["day"]
 elif mode=="duo":
  x=duo_report(root,req["uid"],req["other"]);day=x["day"];head=x["a"]["name"]+" · "+x["b"]["name"]
  sections.append(section("Einzelfähigkeiten A / B",[
   {"label":r["label"],"value":number(r["a"])+" / "+number(r["b"]),"detail":("A−B "+number(r["delta_a_minus_b"])+" · Minimum "+number(r["shared_floor"]))} for r in x["rows"]]))
  sections.append(section("Ergänzungshypothese",[
   {"label":"A stärker","value":", ".join(x["a_stronger"]) or "—","detail":">=10 Attributpunkte"},
   {"label":"B stärker","value":", ".join(x["b_stronger"]) or "—","detail":">=10 Attributpunkte"},
   {"label":"Gemeinsam unter 60","value":", ".join(x["shared_under60"]) or "—","detail":"Prüfhinweis"}]))
  note=x["limit"]
 elif mode=="opponent":
  x=opponent_report(root,req["match_id"]);day=x["attribute_day"];head="Gegnerkompass · Spiel "+str(req["match_id"])
  sections.append(section(x["status"],[
   {"label":r["label"],"value":number(r["own"])+" / "+number(r["other"]),"detail":f'Eigene/Gegner: {r["own_n"]}/{r["other_n"]} belegt · Δ '+number(r["delta"])} for r in x["comparisons"]],f'Berichtete Starter: {x["sides"]["own"]["reported_starters"]}/11 vs. {x["sides"]["other"]["reported_starters"]}/11. Spieltag {x["fixture"]["day"]}.'))
  note=x["limit"]
 elif mode=="player":
  x=compare_performance(root,req["uid"],req.get("position") or None);day=x["day"];head="Soll-Ist-Kompass · "+x["player"]["name"]
  alternatives=x.get("alternatives",[])
  # Ability scores are known even where no admissible season comparison exists.
  # Do not hide them or substitute historical player cohorts across revisions.
  abilities=[{"label":r["label"],"value":number(r["value"]),"score":r["value"] if r["complete"] else None,"detail":f'{r["coverage"]}% Attributabdeckung; reine Faehigkeit'} for r in x["compass"] if r["applicable"]]
  sections.append(section("Attributkompass (Soll, getrennte Berechnung)",abilities,"Attributwerte sind keine erwartete Spielleistung.")|{"status":"ATTRIBUTE_ONLY"})
  comparisons=[{"label":r["label"],"value":number(r["attribute_percentile"])+" / "+number(r["performance_percentile"]),"detail":f'Attribut-/Leistungsperzentil, n={r["n"]}, Delta {r["gap"]:+.1f}: {r["flag"]}'} for r in x["comparisons"]]
  sections.append(section("Soll-Ist-Ligavergleich",comparisons,x["state"]+(" | "+str(x["league_sample"]) if x.get("league_sample") else ""))|{"status":"COMPARABLE" if comparisons else "NO_COMPARABLE_SAMPLE"})
  a=x.get("club_observation")
  if a:
   labels={"minutes":"Minuten","rating":"Ø Note","goals":"Tore","assists":"Vorlagen","expected_goals":"xG","expected_assists":"xA","shots":"Abschlüsse","key_passes":"Schlüsselpässe","progressive_passes":"Progressive Pässe","passes_attempted":"Passversuche","passes_completed":"Angekommene Pässe","possession_won":"Ballgewinne","interceptions":"Abgefangene Bälle","headers_won":"Kopfbälle gewonnen","tackles_completed":"Tacklings erfolgreich"}
   sections.append(section("Spielerleistung aus datiertem Vereinskatalog",[{"label":labels.get(k,k),"value":number(v),"detail":a["day"]} for k,v in a["values"].items() if v is not None],"Separater Beleg, keine Rangdifferenz zu anderer Revision. Keine Einsatzminute bedeutet keine beobachtete Leistung." )|{"status":"DATED_CLUB_OBSERVATION"})
  note=x["limit"]
 else:raise ValueError("Ungültiger Kompass")
 if rev!=snapshot_id(accepted(root)):raise ValueError("Spielstand während des Abrufs gewechselt")
 return {"schema":"leo.compass.ui.v1","revision":rev,"day":day,"title":head,"note":note,"sections":sections,"alternatives":alternatives}
if __name__=="__main__":
 try:
  root=Path(sys.argv[1]);mode=sys.argv[2];req=json.loads(sys.stdin.buffer.read(8193))
  result=payload(root,mode,req)
 except (ValueError,TypeError,KeyError,OSError) as e:
  result={"error":str(e)[:250]}
 print(json.dumps(result,ensure_ascii=True,allow_nan=False))

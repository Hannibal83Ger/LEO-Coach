"""Deterministic evidence helpers for the existing classical coaching logic."""
import json,statistics,re,hashlib
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from leo_research_index import Research,ROOT,DB
R=Research()
OUT=ROOT/"LEO-Forschungswissen-kompakt-v1.json"
def position_effects(source,tab):
 require=R.source(source)
 if source!="HG-20261207-POS":raise ValueError("Keine Positionsvertrautheits-Tabelle")
 raw=R.read("select row,data from studyrow where source=? and tab=? order by row",(source,tab))
 head=None;out=[];base=None
 for x in raw:
  row=json.loads(x["data"])
  if any("Condition" in str(v) for v in row.values()) and any(str(v).endswith(" N") for v in row.values()):
   def find(ends):
    return next((k for k,v in row.items() if isinstance(v,str) and v.endswith(ends)),None)
   head={k:find(v) for k,v in (("n"," N"),("w"," W"),("d"," D"),("l"," L"))}
   continue
  if not head or not all(head.values()):continue
  vals=[row.get(head[k]) for k in ("n","w","d","l")]
  if not all(type(v)==int for v in vals):continue
  n,w,d,l=vals
  if n<=0 or n!=w+d+l:continue
  pct=100*w/n
  if base is None:base=pct
  out.append({"row":x["row"],"label":row.get("A"),"note":row.get("C") if isinstance(row.get("C"),str) else row.get("B"),"n":n,"wins":w,"win_pct":round(pct,4),"cpu_delta_pp_vs_baseline":round(pct-base,4)})
 return {"source":source,"table":tab,"conditions":out,"limit":"Einzelner Test; Positionen/MB/OB und Basis gemäß Quellblatt. Team-Experiment, keine individuelle Gewichtung. Kein aktueller Patchnachweis."}
def robustness(series="V5-1067",objective="balanced",limit=5):
 if objective not in ("balanced","elite_floor","venue_floor"):raise ValueError("Ungültiges Ziel")
 r=R.robust(series,limit);key={"balanced":"top_points","elite_floor":"robust_min_group","venue_floor":"robust_min_venue"}[objective]
 return {"status":"TEST / COMMUNITY + BERECHNET","source":R.source(series),"objective":objective,"shortlist":r[key],"uncertainty":{"n_intervals_overlapping_top":r["n_intervals_overlapping_top"],"median_home_minus_away_p38":r["median_home_minus_away"]},"limit":"Nur Ausgangspunkt für legitime FM-Taktikprüfung. Keine automatische Zuordnung zu heimischer Taktik; nur exakte Datei-ID. Kein Signifikanztest, keine Punkteprognose."}
def gem_attribute_evidence(attribute):
 rows=R.read("select source,tab,row,attr,L1,L4,L8,L12,L16,L20,delta_pp,context from attribute where source='HG-20261205' and instr(lower(attr),lower(?))>0 order by tab,row",(attribute,))
 return {"status":"TEST / COMMUNITY + BERECHNET","attribute":attribute,"same_source_separate_tests":rows,"limit":"Ganzes Team mit synthetischen Attributen verändert; keine positionsspezifische GEM-Gewichtung. Nicht in Matchleistung oder CA/PA umrechnen."}
def training_effectiveness_guard():
 return {"status":"OFFIZIELL + DATENLÜCKEN","source":"https://www.footballmanager.com/fm27/features/fm27-training-and-tactical-effectiveness","axes":["Taktisches Verständnis","Spielerfähigkeit","Spielerüberzeugung","Informationen zum nächsten Spiel"],"principle":"Trainingsziel und taktische Komplexität passend zu Fähigkeiten und Spielvorbereitung prüfen; kurzfristige Teamausrichtung von individueller Langzeitentwicklung trennen.","policy":"des Trainers Regel: zweimal Erholung nach jedem Spiel.","limit":"Externe isolierte Matchbenchmarks enthalten keine Karriere-Trainingseffekte. Keine erfundenen Werte oder Garantien; bekannte Datenlücken explizit lassen."}
def defending_rule_guard():
 return {"status":"OFFIZIELL + TEST / COMMUNITY","source":"https://www.footballmanager.com/fm27/features/fm27-tactical-tweaks-and-match-engine-upgrades","principle":"Laufgeschwindigkeit, Beschleunigung, Ausdauer, Deckung und Antizipation sind laut SI relevante Aspekte. In-Save-Werte und Rollen getrennt beurteilen; keine universellen Zahlengewichte.","limit":"Kein Beleg für einzelne Rolle oder Anweisung aus Taktiknamen/Ranking; Abschlusszone beweist keine Schuld. Aus Testresultat keine Engine-Formel erfinden."}
def compressed():
 cards=[]
 for s in ("V4-1045","V5-1067"):
  r=R.robust(s,3);tops=r["top_points"];floors=r["robust_min_group"]
  cards.append({"id":"RESEARCH-"+s+"-robust","status":"BERECHNET / TEST-COMMUNITY","source":R.source(s),"finding":{"first_two_points38_gap":round(tops[0]["p38"]-tops[1]["p38"],4),"top":tops[0],"worst_group_best":floors[0],"n_intervals_overlapping_top":r["n_intervals_overlapping_top"],"median_home_minus_away":r["median_home_minus_away"]},"rule":"Punkte, Untergruppe und Venue separat; Auswahlhilfe Maximin. Überlappende Intervalle als Unsicherheit anzeigen, nicht als Gleichheitsbeweis."})
 for fx in ["leicester-v-walsall","barcelona-v-real-madrid"]:
  cards.append({"id":"RESEARCH-RM-"+fx,"status":"BERECHNET / TEST-COMMUNITY","source":R.source("RM-27.1.0-90"),"finding":R.variance(fx),"rule":"Simulationen aus verschiedenen Builds nicht wie unabhängige Einzelspiele behandeln; Wiederholungen und Gegenproben beachten."})
 for x in ("Pace","Acceleration","Stamina","Finishing"):
  e=gem_attribute_evidence(x)
  cards.append({"id":"RESEARCH-HG-"+x,"status":e["status"],"source":R.source("HG-20261205"),"finding":[{k:r[k] for k in ("tab","row","attr","L1","L12","L20","delta_pp")} for r in e["same_source_separate_tests"]],"rule":e["limit"]})
 cards.extend([{"id":"RULE-TE","status":"OFFICIAL","finding":training_effectiveness_guard()},{"id":"RULE-DEF","status":"OFFICIAL","finding":defending_rule_guard()}])
 return {"version":"research-compact-v1","index_sha256":hashlib.sha256(DB.read_bytes()).hexdigest(),"cards":cards,"scope":"Kein Modelltraining; vollständig CPU, keine gemeinsame Statistik über verschiedene Protokolle","policy":"Keine Exploits, keine Engine-Manipulation, nur bestätigte FM27-Mechaniken und normale Managerhandlungen."}
if __name__=="__main__":
 if OUT.exists():raise RuntimeError("Kompaktes Wissen schon vorhanden; neue Version nötig")
 with OUT.open("x",encoding="utf-8") as file:json.dump(compressed(),file,ensure_ascii=False,indent=2)
 print(OUT.name,OUT.stat().st_size)

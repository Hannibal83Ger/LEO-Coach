"""Read-only, deterministic team/area/opponent/duo/ability-performance compasses."""
from pathlib import Path
from contextlib import closing
from bisect import bisect_left,bisect_right
from statistics import mean
import json,sqlite3
from offline_data4 import connect
from source_plan341 import accepted
from wolke_store import active_scout,club_profile,career_key
from ability_compass46 import from_raw,NAMES
from role_panel import natural
# The KI test runner uses the stable 4.5 API for data and this 4.6
# module for computation. Preserve its newer metric definitions without
# replacing the stable runtime's module namespace.
import importlib.util,sys
_compass_metric_path=Path(__file__).with_name("gem_play42.py")
_spec=importlib.util.spec_from_file_location("leo46_compass_metrics",_compass_metric_path)
_metrics=importlib.util.module_from_spec(_spec);sys.modules[_spec.name]=_metrics;_spec.loader.exec_module(_metrics)
value=_metrics.value;LOWER_IS_BETTER=_metrics.LOWER_IS_BETTER
from collections import Counter

AXES=("air","ground","offense","defense","creativity","build","control","press","tempo","athletic","endurance","intelligence")
GROUP_NAMES={"GK":"Torwart","DEF":"Abwehr","MID":"Mittelfeld","ATT":"Angriff","UNKNOWN":"Position nicht zugeordnet","ALL":"Feldspieler"}
POS={
 "Torwart":("GK","gk"),"Innenverteidiger":("DEF","dc"),"Rechtsverteidiger":("DEF","dr"),"Linksverteidiger":("DEF","dl"),
 "Libero":("DEF","sw"),"Defensives Mittelfeld":("MID","dm"),"Zentrales Mittelfeld":("MID","mc"),
 "Linkes Mittelfeld":("MID","ml"),"Rechtes Mittelfeld":("MID","mr"),"Offensives Mittelfeld zentral":("MID","amc"),
 "Rechtsaußen":("ATT","amr"),"Linksaußen":("ATT","aml"),"Stürmer zentral":("ATT","stc"),
}
CATEGORIES={
 "air":("luft","luftquote"),"ground":("tackle","inter"),
 "offense":("tore","sturm"),"defense":("gewinne","inter","blocks"),
 "build":("progress","sicher"),"creativity":("schluessel","xa"),
 "cross":("flanke","flankenquote"),"finish":("tore","sturm"),
 "keeper":("parade",)
}
APPLY={
 "gk":("keeper","build"),"dc":("air","ground","defense","build"),"sw":("air","ground","defense","build"),
 "dl":("air","ground","defense","build","cross"),"dr":("air","ground","defense","build","cross"),
 "wbl":("ground","defense","build","cross"),"wbr":("ground","defense","build","cross"),
 "dm":("ground","defense","build","creativity"),"mc":("ground","build","creativity"),
 "amc":("offense","creativity","build","finish"),"ml":("offense","creativity","cross","build"),
 "mr":("offense","creativity","cross","build"),"aml":("offense","creativity","cross","finish"),
 "amr":("offense","creativity","cross","finish"),"stc":("air","offense","finish","creativity")
}
def checked(root):
 root=Path(root);doc=accepted(root);source=doc["source"];day=source["game_date"]
 watch=json.loads((root/"save-shadows"/"watch.json").read_text(encoding="utf-8"))
 observed={x["src"] for x in watch["careers"].values() if x.get("day")==day and x.get("working")==source.get("file") and x.get("src")}
 if len(observed)!=1:raise ValueError("Keine eindeutige zum Taktikstand gehörende Scouting-Revision")
 src=next(iter(observed))
 with closing(connect(root/"Scouting.sqlite")) as db:
  db.row_factory=sqlite3.Row
  active=active_scout(root,db)
  # Frozen test data and production both must have exact source metadata;
  # manual active-scout override must not disagree with the watched revision.
  if active and active!=src:raise ValueError("Scouting-Revision gewechselt")
  row=db.execute("select stats from sources where id=?",(src,)).fetchone()
  if not row or json.loads(row[0]).get("date")!=day:raise ValueError("Scouting-Datum stimmt nicht überein")
 return root,doc,src,day

def players(root,src,uids):
 ids=sorted({str(u) for u in uids if type(u)==int and u>0})
 if not ids:return {}
 if len(ids)>40:raise ValueError("Maximal 40 Spieler")
 with closing(connect(Path(root)/"Scouting.sqlite")) as db:
  db.row_factory=sqlite3.Row
  rows=db.execute("select tag,name,club,position,raw from players where src=? and tag in ("+",".join("?"*len(ids))+")",(src,*ids)).fetchall()
 found={};counts=Counter(r["tag"] for r in rows)
 for r in rows:
  if counts[r["tag"]]!=1:continue
  p=dict(r);uid=int(p.pop("tag"));p["uid"]=uid
  p["scores"]=from_raw(p["raw"],p["position"])
  found[uid]=p
 return found
def scope_identity(doc,src,day):
 source=doc.get("source") or {};team=doc.get("team") or {}
 key=career_key(doc) if source.get("file") else None
 return {"career_key":key,"native_career_uid":None,"source_revision":src,"data_day":day,"build":source.get("build"),"managed_club_uid":team.get("club_uid"),"managed_team_uid":team.get("team_id"),"competition_uid":None,"season_uid":None,"actual_role":None,"scope_note":"Attribute/selection only; match/team/competition data separately identified"}
def strip(p):
 return {k:v for k,v in p.items() if k not in ("raw","scores")}
def measured(p,k):
 v=p.get("scores",{}).get(k)
 return v["value"] if v and v["complete"] else None
def aggregate(ps,axes=AXES):
 result=[]
 for k in axes:
  a=[v for p in ps if (v:=measured(p,k)) is not None]
  result.append(dict(key=k,label=NAMES[k],value=round(mean(a),1) if a else None,n=len(a),expected=len(ps),complete=len(a)==len(ps) and bool(ps)))
 return result
def verified_packet(row,known,team=None):
 if type(row.get("player_uid"))!=int or row["player_uid"]<=0:return None
 uid=row["player_uid"];p=known.get(uid)
 if not p or p["name"]!=row.get("player_name"):return None
 if team and row.get("team_id")!=team:return None
 return p
def group_slot(pair,phase):
 pos=pair.get(phase,{}).get("positions") or []
 found={POS[x["de"]] for x in pos if x.get("status")=="mapped_known_position" and x.get("de") in POS}
 return next(iter(found)) if len(found)==1 and len(pos)==1 else ("UNKNOWN",None)
def team_report(root,tactic_index=None):
 root,doc,src,day=checked(root);xi=doc["stored_selection"]["starters"]
 if len(xi)!=11 or len({x.get("slot") for x in xi})!=11 or len({x.get("player_uid") for x in xi})!=11:raise ValueError("Gespeicherte Startelf nicht eindeutig")
 known=players(root,src,[x.get("player_uid") for x in xi])
 slots={};missing=[]
 for x in xi:
  p=verified_packet(x,known,doc["team"]["team_id"])
  if p is None:missing.append(x.get("player_name"));p={"uid":x.get("player_uid"),"name":x.get("player_name"),"position":None}
  slots[x["slot"]]=p
 field=[p for p in slots.values() if natural(p.get("position"))!={"gk"}]
 gks=[p for p in slots.values() if natural(p.get("position"))=={"gk"}]
 report={"identity_context":scope_identity(doc,src,day),"schema":"leo.team_compass.v1","day":day,"source_revision":src,"team":doc["team"],"startelf_count":11,
         "status":"BERECHNET","missing_players":missing,"method":"Arithmetische Mittel belegter Einzelwerte, Feldspieler ohne natürliche Torhüter; n/expected pro Kategorie. Keine Teamleistung oder Match-Engine-Prognose.",
         "field":aggregate(field), "keeper":aggregate(gks,("gkindex","keeper","keeper_box","keeper_build")),
         "tactics":[{"index":i,"name":t["identity"]["native_name"]} for i,t in enumerate(doc["tactics"])],"players":[strip(p) for p in slots.values()]}
 if tactic_index is None:return report
 if type(tactic_index)!=int or not 0<=tactic_index<len(doc["tactics"]):raise ValueError("Taktikindex ungültig")
 t=doc["tactics"][tactic_index]
 pairs=t["display"]["slots_by_mb_identity"]
 if len(pairs)!=11 or len({p["ob_slot"] for p in pairs})!=11 or set(p["mb_slot"] for p in pairs)!=set(slots):raise ValueError("Taktikslots nicht eindeutig verbunden")
 phase_data={}
 for phase in ("mb","ob"):
  groups={k:[] for k in ("GK","DEF","MID","ATT","UNKNOWN")}
  dm=[]
  for pair in pairs:
   group,pos=group_slot(pair,phase);p=slots[pair["mb_slot"]];groups[group].append(p)
   if pos=="dm":dm.append(p)
  phase_data[phase]=[{"key":k,"label":GROUP_NAMES[k],"players":[strip(x) for x in ps],"rows":aggregate(ps,("gkindex","keeper","keeper_box","keeper_build") if k=="GK" else AXES)} for k,ps in groups.items()]
  if phase=="ob":
   rest=groups["DEF"]+dm
   report["restverteidigung_personal"]={"players":[strip(x) for x in rest],"rows":aggregate(rest,("ground","defense","tempo","air")),"limit":"Nur nominelle OB-Abwehr + DM; keine tatsächliche Restverteidigung. Unbekannte Positionsslots nicht zugeordnet."}
 report.update(tactic={"index":tactic_index,"name":t["identity"]["native_name"],"status":"ausdrücklich ausgewählt, nicht automatisch aktive Taktik"},areas=phase_data)
 return report
def duo_report(root,uid_a,uid_b):
 if type(uid_a)!=int or type(uid_b)!=int or uid_a==uid_b:raise ValueError("Zwei eindeutige Spieler-UIDs")
 root,doc,src,day=checked(root);p=players(root,src,[uid_a,uid_b])
 if len(p)!=2:raise ValueError("Beide Spieler müssen im selben aktuellen Index belegt sein")
 a,b=p[uid_a],p[uid_b];rows=[]
 for k in AXES:
  x,y=measured(a,k),measured(b,k)
  rows.append({"key":k,"label":NAMES[k],"a":x,"b":y,
               "delta_a_minus_b":round(x-y,1) if x is not None and y is not None else None,
               "shared_floor":min(x,y) if x is not None and y is not None else None})
 first=[r["label"] for r in rows if r["delta_a_minus_b"] is not None and r["delta_a_minus_b"]>=10]
 second=[r["label"] for r in rows if r["delta_a_minus_b"] is not None and r["delta_a_minus_b"]<=-10]
 return dict(identity_context=scope_identity(doc,src,day),schema="leo.duo_compass.v1",day=day,source_revision=src,a=strip(a),b=strip(b),rows=rows,
             a_stronger=first,b_stronger=second,shared_under60=[r["label"] for r in rows if r["a"] is not None and r["b"] is not None and max(r["a"],r["b"])<60],
             reciprocal_complement=bool(first and second),status="TEST / PROFILHYPOTHESE",
             limit="10 Attributpunkte als beschreibende Differenz, 60 als Prüfschwelle; keine künstliche Synergiepunktzahl, keine belegte gemeinsame Leistung.")
def match_snapshot(root,match_id):
 from source_plan341 import team_archive_context
 from wolke_store import archive_revision
 import post_match_archive as pm
 if type(match_id)!=int or match_id<1:raise ValueError("Match-ID")
 doc,_,scope=team_archive_context(root)
 with closing(pm.open_readonly(Path(root)/"LEO-Nachspiel.sqlite")) as db:
  hit=db.execute("select m.branch,m.day,m.own,m.opponent from match m join branch b on b.id=m.branch where m.id=? and b.scope=?",(match_id,scope)).fetchone()
  if not hit:raise ValueError("Spiel in dieser Karriere nicht belegt")
  branch,day,team,opp=hit
  rev=archive_revision(pm.snapshots(db,branch,match_id),doc["source"]["game_date"])
  if not rev:raise ValueError("Kein belegter Spielbericht")
  v=pm.view_match(db,branch,match_id,rev["digest"])
 return {"id":match_id,"branch":branch,"day":day,"team":team,"opponent":opp},v.get("players") or [],rev["digest"]
def opponent_report(root,match_id=None,fixture=None,reports=None,revision=None):
 root,doc,src,day=checked(root)
 if fixture is None:fixture,reports,revision=match_snapshot(root,match_id)
 if fixture.get("team")!=doc["team"]["team_id"]:raise ValueError("Spiel gehört nicht zur Auswahl")
 sides={}
 for side in ("own","other"):
  ps=[r for r in reports if r.get("side")==side and r.get("match_starter") is True and type(r.get("id")) is int and r["id"]>0]
  counts=Counter(r["id"] for r in ps)
  valid=[r for r in ps if counts[r["id"]]==1]
  sides[side]=valid
 known=players(root,src,[r["id"] for rs in sides.values() for r in rs])
 halves={}
 for side,recs in sides.items():
  gs=[];ms=[]
  for r in recs:
   p=known.get(r["id"])
   if not p or p["name"]!=r.get("name"):ms.append(r.get("name"));p={"uid":r["id"],"name":r.get("name")}
   if r.get("match_position") not in ("TW","GK"):gs.append(p)
  halves[side]={"reported_starters":len(recs),"expected_starters":11,"missing":ms,"players":[strip(p) for p in gs],"axes":aggregate(gs)}
 both=all(halves[s]["reported_starters"]==11 and not halves[s]["missing"] for s in halves) and day==fixture.get("day") and not ({r["id"] for r in sides["own"]}&{r["id"] for r in sides["other"]})
 comparisons=[]
 for a,b in zip(halves["own"]["axes"],halves["other"]["axes"]):
  valid=both and a["complete"] and b["complete"] and a["expected"]==10 and b["expected"]==10
  comparisons.append({"key":a["key"],"label":a["label"],"own":a["value"],"other":b["value"],"own_n":a["n"],"other_n":b["n"],"delta":round(a["value"]-b["value"],1) if valid else None})
 return dict(identity_context=scope_identity(doc,src,day),schema="leo.opponent_compass.v1",attribute_day=day,source_revision=src,fixture=fixture,archive_revision=revision,complete_comparison=both,
             sides=halves,comparisons=comparisons,status="BERECHNET" if both else "TEILWEISE / KEINE ÜBERLEGENHEIT BELEGT",
             limit="Auswahl der tatsächlich berichteten Starter, nicht erwartete kommende Elf. Aktuelle Attribute werden historischen Spielern nicht als damalige Werte zugeschrieben. Delta nur bei gleicher Datierung, vollständiger Startelf, 10 Feldspielern je Seite und vollständigem Attributwert.")
def pct(bins,x):
 return round(50*(bisect_left(bins,x)+bisect_right(bins,x))/len(bins),1)
def actual_doc(root,doc,uid):
 c=club_profile(root,doc)
 if not c:return None
 hits=[p for p in c.get("players",[]) if p.get("uid")==uid]
 if len(hits)!=1:return None
 p=hits[0];keys=("minutes","rating","goals","assists","expected_goals","expected_assists","shots","key_passes","progressive_passes","passes_attempted","passes_completed","possession_won","interceptions","headers_won","tackles_completed")
 return {"player_uid":uid,"club_uid":doc["team"]["club_uid"],"team_uid":None,"competition_uid":None,"season_uid":None,"day":c["date"],"scope":"Vereinskatalog, getrennt vom Scouting-Index","values":{k:p.get(k) for k in keys}}
def compare_performance(root,uid,pos=None):
 root,doc,src,day=checked(root)
 p=players(root,src,[uid]).get(uid)
 if p is None:raise ValueError("Spieler nicht eindeutig belegt")
 natural_positions=sorted(natural(p["position"]))
 if pos is None and len(natural_positions)==1:pos=natural_positions[0]
 if pos is not None and pos not in natural_positions:raise ValueError("Position nicht natürlich im Index belegt")
 result=dict(identity_context=scope_identity(doc,src,day),schema="leo.soll_ist.v1",day=day,source_revision=src,player=strip(p),compass=[p["scores"][k] for k in p["scores"] if p["scores"][k]["applicable"]],
             position=pos,alternatives=natural_positions,club_observation=actual_doc(root,doc,uid),comparisons=[],
             limit="Attribut-Perzentil und Leistungs-Perzentil in derselben belegten natürlichen Positionsgruppe und Liga-Saison-Stichprobe. Kein erwarteter Matchwert, keine Ursachenbehauptung. Unterschied ≥15 Perzentilpunkte = Prüfhinweis, kein Urteil.")
 if pos not in APPLY:return result|{"state":"Position zur Vergleichsgruppe wählen"}
 with closing(connect(root/"Scouting.sqlite")) as db:
  db.row_factory=sqlite3.Row
  try:e={r["uid"]:json.loads(r["doc"]) for r in db.execute("select uid,doc from gem_season where src=?",(src,))}
  except sqlite3.Error:e={}
  own=e.get(str(uid))
  if not own:return result|{"state":"NICHT VERFÜGBAR: Saisonleistung für diese exakte Scouting-Revision fehlt."}
  result["league_sample"]={"minutes":own.get("minutes"),"competition":own.get("competition"),"benchmark":own.get("benchmark")}
  if type(own.get("minutes")) not in (int,float) or own["minutes"]<450 or not own.get("benchmark"):return result|{"state":"Kleine oder nicht vergleichbare Stichprobe"}
  cats=APPLY[pos];pool={k:[] for k in cats}
  counts=Counter(r[0] for r in db.execute("select tag from players where src=?",(src,)) if r[0] in e)
  for r in db.execute("select tag,position,raw from players where src=?",(src,)):
   sample=e.get(r["tag"])
   if not sample or counts[r["tag"]]!=1 or pos not in natural(r["position"]) or sample.get("benchmark")!=own["benchmark"] or (sample.get("minutes") or 0)<450:continue
   attr=from_raw(r["raw"],r["position"],cats)
   for cat in cats:
    values=[value(sample,k) for k in CATEGORIES[cat]]
    if attr[cat]["complete"] and attr[cat]["value"] is not None and all(x is not None for x in values):
     pool[cat].append((attr[cat]["value"],*values))
  for cat in cats:
   attr=measured(p,cat);actual=[value(own,k) for k in CATEGORIES[cat]];rows=pool[cat]
   if attr is None or any(x is None for x in actual) or len(rows)<12:continue
   cols=[sorted(col) for col in zip(*rows)]
   ap=pct(cols[0],attr)
   vals=[100-pct(col,v) if k in LOWER_IS_BETTER else pct(col,v) for k,col,v in zip(CATEGORIES[cat],cols[1:],actual)]
   pp=round(mean(vals),1);gap=round(pp-ap,1)
   result["comparisons"].append(dict(key=cat,label=NAMES[cat],n=len(rows),attribute_percentile=ap,performance_percentile=pp,gap=gap,metrics=dict(zip(CATEGORIES[cat],actual)),flag="Ist unter Attributrang prüfen" if gap<=-15 else "Ist über Attributrang prüfen" if gap>=15 else "kein großer Rangabstand"))
 return result|{"state":"BERECHNET" if result["comparisons"] else "NICHT VERFÜGBAR: kein vollständiger Vergleich"}

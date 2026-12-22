"""CPU-only next opposition worksheet. No native opponent team UID inferred from names."""
from pathlib import Path
from contextlib import closing
from collections import Counter
from statistics import median,mean
import json,sys,sqlite3
from team_compass46 import checked,players,measured,verified_packet,group_slot,scope_identity
from role_panel import natural
from ability_compass46 import from_raw,NAMES
from offline_data4 import connect
from source_plan341 import accepted,team_archive_context
from manual_tactics import snapshot_id
from wolke_store import club_profile,archive_revision
import post_match_archive as pm

def upcoming(club,day):
 return sorted([f for f in (club or {}).get("future",[]) if isinstance(f.get("day"),str) and f["day"]>day and f.get("name")],key=lambda f:(f["day"],f["name"],f.get("competition_id") or 0))

def selected_fixture(club,day,req):
 rows=upcoming(club,day)
 if not rows:return None
 if req.get("fixture_day"):
  hits=[f for f in rows if (f["day"],f["name"],f.get("competition_id"),f.get("home"))==(req["fixture_day"],req.get("opponent"),req.get("competition_id"),req.get("home"))]
 else:hits=[f for f in rows if f["day"]==rows[0]["day"]]
 if len(hits)!=1:raise ValueError("Termin nicht eindeutig: bitte ausdruecklich auswaehlen")
 return hits[0]

GROUPS={"cb":{"dc","sw"},"right":{"dr","wbr"},"left":{"dl","wbl"},"mid":{"dm","mc","amc"},"striker":{"stc"},"gk":{"gk"},"wing_right":{"amr","mr"},"wing_left":{"aml","ml"}}

def candidate_groups(root,src,name):
 with closing(connect(root/"Scouting.sqlite")) as db:
  db.row_factory=sqlite3.Row
  raw=db.execute("select tag,name,club,position,raw,ca from players where src=? and club=? collate binary order by ca desc,tag",(src,name)).fetchall()
  tags={r["tag"] for r in raw if isinstance(r["tag"],str) and r["tag"].isascii() and r["tag"].isdecimal() and int(r["tag"])>0}
  counts=dict(db.execute("select tag,count(*) from players where src=? and tag in ("+",".join("?"*len(tags))+") group by tag",(src,*sorted(tags)))) if tags else {}
 candidates=[]
 for r in raw:
  if counts.get(r["tag"])!=1 or type(r["ca"]) is not int or r["ca"]<=0:continue
  q=dict(r);q["uid"]=int(q.pop("tag"));q["scores"]=from_raw(q.pop("raw"),q["position"]);candidates.append(q)
 groups={g:[p for p in candidates if natural(p["position"])&pos][:3] for g,pos in GROUPS.items()}
 return groups,len(raw),len(candidates)

def own_groups(root,doc,src,tactic_idx):
 xi=doc["stored_selection"]["starters"]
 if len(xi)!=11 or len({v.get("player_uid") for v in xi})!=11:raise ValueError("Startelf nicht eindeutig")
 found=players(root,src,[v.get("player_uid") for v in xi]);slots={v["slot"]:verified_packet(v,found,doc["team"]["team_id"]) for v in xi}
 groups={phase:{g:[] for g in GROUPS} for phase in ("mb","ob")};unknown={"mb":0,"ob":0}
 if tactic_idx==-1:
  for phase in groups:
   for s in slots.values():
    if s is None:unknown[phase]+=1;continue
    for g,pos in GROUPS.items():
     if natural(s["position"])&pos:groups[phase][g].append(s)
  return groups,unknown,"Gespeicherte XI / natuerliche Positionen, keine tatsaechliche Aufstellung je Phase"
 if type(tactic_idx) is not int or not 0<=tactic_idx<len(doc["tactics"]):raise ValueError("Taktikauswahl ungueltig")
 t=doc["tactics"][tactic_idx];pairs=t["display"]["slots_by_mb_identity"]
 if len(pairs)!=11 or {p["mb_slot"] for p in pairs}!=set(slots) or len({p["ob_slot"] for p in pairs})!=11:raise ValueError("Taktikslots nicht eindeutig")
 for phase in groups:
  for pair in pairs:
   s=slots[pair["mb_slot"]];_,pos=group_slot(pair,phase)
   if s is None or pos is None:unknown[phase]+=1;continue
   for g,positions in GROUPS.items():
    if pos in positions:groups[phase][g].append(s)
 return groups,unknown,t["identity"]["native_name"]+" / ausdruecklich gewaehlte MB/OB-Slots, keine historische oder aktuelle Matchrolle"

def union(*groups):
 return list({p["uid"]:p for group in groups for p in group}.values())

def metric(ps,key):
 rows=[{"uid":p["uid"],"name":p["name"],"position":p["position"],"value":measured(p,key)} for p in ps]
 vals=[r["value"] for r in rows if r["value"] is not None]
 return {"axis":key,"label":NAMES[key],"count":len(vals),"expected":len(rows),"mean":round(mean(vals),1) if vals else None,"low":min(vals) if vals else None,"high":max(vals) if vals else None,"players":rows}

def matchup_reason(a,b,flag):
 if flag=="NICHT AUSREICHEND BELEGT":
  return f"Eigene Werte {a['count']}/{a['expected']}, Gegner {b['count']}/{b['expected']}. Vollständige eigene Werte und mindestens zwei vollständige Gegnerprofile nötig."
 if flag.endswith("VORTEIL"):
  return f"Eigener Mittelwert {a['mean']:.1f} vs. höchster Gegnerwert {b['high']:.1f} (+{a['mean']-b['high']:.1f} Punkte)."
 if flag.endswith("NACHTEIL"):
  return f"Eigener Mittelwert {a['mean']:.1f} vs. niedrigster Gegnerwert {b['low']:.1f} ({a['mean']-b['low']:.1f} Punkte)."
 return f"Eigener Mittelwert {a['mean']:.1f}; Gegner {b['low']:.1f}–{b['high']:.1f}. Kein klarer Abstand nach der 5-Punkte-Testregel."

def matchup(title,own,oa,other,ob,advantage,disadvantage,neutral,risk):
 a,b=metric(own,oa),metric(other,ob)
 if not a["count"] or a["count"]!=a["expected"] or b["count"]<2 or b["count"]!=b["expected"]:
  flag="NICHT AUSREICHEND BELEGT";action=neutral
 elif a["mean"]>=b["high"]+5:
  flag="TEST / MOEGLICHER VORTEIL";action=advantage
 elif a["mean"]<=b["low"]-5:
  flag="TEST / MOEGLICHER NACHTEIL";action=disadvantage
 else:flag="TEST / OFFEN";action=neutral
 return {"title":title,"status":flag,"own":a,"opponent":b,"action":action,"reason":matchup_reason(a,b,flag),"risk":risk,"limit":"Kompass-Heuristik, keine Match-Engine-Prognose; Gegnerkandidaten nach CA, keine bestaetigte Elf. 5-Punkte-Pruefschwelle nicht kalibriert."}

def historical(root,doc,name,day,allowed_ids=None):
 _,_,scope=team_archive_context(root);matches=[]
 with closing(pm.open_readonly(root/'LEO-Nachspiel.sqlite')) as db:
  rows=db.execute("select m.id,m.branch,m.day,m.own,m.opponent from match m join branch b on b.id=m.branch where b.scope=? and m.day<=? order by m.day desc,m.id desc",(scope,day)).fetchall()
  for mid,branch,played,team,opp in rows:
   if team!=doc["team"]["team_id"] or (allowed_ids is not None and mid not in allowed_ids):continue
   rev=archive_revision(pm.snapshots(db,branch,mid),day)
   if not rev:continue
   v=pm.view_match(db,branch,mid,rev["digest"])
   if v.get("opponent")!=name or v.get("opponent_id")!=opp or v.get("team_id")!=team or v.get("date")!=played:continue
   keys=("shots","expected_goals","offsides","crosses_attempted","crosses_completed","headers_won","aerial_challenges_attempted","passes_attempted","passes_completed","tackles_attempted","tackles_completed")
   # These are actual historical counters, not a scout on the future opponent.
   matches.append({"match_id":mid,"branch":branch,"day":played,"own_team_uid":team,"opponent_team_uid":opp,"revision":rev["digest"],"score":[v.get("gf"),v.get("ga")],"own":{k:(v.get("own") or {}).get(k) for k in keys},"other":{k:(v.get("other") or {}).get(k) for k in keys}})
   if len(matches)==5:break
 return matches

def report(root,req,allowed_history_ids=None):
 root,doc,src,day=checked(root);rev=snapshot_id(doc)
 if req.get("revision")!=rev:raise ValueError("Datenstand gewechselt")
 club=club_profile(root,doc);f=selected_fixture(club,day,req)
 result={"schema":"leo.next_opponent.v1","revision":rev,"identity_context":scope_identity(doc,src,day),"day":day,"fixture":f,"catalogue_day":club.get("date") if club else None,"opponent_team_uid":None,"status":"NICHT VERFUEGBAR","cards":[],"history":[],"candidate_count":0,"valid_candidates":0}
 if f is None:return result|{"note":"Kein eindeutig zukuenftiger Termin im akzeptierten Klubkatalog."}
 name=f["name"];g,total,valid=candidate_groups(root,src,name);own,unknown,tactic=own_groups(root,doc,src,req.get("tactic_index",-1));mb=own["mb"];ob=own["ob"]
 result.update(status="TEST / MATCHPLAN",candidate_count=total,valid_candidates=valid,tactic=tactic,unknown=unknown,history=historical(root,doc,name,day,allowed_history_ids))
 result["cards"]=[
  matchup("Hohe Flanken / Lufthoheit",mb["striker"],"air",g["cb"],"air","Hohe Flanken auf unsere Luftzielspieler als Test.","Eher flache Hereingaben, zurueckgelegte Baelle und kurze Kombinationen testen.","Flache und hohe Hereingaben in kleinen Abschnitten vergleichen.","Torwart-Strafraumfaehigkeit und echte Laufwege separat pruefen."),
  matchup("Flanke zum Torwart / Strafraum",mb["striker"],"air",g["gk"],"keeper_box","Hohe Hereingaben gezielt testen, nicht blind erzwingen.","Flanken weg vom Torwart, flach oder rueckwaerts zum Abschluss testen.","Position und Zugriff des tatsaechlichen Torwarts beobachten.","Verschiedene Kompassachsen; keine direkte Fangquote oder Abschlusswahrscheinlichkeit."),
  matchup("Unsere linke Seite gegen deren rechte",union(mb["wing_left"],mb["left"]),"control",g["right"],"ground","Links Ball am Fuss und Ueberladungen im Eins gegen Eins testen.","Links schnelle Ablagen und Hinterlaufen statt isolierter Dribblings.","Rechten Gegnerverteidiger im Spiel pruefen, dann entscheiden.","Eigene linke und gegnerische rechte Seite; Restverteidigung beim Hinterlaufen sichern."),
  matchup("Unsere rechte Seite gegen deren linke",union(mb["wing_right"],mb["right"]),"control",g["left"],"ground","Rechts Ball am Fuss und Ueberladungen im Eins gegen Eins testen.","Rechts schnelle Ablagen und Hinterlaufen statt isolierter Dribblings.","Linken Gegnerverteidiger im Spiel pruefen, dann entscheiden.","Eigene rechte und gegnerische linke Seite; nicht spiegelverkehrt verwechseln."),
  matchup("Lange Baelle hinter die Abwehr",union(mb["striker"],mb["wing_left"],mb["wing_right"]),"tempo",g["cb"],"tempo","Bei beobachteter hoher Abwehrlinie Tiefenbaelle in Laufwege testen.","Eher nicht auf reine Laufduelle setzen; Baelle in den Fuss und kurze Kombinationen.","Erst Abwehrhoehe beobachten; direkte und kurze Zuspiele vergleichen.","Tempo sagt nichts ueber tatsaechliche Abwehrhoehe oder Abseitsfalle."),
  matchup("An den Fuss / ausdribbeln",union(mb["striker"],mb["wing_left"],mb["wing_right"]),"control",g["cb"],"ground","Zentrale Anspiele in den Fuss, Drehung oder Doppelpass im letzten Drittel testen.","Direkte Ablagen, freie Mitspieler und Seitenwechsel statt erzwungenem Dribbling.","Aufnahme unter Druck beobachten; Anspiel in den Fuss bleibt Option.","Ballverluste in zentralen Raeumen begrenzen; verschiedene Achsen, kein Duellmodell."),
  matchup("Pressing auf Gegneraufbau",union(ob["striker"],ob["wing_left"],ob["wing_right"]),"press",union(g["cb"],g["mid"]),"build","Koordiniert die Innenverteidiger und ersten zentralen Passempfaenger pressen testen.","Pressingausloeser selektiv setzen; nicht blind hoch anlaufen.","Erste Passwege und reale Pressingresistenz im Spiel beobachten.","Wenn erste Linie ueberspielt wird, drohen offene zentrale Raeume."),
  matchup("Abwehr gegen gegnerische Luftzielspieler",ob["cb"],"air",g["striker"],"air","Luftduelle annehmen; zweite Baelle sichern.","Flanken am Ursprung verhindern und hohe Zuspiele nicht einladen.","Gegnerischen Zielspieler und Flankenhoehe im Spiel feststellen.","Keine Zuordnung individueller Schuld aus Attributen."),
  matchup("Eigener Aufbau gegen Pressing",union(mb["cb"],mb["mid"]),"build",union(g["striker"],g["wing_right"],g["wing_left"]),"press","Ruhigen Aufbau mit klaren Anspielstationen testen.","Gegnerische erste Pressinglinie mit gezielten ueberspielenden Paessen vermeiden; zweiten Ball absichern.","Pressinghoehe im Spiel lesen, kurze und direkte Ausloeser vorbereiten.","Unbekannte reale Pressingintensitaet; keine automatische Teamanweisung.")]
 result["note"]="Termin aus datiertem Klubkatalog; zukuenftige Gegner-Team-UID nicht geliefert. Exakter Clubname im selben Scouting-Stand ist nur Kandidatensuche. Je natuerlicher Positionsgruppe maximal drei CA-staerkste eindeutig UID-gepruefte Kandidaten (auch Jugend-/Reserve moeglich), keine vorhergesagte Startelf. Historie nach exakt gleichem Namen und belegter damaliger Team-UID, nicht automatisch gleich zukuenftiger Gegner. Abseitsfalle, defensive Linienhoehe, Pass-/Flankenhoehe und individuelle Ursachen ohne Ereignisbeleg offen. Alle Vorschlaege sind reversible Matchplan-Tests."
 if checked(root)[2]!=src or snapshot_id(accepted(root))!=rev:raise ValueError("Datenstand waehrend Auswertung gewechselt")
 return result

def row(label,value,detail="",score=None):return {"label":label,"value":str(value),"detail":detail,"score":score}
def ui(root,req):
 x=report(root,req);f=x["fixture"];sections=[]
 if not f:return {"schema":"leo.compass.ui.v1","revision":x["revision"],"day":x["day"],"title":"Naechster Gegner - kein Termin belegt","sections":[],"note":x["note"]}
 sections.append({"title":"01  /  SPIEL & DATENSTAND","note":x["tactic"],"rows":[row("Termin",f["day"],"Heim" if f["home"] else "Auswaerts"),row("Wettbewerbsreferenz",f.get("competition_id"),"Saisonjahr "+str(f.get("season"))),row("Spielplankatalog",x["catalogue_day"],"nicht als live bestaetigt"),row("Gegnerkatalog",x["candidate_count"],str(x["valid_candidates"])+" eindeutige UID-Kandidaten; keine bestaetigte Elf"),row("Unbekannte eigene Slots",str(x["unknown"]["mb"])+" / "+str(x["unknown"]["ob"]),"MB / OB") ]})
 for i,c in enumerate(x["cards"],2):
  a,b=c["own"],c["opponent"]
  def r(m,side):return [row(side+" / "+m["label"],"-" if m["mean"] is None else str(m["mean"]),str(m["count"])+"/"+str(m["expected"])+" belegt; Spanne "+str(m["low"])+"-"+str(m["high"]),m["mean"])] + [row(v["name"],"-" if v["value"] is None else str(v["value"]),v["position"]+" | UID "+str(v["uid"]),v["value"]) for v in m["players"]]
  sections.append({"title":f"{i:02}  /  "+c["title"],"note":c["status"]+" | "+c["action"]+" Risiko: "+c["risk"],"action":c["action"],"status":c["status"],"reason":c["reason"],"risk":c["risk"],"rows":r(a,"Eigene")+r(b,"Gegnerkandidaten")})
 hs=x["history"]
 sections.append({"title":"11  /  ABSEITS, HISTORISCHE DUELLE & BELEGE","note":"Exakter Namensabgleich, keine bestaetigte UID des kommenden Gegners. Abseitszaehler beweist keine Abseitsfalle. " + ("Kein frueheres direktes Duell im akzeptierten Archiv." if not hs else "Nur datierte direkte Duelle, keine aktuellen Gegnerdaten."),"rows":[row(h["day"]+" | Spiel "+str(h["match_id"]),str(h["score"][0])+":"+str(h["score"][1]),"Gegner-ID "+str(h["opponent_team_uid"])+" | Abseits eigene/gegner "+str(h["own"]["offsides"])+"/"+str(h["other"]["offsides"])+" | xG "+str(round(h["own"]["expected_goals"],2) if h["own"]["expected_goals"] is not None else "-")+" / "+str(round(h["other"]["expected_goals"],2) if h["other"]["expected_goals"] is not None else "-")+" | Flanken angekommen/versucht "+str(h["own"]["crosses_completed"])+"/"+str(h["own"]["crosses_attempted"])+" vs "+str(h["other"]["crosses_completed"])+"/"+str(h["other"]["crosses_attempted"])) for h in hs]})
 return {"schema":"leo.compass.ui.v1","revision":x["revision"],"day":x["day"],"title":f["name"]+" | Taktischer Matchplan","note":x["note"],"sections":sections,"alternatives":[]}

if __name__=="__main__":
 try:res=ui(Path(sys.argv[1]),json.loads(sys.stdin.buffer.read(8193)))
 except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as e:res={"error":str(e)[:250]}
 print(json.dumps(res,ensure_ascii=True,allow_nan=False))

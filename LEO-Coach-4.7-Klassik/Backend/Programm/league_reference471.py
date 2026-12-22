"""Shared versioned league reference. Read only; current career overrides base.
Player candidate attributes are never imported from a different snapshot.
"""
from pathlib import Path
import sqlite3,statistics
from contextlib import closing
from ability_compass46 import from_attrs
DB=Path(__file__).resolve().parents[3]/"Daten"/"LEO-Liga-Referenz-FM27.sqlite"
POS=("gk","sw","dc","dl","dr","dm","ml","mc","mr","aml","amc","amr","stc","wbl","wbr")
AXES={
 "gk":("keeper","keeper_box","keeper_build"),"dc":("ground","air","defense","tempo","build","intelligence"),
 "sw":("ground","air","defense","tempo","build","intelligence"),
 "dl":("ground","tempo","endurance","control","cross","defense"),"dr":("ground","tempo","endurance","control","cross","defense"),
 "wbl":("ground","tempo","endurance","control","cross","defense"),"wbr":("ground","tempo","endurance","control","cross","defense"),
 "dm":("defense","ground","build","intelligence","control","press"),
 "mc":("build","control","creativity","progress","press","endurance"),
 "amc":("creativity","control","progress","offense","intelligence"),
 "ml":("tempo","control","cross","progress","offense","endurance"),"mr":("tempo","control","cross","progress","offense","endurance"),
 "aml":("tempo","control","cross","progress","offense","endurance"),"amr":("tempo","control","cross","progress","offense","endurance"),
 "stc":("offense","finish","air","tempo","control","intelligence")}
def open_ref():
 return sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)
def active(root):
 try:
  from source_plan341 import accepted
  from wolke_store import career_key
  doc=accepted(root);key=career_key(doc)
  return (key,doc["team"]["team_id"],doc["team"]["club_uid"]) if key else None
 except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
def latest(db,root):
 identity=active(root)
 if not identity:return None
 career,tid,cid=identity
 from source_plan341 import accepted
 doc=accepted(root)
 # The regression suite retains its historical reference independently.
 frozen=(Path(root).resolve().parents[1]/"isolated-test.flag").is_file()
 digest=None
 if frozen:
  row=db.execute("select source_id,game_date from source where source_type='CAREER' and career_id=? order by game_date desc,created_utc desc limit 1",(career,)).fetchone()
 else:
  import json
  meta=Path(doc["source"]["file"]).with_suffix(".origin.json")
  digest=json.loads(meta.read_bytes()).get("digest") if meta.is_file() else None
  row=db.execute("select source_id,game_date from source where source_type='CAREER' and career_id=? and game_date<=? order by (source_id like ?) desc,game_date desc,created_utc desc limit 1",(career,doc["source"]["game_date"],"%:"+str(digest))).fetchone()
 if not row:return None
 t=db.execute("select league_uid,team_kind from career_team where source_id=? and team_id=? and club_uid=? and slot=0",(row[0],tid,cid)).fetchone()
 if not t:return None
 g=db.execute("select gender from club where source_id=? and club_uid=?",(row[0],cid)).fetchone()
 return dict(source=row[0],day=row[1],team_id=tid,club_uid=cid,league_uid=t[0],gender=g[0] if g else None,kind=t[1],revision_exact=bool(digest and row[0].endswith(":"+digest)), frozen_reference=frozen)
def catalog(root):
 try:
  with closing(open_ref()) as db:
   current=latest(db,root)
   base=db.execute("select source_id from source where source_type='BASE' order by created_utc desc limit 1").fetchone()
   sources=([current["source"]] if current else [])+([base[0]] if base else [])
   result={}
   for sid in sources:
    date=current["day"] if current and sid==current["source"] else "Basis 2700"
    for uid,name,gender,n in db.execute("select l.league_uid,l.name,d.gender,max(d.n) from league l join league_distribution d using(source_id,league_uid) where l.source_id=? and d.position='all' group by l.league_uid,l.name,d.gender having max(d.n)>=20 order by l.name",(sid,)):
     label=f"{name} · {'Herren' if gender==0 else 'Frauen'} · {date} · ID {uid}"
     result[label]=(sid,uid,gender)
   auto=next((name for name,key in result.items() if current and key==(current["source"],current["league_uid"],current["gender"])),None)
   return result,auto,current
 except (OSError,sqlite3.Error):return {},None,None
def ref_context(root,selected,position,fallback):
 try:
  with closing(open_ref()) as db:
   cur=latest(db,root) if selected=="AUTO" else None
   key=(cur["source"],cur["league_uid"],cur["gender"]) if cur else selected if isinstance(selected,tuple) else None
   if not key or None in key:return fallback
   sid,lid,gender=key;pos=position or "all"
   src=db.execute("select source_type,game_date from source where source_id=?",(sid,)).fetchone()
   name=db.execute("select name from league where source_id=? and league_uid=?",(sid,lid)).fetchone()
   if not src or not name:return fallback
   def read(s,l,p):
    values={}
    for cohort in ("ESTABLISHED_3_SEASONS","ALL_CLUBS"):
     for a,n,m,lo,hi,p90 in db.execute("select attribute_key,club_count,median,p25,p75,p90 from league_club_strength where source_id=? and league_uid=? and gender=? and position=? and cohort=? and club_count>=6 and median is not null",(s,l,gender,p,cohort)):
      values.setdefault(a,dict(median=m,p25=lo,p75=hi,p90=p90,n=n,basis="etabliert" if cohort.startswith("EST") else "Vereinsschnitt"))
    for a,n,m,lo,hi,p90 in db.execute("select attribute_key,n,median,p25,p75,p90 from league_distribution where source_id=? and league_uid=? and gender=? and position=? and n>=20",(s,l,gender,p)):
     values.setdefault(a,dict(median=m,p25=lo,p75=hi,p90=p90,n=n,basis="Spielerquerschnitt"))
    return values
   vals=read(sid,lid,pos)
   for v in vals.values():v["basis"]=("Save "+src[1] if src[0]=="CAREER" else "Basis 2700")+" / "+v["basis"]
   if src[0]=="CAREER":
    base=db.execute("select source_id from source where source_type='BASE' limit 1").fetchone()
    native=db.execute("select database_uid from career_competition_identity where source_id=? and league_uid=?",(sid,lid)).fetchone()
    if base and native and native[0] is not None:
     for k,v in read(base[0],native[0],pos).items():
      v["basis"]="Basis-Ersatz / "+v["basis"];vals.setdefault(k,v)
   return {"source_id":sid,"league_uid":lid,"fallback":fallback,"label":name[0]+" · "+(src[1] or "Basis 2700")+" · "+pos,"stats":vals}
 except (OSError,sqlite3.Error,TypeError,IndexError):return fallback

def positional_score(values,pos):
 axes=AXES.get(pos)
 if not axes:return None
 from ability_compass46 import evaluate
 scores=[evaluate(values,pos,x) for x in axes]
 values=[v["value"] for v in scores if v["complete"] and v["value"] is not None]
 return round(statistics.mean(values),1) if len(values)==len(axes) else None

GOALS=("Startelfverstärkung","Qualitätssprung","Kaderbreite","Nachfolger","Schnäppchen","Spezialist")
def position_starters(root,position,day):
 from source_plan341 import accepted
 from manual_tactics import selected
 d=accepted(root)
 if d["source"]["game_date"]!=day:return None,set(),set()
 xi={x["slot"]:x["player_uid"] for x in d["stored_selection"]["starters"]}
 if len(xi)!=11 or len(set(xi.values()))!=11:return None,set(),set()
 pick=selected(root,d)
 tactics=[pick] if pick else d["tactics"]
 if not tactics:return None,set(),set()
 names={"Torwart":"gk","Innenverteidiger":"dc","Libero":"sw","Linksverteidiger":"dl","Rechtsverteidiger":"dr","Defensives Mittelfeld":"dm","Linkes Mittelfeld":"ml","Zentrales Mittelfeld":"mc","Rechtes Mittelfeld":"mr","Linksaußen":"aml","Offensives Mittelfeld zentral":"amc","Rechtsaußen":"amr","Stürmer zentral":"stc","Linker Flügelverteidiger":"wbl","Rechter Flügelverteidiger":"wbr"}
 votes={i:[] for i in xi}
 for tactic in tactics:
  pairs=tactic["display"]["slots_by_mb_identity"]
  if len(pairs)!=11 or set(x["mb_slot"] for x in pairs)!=set(xi):return None,set(),set()
  for pair in pairs:
   phases=[pair[k].get("positions",[]) for k in ("mb","ob")]
   known={names.get(z.get("de")) for phase in phases for z in phase if z.get("status")=="mapped_known_position"}
   votes[pair["mb_slot"]].append(True if position in known else None if any(len(phase)!=1 or any(z.get("de") not in names for z in phase) for phase in phases) else False)
 matching={xi[k] for k,v in votes.items() if all(x is True for x in v)}
 ambiguous={xi[k] for k,v in votes.items() if any(x is True for x in v) and not all(x is True for x in v)}
 return not ambiguous,matching,set(xi.values())

def squad_context(root,position):
 if position not in AXES:return None
 try:
  with closing(open_ref()) as db:
   current=latest(db,root)
   if not current or current["kind"]!="senior":return None
   if not current["frozen_reference"] and not current["revision_exact"]:return None
   keys=[x[0] for x in db.execute("select key from attribute_definition order by attr_index")]
   idx=POS.index(position);scores=[]
   has_details=db.execute("select 1 from sqlite_master where type='table' and name='career_own_player'").fetchone()
   details={x[0]:x[1:] for x in db.execute("select player_uid,name,age,pa,wage,contract_end,transfer_value from career_own_player where source_id=?",(current["source"],))} if has_details else {}
   complete=False;starters=set()
   if has_details:
    status=db.execute("select complete from career_selection_status where source_id=? and team_id=?",(current["source"],current["team_id"])).fetchone()
    complete=bool(status and status[0])
    if complete:starters={x[0] for x in db.execute("select player_uid from career_selection where source_id=? and team_id=? and substitute=0",(current["source"],current["team_id"]))}
   if not (Path(root).resolve().parents[1]/"isolated-test.flag").is_file():
    proof,matched,all_xi=position_starters(root,position,current["day"])
    complete=bool(complete and proof is True and starters==all_xi)
    starters=matched if complete else set()
   else:all_xi=starters
   for uid,positions,attrs,ca in db.execute("select player_uid,positions,attributes,ca from player where source_id=? and team_uid=? and club_uid=? and attributes is not null",(current["source"],current["team_id"],current["club_uid"])):
    if not positions or positions[idx]<18:continue
    values={k:v for k,v in zip(keys,attrs) if 1<=v<=20};val=positional_score(values,position)
    if val is None:continue
    axes=from_attrs(values,position)
    detail=details.get(uid,(f"Spieler {uid}",None,None,None,None,None))
    scores.append(dict(uid=uid,score=val,name=detail[0],age=detail[1],pa=detail[2],wage=detail[3],ca=ca,starter=(True if uid in starters else None if uid in all_xi else False) if complete else None,axes={k:d["value"] for k,d in axes.items() if d["complete"]}))
   if not scores:return None
   scores.sort(key=lambda d:d["score"],reverse=True)
   return current|{"position":position,"best":scores[0]["score"],"median":round(statistics.median(d["score"] for d in scores),1),"count":len(scores),"own_uids":[d["uid"] for d in scores],"players":scores,"xi_complete":complete}
 except (OSError,sqlite3.Error,TypeError,IndexError):return None
def squad_compare(raw,position,context,player_uid=None,candidate_day=None,goal="Startelfverstärkung",gap=3,candidate=None,ability=()):
 if not context:return None
 from gem_intelligence import adjusted_attributes
 from ability_compass46 import NAMES
 candidate=candidate or {}
 values=adjusted_attributes(raw);score=positional_score(values,position)
 if score is None:return {"score":None,"delta":None,"status":"Prüfen","qualified":None,"detail":"Kadervergleich nicht vollständig."}
 players=context["players"];starters=[p for p in players if p["starter"] is True];reserves=[p for p in players if p["starter"] is False]
 opponent=players[0];delta=round(score-opponent["score"],1);qualified=None;detail=""
 if goal=="Startelfverstärkung":
  opponent=min(starters,key=lambda x:x["score"],default=None)
 elif goal=="Kaderbreite":
  opponent=max(reserves,key=lambda x:x["score"],default=None)
 elif goal=="Nachfolger":
  opponent=max(starters,key=lambda x:((x["age"] or -1),-x["score"]),default=None)
 elif goal=="Schnäppchen":
  opponent=min(players,key=lambda x:abs(x["score"]-score))
 elif goal=="Spezialist":
  axes=from_attrs(values,position)
  keys=[k for k,_ in ability] or AXES[position]
  matches=[]
  for k in keys:
   if k not in axes or not axes[k]["complete"]:continue
   pool=[p for p in players if p["axes"].get(k) is not None]
   if pool:
    other=max(pool,key=lambda p:p["axes"][k]);matches.append((round(axes[k]["value"]-other["axes"][k],1),k,other,axes[k]["value"]))
  if matches:
   delta,key,opponent,val=max(matches,key=lambda z:z[0]);qualified=delta>=gap
   detail=f"{NAMES[key]} {val:.1f} vs. {opponent['name']} {opponent['axes'][key]:.1f}; Spezialistenabstand {delta:+.1f}."
  else:opponent=None
 if not opponent:
  return {"score":score,"delta":None,"status":"Prüfen","qualified":None,"detail":"Kein eindeutig belegter Positionsvergleich für dieses Transferziel. Gespeicherte XI/Bank oder Position fehlt."}
 if goal!="Spezialist":delta=round(score-opponent["score"],1)
 if goal in ("Startelfverstärkung","Qualitätssprung","Kaderbreite"):
  qualified=delta>=gap
 elif goal=="Nachfolger":
  pa=candidate.get("pa");age=candidate.get("age")
  if type(pa) is int and type(age) is int and type(opponent["ca"]) is int and type(opponent["age"]) is int:
   qualified=pa>opponent["ca"] and age<opponent["age"] and delta>=-max(10,gap)
   detail=f"PA {pa} vs CA {opponent['ca']}; Alter {age} vs {opponent['age']}. Entwicklungsoption, kein zukünftiger Positionsscore garantiert."
 elif goal=="Schnäppchen":
  fin=(candidate.get("advanced") or {}).get("financial") or {}
  if not fin and candidate.get("detail_z"):
   try:
    import zlib,json
    fin=json.loads(zlib.decompress(candidate["detail_z"])).get("financial",{})
   except (ValueError,TypeError):pass
  cost=fin.get("cost_12m");w=opponent.get("wage")
  if type(cost) in (int,float) and type(w) in (int,float) and fin.get("known") is not None:
   qualified=abs(delta)<=gap and cost<52*w
   detail=f"Belegter Preis + bisheriges Kandidatengehalt (12 Monate) {cost:,.0f}; eigene Weiterbeschäftigung {52*w:,.0f}. Vertragsverhandlung offen."
  else:detail="Belastbarer Kaufpreis oder Gehaltsdaten fehlen – kein Schnäppchen behauptet."
 if player_uid in context["own_uids"] and candidate_day==context["day"]:qualified=False;detail+=" Eigener Spieler."
 differing=bool(candidate_day and candidate_day!=context["day"])
 status=("TEST · passt" if qualified else "Kein Plus" if qualified is False else "Prüfen")
 if differing:status+=" ?"
 return {"score":score,"delta":delta,"status":status,"qualified":qualified,"differing":differing,
 "detail":f'{goal}: {position.upper()} {score:.1f}/100 vs {opponent["name"]} {opponent["score"]:.1f}; Abstand {delta:+.1f}. Kader {context["day"]}, Suchdaten {candidate_day or "offen"}; Mindestabstand {gap:g}. Gespeicherte XI / natürliche Position. '+detail}

"""GEM 4.7.3: coaching-oriented, explainable shortlist (TEST, not engine probabilities)."""
from collections import defaultdict
from bisect import bisect_left,bisect_right
from contextlib import closing
from statistics import median
import json,math,sqlite3
from role_panel import natural

PRACTICE="Praxis-GEM"
YOUTH="Jugend-GEM (U21)"
FINISH="Sturmduo: Knipser"
LINK="Sturmduo: Verbinder"
FOCUSES=(PRACTICE,YOUTH,FINISH,LINK)
DUO=(FINISH,LINK)
MAX_RESULTS=26
MIN_MINUTES=450
BENCH_MIN=12
RULES={
 FINISH:{"finishing":13,"offtheball":13,"anticipation":11,"composure":12,"acceleration":12,"pace":12},
 LINK:{"firsttouch":12,"passing":12,"vision":12,"decisions":12,"teamwork":11,"strength":11}
}
WEIGHTS={
 FINISH:{"finishing":5,"offtheball":5,"anticipation":4,"composure":4,"acceleration":4,"pace":4},
 LINK:{"firsttouch":4,"passing":5,"vision":5,"decisions":5,"teamwork":3,"strength":3}
}
METRIC_WEIGHTS={"goal":{"npG":.45,"npXG":.40,"SoT":.15},
                "assist":{"xA":.50,"KP":.35,"A":.15},
                "keeper":{"save_pct":1}}
SCALES={"npG":.65,"npXG":.70,"SoT":2.5,"xA":.40,"KP":2.8,"A":.40,"save_pct":.80}

def num(x):
 return float(x) if type(x) in (float,int) and math.isfinite(x) and x>=0 else None

def age_band(age):
 return "U20" if age<20 else "20-23" if age<=23 else "24+" if age<=100 else "?"

def metric_values(perf):
 if not perf or perf.get("benchmark")!="a-team-league-save-wide":return {}
 m=num(perf.get("minutes"))
 if not m:return {}
 out={}
 g,p=num(perf.get("goals")),num(perf.get("penalties"))
 if g is not None and p is not None and p<=g:out["npG"]=(g-p)*90/m
 for k,label in (("non_penalty_expected_goals","npXG"),("shots_on_target","SoT"),("expected_assists","xA"),("key_passes","KP"),("assists","A")):
  v=num(perf.get(k))
  if v is not None:out[label]=v*90/m
 saves,attempts=num(perf.get("saves")),num(perf.get("shots_on_target_faced"))
 if saves is not None and attempts is not None and attempts>=20 and saves<=attempts:out["save_pct"]=saves/attempts
 return out

def task(lens,pos,focus):
 if focus==FINISH:return "goal"
 if focus==LINK:return "assist"
 if lens in ("goal","assist"):return lens
 if pos=="gk":return "keeper"
 if pos=="stc":return "goal"
 if pos in {"amc","aml","amr","ml","mr"}:return "assist"
 # Defender/midfielder counts depend deeply on team style; retain the selected
 # Eigenprofile's existing evidence, never turn tackle quantity into quality.
 return None

def context(db,src,root,level,cancel=None):
 """Join current career + exact save namespace; no base DB or stale fallback."""
 empty={"scope":{},"bins":{},"strength":{},"target":None,"own_club":None}
 if root is None:return empty
 try:
  from league_reference471 import open_ref,latest
  from wolke_store import active_scout
  if active_scout(root,db)!=src:return empty
  with closing(open_ref()) as rd:
   ref=latest(rd,root)
   if not ref or not ref.get("revision_exact"):return empty
   sid=ref["source"]
   records=rd.execute("""select p.player_uid,p.club_uid,t.team_id,t.league_uid,t.season_year,l.name,p.gender,p.ca
      from player p join career_team t on t.source_id=p.source_id and t.team_id=p.team_uid
      join league l on l.source_id=t.source_id and l.league_uid=t.league_uid
      where p.source_id=? and t.team_kind='senior' and p.gender=? and p.league_uid=t.league_uid""",(sid,ref["gender"]))
   scope={};clubs=defaultdict(list);duplicates=set()
   for uid,cid,tid,lid,season,name,gender,ca in records:
    uid=str(uid)
    if uid in scope:duplicates.add(uid);continue
    scope[uid]={"uid":uid,"club_uid":cid,"team_uid":tid,"league_uid":lid,"season":season,"league":name,"gender":gender,"source":sid,"day":ref["day"]}
    if type(ca)==int and 1<=ca<=200:clubs[(lid,tid)].append(ca)
   for uid in duplicates:scope.pop(uid,None)
   lev=defaultdict(list)
   for (lid,tid),vals in clubs.items():
    if len(vals)>=5:lev[lid].append(sum(vals)/len(vals))
   strength={lid:round(median(v),1) for lid,v in lev.items() if len(v)>=6}
   target=level.get("league_uid") if isinstance(level,dict) and level.get("source_id")==sid else None
  bins=defaultdict(list);seen=set()
  for i,r in enumerate(db.execute("""select p.tag,p.position,p.age,p.club,g.doc from players p
         join gem_season g on g.src=p.src and g.uid=p.tag where p.src=?""",(src,))):
   if i%256==0 and cancel and cancel.is_set():return empty
   uid=str(r[0]);s=scope.get(uid)
   if not s or uid in seen or type(r[2])!=int:continue
   seen.add(uid)
   d=json.loads(r[4])
   if not r[3] or r[3]!=d.get("club") or (num(d.get("minutes")) or 0)<MIN_MINUTES:continue
   values=metric_values(d)
   for pos in natural(r[1]):
    for k,v in values.items():
     bins[(s["league_uid"],pos,age_band(r[2]),k)].append(v)
     bins[(s["league_uid"],pos,"alle",k)].append(v)
  return {"scope":scope,"bins":{k:sorted(v) for k,v in bins.items()},"strength":strength,"target":target,"own_club":ref["club_uid"]}
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):return empty

def performance(row,perf,pos,lens,focus,ctx):
 uid=str(row["tag"]);scope=ctx["scope"].get(uid)
 minutes=num((perf or {}).get("minutes"))
 # A missing league mapping does not erase the actual original season facts;
 # it does forbid league-specific comparisons.
 scope=scope if scope and row["club"] and row["club"]==(perf or {}).get("club") else None
 values=metric_values(perf) if row["club"] and row["club"]==(perf or {}).get("club") else {}
 kind=task(lens,pos,focus);weights=METRIC_WEIGHTS.get(kind,{})
 age=row["age"];ranks={};counts={};labels={}
 for k in weights:
  if k not in values or not scope or type(age)!=int:continue
  for band in (age_band(age),"alle"):
   vals=ctx["bins"].get((scope["league_uid"],pos,band,k),())
   if len(vals)>=BENCH_MIN and minutes and minutes>=MIN_MINUTES:
    ranks[k]=50*(bisect_left(vals,values[k])+bisect_right(vals,values[k]))/len(vals)
    counts[k]=len(vals);labels[k]=band;break
 score=None
 if weights and minutes and minutes>=MIN_MINUTES and all(k in values for k in weights):
  # Shrink tiny samples toward neutral. Non-penalty xG tempers hot streaks.
  shrink=minutes/(minutes+900)
  absolute=sum(w*min(100,100*values[k]/SCALES[k]) for k,w in weights.items())
  if all(k in ranks for k in weights):absolute=.65*absolute+.35*sum(w*ranks[k] for k,w in weights.items())
  score=round(50+(absolute-50)*shrink,1)
  # Modest contextual only, not a transfer prediction: median of club CA means.
  if scope:
   own,target=ctx["strength"].get(scope["league_uid"]),ctx["strength"].get(ctx["target"])
   if own and target:score=round(max(0,min(100,score*max(.90,min(1.05,math.sqrt(own/target))))),1)
 return {"score":score,"minutes":minutes,"rates":{k:round(v,3) for k,v in values.items()},"percentiles":{k:round(v,1) for k,v in ranks.items()},
         "samples":counts,"bands":labels,"league":scope,"league_strength":ctx["strength"].get(scope["league_uid"]) if scope else None,
         "target_strength":ctx["strength"].get(ctx["target"]),"task":kind,
         "status":"BELEGT: Saisonwerte; Liga offen, Rolle nicht belegt" if score is not None and not scope else "BELEGT: Saisonwerte, Rolle nicht belegt" if score is not None else "PRÜFEN: keine ausreichenden passenden Leistungsbelege"}

def duo_fit(attrs,partner,focus):
 """Two-way role complement. Explicit hypothesis, never observed chemistry."""
 if not partner or focus not in DUO:return None
 other=partner["attrs"]
 want=WEIGHTS[focus];opposite=WEIGHTS[LINK if focus==FINISH else FINISH]
 def fit(a,w):
  return 5*sum(a[k]*v for k,v in w.items())/sum(w.values()) if all(type(a.get(k))==int and 1<=a[k]<=20 for k in w) else None
 a,b=fit(attrs,want),fit(other,opposite)
 if a is None or b is None:return None
 return {"score":round(.65*a+.35*b,1),"partner":partner["name"],"partner_uid":partner["uid"],
         "candidate_fit":round(a,1),"partner_fit":round(b,1),"status":"TEST: Rollenkomplement, keine beobachtete Synergie"}

def youth_basis(attrs,pos,age):
 mental={"gk":("decisions","concentration","positioning","anticipation","composure"),"dc":("decisions","concentration","positioning","anticipation","teamwork"),"sw":("decisions","concentration","positioning","anticipation","teamwork"),"dm":("decisions","anticipation","positioning","concentration","teamwork"),"mc":("decisions","vision","composure","teamwork","anticipation"),"amc":("decisions","vision","composure","offtheball","anticipation"),"stc":("decisions","offtheball","composure","anticipation","concentration")}.get(pos,("decisions","anticipation","offtheball","workrate","teamwork"))
 if pos in {"dl","dr","wbl","wbr"}:mental=("decisions","anticipation","positioning","workrate","teamwork")
 character=("professionalism","determination","ambition","consistency")
 physical=("agility","balance","jumpingreach") if pos=="gk" else ("acceleration","pace","balance","strength","stamina","naturalfitness")
 def mean(keys):
  vals=[attrs.get(k) for k in keys]
  return round(5*sum(vals)/len(vals),1) if all(type(v)==int and 1<=v<=20 for v in vals) else None
 m,c,ph=mean(mental),mean(character),mean(physical)
 score=round(.55*m+.30*c+.15*ph,1) if None not in (m,c,ph) else None
 risk=[f"{k} {attrs[k]}/20" for k in mental+character if type(attrs.get(k))==int and attrs[k]<=7]
 if type(attrs.get("injuryproneness"))==int and attrs["injuryproneness"]>=13:risk.append(f"Verletzungsanfälligkeit {attrs['injuryproneness']}/20")
 return {"score":score,"mental":m,"character":c,"physical":ph,"risk":risk,"age":age,"model":"TEST Trainerpräferenz: mentale/charakterliche Basis zuerst; keine garantierte Entwicklung."}

def evaluate(row,result,options,perf,ctx,attrs,partner,level):
 focus=options.focus
 if focus not in FOCUSES:return result
 raw=dict(json.loads(row["raw"]))
 if ctx.get("own_club") is not None and raw.get("Vertrag · Club uid")==ctx["own_club"]:return None
 if focus==YOUTH and (type(row["age"])!=int or row["age"]>=21):return None
 if focus in DUO:
  if result["pos"]!="stc" or result.get("conversion") or (partner and str(row["tag"])==partner["uid"]):return None
  from scout_critical471 import scaled
  # The same league-specific critical floor mechanism as all other Eigenprofile.
  floors=scaled(RULES[focus],level)
  if any(type(attrs.get(k))!=int or attrs[k]<v for k,v in floors.items()):return None
 d=performance(row,perf,result["pos"],result["lens"],focus,ctx) if not result.get("conversion") else performance(row,None,result["pos"],result["lens"],focus,ctx)
 pair=duo_fit(attrs,partner,focus)
 base=max(0,min(100,result["gemfit"]*5));g=result["advanced"]["ratings"].get("Entwicklung")
 # Core attribute gates are not softened. Role & cost remain dominant;
 # the new measured performance is a separate, visible signal.
 if focus in DUO:
  task_score=5*sum(attrs[k]*v for k,v in WEIGHTS[focus].items())/sum(WEIGHTS[focus].values())
  base=.6*task_score+.4*base
 yb=youth_basis(attrs,result["pos"],row["age"]) if focus==YOUTH else None
 parts=[(base,55 if focus!=YOUTH else 45)]
 if d["score"] is not None:parts.append((d["score"],35 if focus!=YOUTH else 15))
 if yb and yb["score"] is not None:parts.append((yb["score"],30))
 if g is not None:parts.append((g,10))
 if pair:parts.append((pair["score"],15))
 score=round(sum(v*w for v,w in parts)/sum(w for _,w in parts),1)
 result["gemfit"]=score/5
 result["advanced"]["ratings"]["GEM"]=score
 result["advanced"]["ratings"]["Praxisleistung"]=d["score"]
 result["advanced"]["practice473"]={**d,"pair":pair,"focus":focus,"performance_score":d["score"],"npG90":d["rates"].get("npG"),"score":score,"base":round(base,1),
     "growth":g,"youth_basis":yb,"uid":str(row["tag"]),"src":row["src"],"age":row["age"],"potential_gap":row["pa"]-row["ca"] if type(row["pa"])==int and type(row["ca"])==int and row["pa"]>=row["ca"] else None,
     "model":"TEST 4.7.3; Leistungswert ist keine Erfolgswahrscheinlichkeit; Vertragsinteresse nicht belegt."}
 result["practice473"]={k:v for k,v in result["advanced"]["practice473"].items() if k not in ("rates","percentiles","samples","bands")}
 return result

def enrich_selected(result,perf):
 """Explicit Eigenprofile metrics for all three lines, not generic event volume."""
 p=result.get("practice473")
 if not p or p.get("task") or not perf or perf.get("status")!="passt":return
 lines=perf.get("lines") or []
 vals=[]
 for line in lines:
  if len(line)<4 or line[1]!="Muss" or line[2]!="passt":continue
  samples=line[3]
  if samples and all(x[2] is not None and x[3]>=BENCH_MIN for x in samples):
   vals.extend(x[2] for x in samples)
 if not vals:return
 v=round(sum(vals)/len(vals),1)
 # This is a relative activity profile within the existing save-wide comparison,
 # NOT an opponent-strength-corrected or observed tactical-role rating.
 p.update(task="selected_profiles",performance_score=v,status="BERECHNET: ausgewählte Saisonprofile (Save-Querschnitt)")
 if "advanced" in result:
  d=result["advanced"]["practice473"];d.update(p)
  result["advanced"]["ratings"]["Praxisleistung"]=v
  score=round(.8*result["gemfit"]*5+.2*v,1)
  result["gemfit"]=score/5;result["advanced"]["ratings"]["GEM"]=score;p["score"]=score;d["score"]=score

def shortlist(rows,*,show_excluded=False,show_review=False,limit=MAX_RESULTS):
 """Membership determined by GEM quality, not whichever column is clicked.
 Keep confirmed evidence ahead of reviews, but youth may lack senior minutes.
 """
 if show_excluded:
  return list(rows[:limit])
 def key(r):
  p=r.get("practice473") or {}
  status=r.get("performance42",{}).get("status")
  confirmed= status!="prüfen"
  evidence=p.get("performance_score") is not None or p.get("focus")==YOUTH or not p.get("task")
  squad=r.get("squad471") or {}
  core=(r.get("result47") or {}).get("values",{}).get("core47")
  rank=(r.get("gemfit") or 0)*5
  if p.get("focus")==YOUTH and r.get("age475") is not None:
   rank=r["age475"].get("index") if r["age475"].get("index") is not None else -1
  if core is not None:rank=.65*core+.35*rank
  # The exact competition is more useful, but a missing mapping is not a fake zero.
  return (confirmed,evidence,rank+(2 if p.get("league") else 0),squad.get("qualified") is True)
 eligible=[r for r in rows if r.get("performance42",{}).get("status")!="ausgeschlossen" and r.get("critical471",{}).get("status")!="stop"]
 if not show_review:
  eligible=[r for r in eligible if not (p:=r.get("practice473")) or p.get("focus")==YOUTH or not p.get("task") or
      (p.get("performance_score") is not None and (p["focus"]!=FINISH or (p.get("npG90") is not None and p["npG90"]>=.35 and p["performance_score"]>=50)))]
 # Do not backfill immediate-help shortlist with unproven players. Youth keeps
 # explicitly marked attribute-only prospects. All modes keep hard Muss gates.
 best=sorted(eligible,key=key,reverse=True)[:limit]
 ids={r["n"] for r in best}
 return [r for r in eligible if r["n"] in ids]

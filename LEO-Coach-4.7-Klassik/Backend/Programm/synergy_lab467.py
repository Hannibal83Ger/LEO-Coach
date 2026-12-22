"""CPU synergy lab: UID-scoped observable pair actions, exploratory formation and personality profiles."""
from pathlib import Path
from contextlib import closing
from collections import Counter,defaultdict
from statistics import mean,median
from math import sqrt
import itertools,json,sys,sqlite3
from team_compass46 import checked,players,measured,scope_identity
from gem_intelligence import adjusted_attributes
from role_panel import natural
from source_plan341 import team_archive_context,accepted
from wolke_store import archive_revision,club_profile
from manual_tactics import snapshot_id
from insight_events42 import evidence42
import post_match_archive as pm

CHAR=("professionalism","ambition","determination","teamwork","workrate","consistency","temperament","pressure")
CHAR_LABEL=dict(zip(CHAR,("Professionalitaet","Ehrgeiz","Zielstrebigkeit","Teamwork","Einsatzfreude","Konstanz","Temperament","Druckresistenz")))
WEIGHTS={"character":35,"role":30,"behaviour":20,"development":15}

def uid(v):return type(v) is int and v>0

def pair(a,b):return tuple(sorted((a,b)))

def bounded(x):return max(0,min(100,x))

def character(a,b):
 x,y=[adjusted_attributes(p["raw"]) for p in (a,b)];rows=[]
 for k in CHAR:
  v,w=x.get(k),y.get(k)
  if type(v) is int and type(w) is int and 1<=v<=20 and 1<=w<=20:
   # Absolute shared level plus closeness. Equal low values are not rewarded as high level.
   level=5*min(v,w);similarity=100-5*abs(v-w)
   rows.append({"key":k,"label":CHAR_LABEL[k],"a":v,"b":w,"minimum_score":level,"similarity_score":similarity,"score":round(.75*level+.25*similarity,1)})
  else:rows.append({"key":k,"label":CHAR_LABEL[k],"a":None,"b":None,"score":None})
 valid=[r["score"] for r in rows if r["score"] is not None]
 return {"score":round(mean(valid),1) if len(valid)==len(CHAR) else None,"n":len(valid),"expected":len(CHAR),"rows":rows,"limit":"TEST: 75% gemeinsames Mindestniveau, 25% Aehnlichkeit je Attribut. Keine native FM-Persoenlichkeits-/Partnerschaftsformel."}

# Directional archetype combinations; only natural positions, not actual match roles.
WIDE={"amr","aml","mr","ml","dr","dl","wbr","wbl"};CENTRE={"amc","mc","dm","stc"}
ARCH=[("Flankengeber + Luftziel",WIDE,{"stc"},("cross","progress"),("air","finish")),("Flankengeber + Fussziel",WIDE,{"amc","stc"},("cross","creativity"),("control","finish")),("Kreativer Zuspieler + Tiefenlaeufer",CENTRE|WIDE,{"stc","amc","amr","aml"},("creativity","build"),("tempo","offense")),("Aufbau + Abnehmer am Fuss",{"dc","dr","dl","wbr","wbl","dm","mc"},{"amc","stc","amr","aml","mc"},("build","progress"),("control","creativity")),("Fluegelpaar + Kombination",WIDE,WIDE,("progress","creativity"),("control","offense")),("Absicherung + Spielaufbau",{"dc","dm","dr","dl","mc"},{"dc","dm","mc"},("defense","ground"),("build","intelligence")),("Innenverteidiger + Absicherung",{"dc"},{"dc","dm"},("air","defense"),("ground","tempo"))]
def role_profiles(a,b):
 result=[]
 for x,y in ((a,b),(b,a)):
  for label,px,py,ax,ay in ARCH:
   if not natural(x["position"])&px or not natural(y["position"])&py:continue
   vals=[measured(x,k) for k in ax]+[measured(y,k) for k in ay]
   if any(v is None for v in vals):continue
   result.append({"label":label,"a_uid":x["uid"],"b_uid":y["uid"],"a_axes":[[k,measured(x,k)] for k in ax],"b_axes":[[k,measured(y,k)] for k in ay],"score":round(.65*mean(vals)+.35*min(vals),1)})
 return sorted(result,key=lambda r:(-r["score"],r["label"],r["a_uid"]))

def interval(r):
 # Nominal displayed minutes only; reject inconsistent or unknown entry/exit values.
 m=r.get("minutes");st=r.get("match_starter");entered=r.get("entered_at_minute");left=r.get("left_at_minute")
 if type(m) is not int or m<=0 or type(st) is not bool:return None
 begin=0 if st else entered
 if type(begin) is not int or begin<0:return None
 end=left if type(left) is int else begin+m
 if end<begin or end>120 or abs((end-begin)-m)>1:return None
 return begin,end

def overlap(a,b):
 x,y=interval(a),interval(b)
 return max(0,min(x[1],y[1])-max(x[0],y[0])) if x is not None and y is not None else None

def unique_events(rows):
 c=Counter(r.get("event_id") for r in rows)
 return [r for r in rows if type(r.get("event_id")) is int and c[r["event_id"]]==1]

def transfers(e):
 return unique_events([r for r in e.get("actions",[]) if r.get("kind") in ("Pass","Flanke") and r.get("counted") is True and not r.get("duplicate") and r.get("completed") is True and uid(r.get("uid")) and uid(r.get("rid")) and r["uid"]!=r["rid"]])

def group_key(pos_a,pos_b,kind):
 return (pos_a or "Position offen",pos_b or "Position offen",kind)

def add_shot(q,shot):
 q["shots"]+=1;q["goals"]+=shot.get("goal") is True
 if type(shot.get("xg")) in (int,float):q["xg"]+=shot["xg"];q["xg_n"]+=1
 if shot.get("goal") is True and shot.get("subtype"):q["goal_body:"+shot["subtype"]]+=1

# Historical event indexes are never joined by player name or local actor number.
def collect(root,doc,day,allowed_ids=None):
 _,_,scope=team_archive_context(root);matches=[];pairs=defaultdict(Counter);direct=defaultdict(Counter);grouped=defaultdict(Counter);g_members=defaultdict(set);g_matches=defaultdict(set);g_pair=defaultdict(Counter);g_pair_matches=defaultdict(set);names={};rows_by_pair=defaultdict(list);cross_senders=Counter()
 with closing(pm.open_readonly(root/'LEO-Nachspiel.sqlite')) as db:
  cursor=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
  if cursor is None: return dict(matches=[],pairs={},direct={},groups={},group_members={},group_matches={},group_pairs={},group_pair_matches={},names={},rows_by_pair={},cross_senders={})
  branch=cursor[0]
  for mid,b,played,team,opp in db.execute("select m.id,m.branch,m.day,m.own,m.opponent from match m join branch b on b.id=m.branch where b.scope=? and m.branch=? and m.day<=? order by m.day,m.id",(scope,branch,day)):
   if team!=doc["team"]["team_id"] or (allowed_ids is not None and mid not in allowed_ids):continue
   rev=archive_revision(pm.snapshots(db,b,mid),day)
   if not rev:continue
   v=pm.view_match(db,b,mid,rev["digest"])
   if v.get("team_id")!=team or v.get("opponent_id")!=opp or v.get("date")!=played:raise ValueError("Archividentitaet nicht konsistent")
   e=evidence42(v)["own"];cov=e["coverage"];rows=transfers(e);local=defaultdict(Counter)
   own=[r for r in v.get("players",[]) if r.get("side")=="own" and uid(r.get("id"))];counts=Counter(r["id"] for r in own);own={r["id"]:r for r in own if counts[r["id"]]==1}
   for r in own.values():names[r["id"]]=r.get("name") or names.get(r["id"])
   for a,b in itertools.combinations(sorted(own),2):
    m=overlap(own[a],own[b]);q=local[(a,b)]
    if m is not None and m>0:q["shared_minutes"]+=m;q["shared_match"]+=1
    if rows and m is not None and m>0:q["event_shared_minutes"]+=m;q["event_shared_match"]+=1
   out=Counter(r["uid"] for r in rows);inc=Counter(r["rid"] for r in rows)
   pos=lambda u:own.get(u,{}).get("match_position")
   valid_by_id={r["event_id"]:r for r in rows}
   for r in rows:
    a,b=r["uid"],r["rid"];names[a]=r.get("actor") or names.get(a);names[b]=r.get("receiver") or names.get(b);k=pair(a,b);q=local[k]
    q["passes"]+=1;q["ab" if a==k[0] else "ba"]+=1;q["gain"]+=r.get("gain") is True;q["entry"]+=r.get("entry") is True;q["key"]+=r.get("key") is True
    dk=(a,b,r["kind"]);gk=group_key(pos(a),pos(b),r["kind"]);direct[dk]["transfers"]+=1;grouped[gk]["transfers"]+=1;g_members[gk].add((a,b));g_matches[gk].add(mid);g_pair[(gk,a,b)]["transfers"]+=1;g_pair_matches[(gk,a,b)].add(mid)
    if r.get("pass_height"):direct[dk]["height:"+r["pass_height"]]+=1;grouped[gk]["height:"+r["pass_height"]]+=1
   for r in unique_events([r for r in e.get("actions",[]) if r.get("kind")=="Flanke" and r.get("counted") is True and not r.get("duplicate") and uid(r.get("uid"))]):cross_senders[r["uid"]]+=1
   seen_shots=set();linked_deliveries=set()
   for s in e.get("sequences",[]):
    shot=s.get("shot") or {};sid=shot.get("event_id");chain=s.get("chain") or []
    if type(sid) is not int or sid in seen_shots or not chain:continue
    seen_shots.add(sid)
    good=[valid_by_id.get(r.get("event_id")) for r in chain]
    # Only use exact verified transfer identities and participants; no imagined links.
    valid=[r for r in good if r is not None]
    keys={pair(r["uid"],r["rid"]) for r in valid}
    for key in keys:
     q=local[key];q["chains"]+=1;q["chain_goals"]+=shot.get("goal") is True
     if type(shot.get("xg")) in (int,float):q["chain_xg"]+=shot["xg"];q["chain_xg_n"]+=1
     if s.get("recovery") is not None:q["recovery_chains"]+=1
     for x,y in zip(good,good[1:]):
      if x is not None and y is not None and x["uid"]==y["rid"] and x["rid"]==y["uid"] and pair(x["uid"],x["rid"])==key:q["one_two"]+=1
     for x,y in zip(good,good[1:]):
      if x is not None and y is not None and x["rid"]==y["uid"] and len({x["uid"],x["rid"],y["rid"]})==3 and key in (pair(x["uid"],x["rid"]),pair(y["uid"],y["rid"])):q["third_man"]+=1
    last=good[-1];scorer=shot.get("uid")
    if last is None or not uid(scorer) or last["rid"]!=scorer:continue
    a=last["uid"];dk=(a,scorer,last["kind"]);gk=group_key(pos(a),pos(scorer),last["kind"])
    for q in (direct[dk],grouped[gk],g_pair[(gk,a,scorer)]):
     add_shot(q,shot)
     if s.get("assist") and s["assist"].get("uid")==a:q["verified_assists"]+=1
    if last["event_id"] not in linked_deliveries:
     direct[dk]["linked_transfers"]+=1;grouped[gk]["linked_transfers"]+=1;g_pair[(gk,a,scorer)]["linked_transfers"]+=1;linked_deliveries.add(last["event_id"])
   for key,q in local.items():
    a,b=key
    if q["passes"]:
     q["observed_matches"]+=1;q["both_directions"]+=q["ab"]>0 and q["ba"]>0
    if q["passes"] or q["event_shared_minutes"]:
     q["expected"]+=out[a]*inc[b]/max(1,len(rows)-inc[a])+out[b]*inc[a]/max(1,len(rows)-inc[b])
    if q["passes"] or q["shared_minutes"]:
     pairs[key].update(q);rows_by_pair[key].append({"match_id":mid,"branch":branch,"day":played,"archive_revision":rev["digest"],"team_uid":team,"opponent_uid":opp,"coverage":cov,"stats":dict(q),"positions":[pos(a),pos(b)]})
   matches.append({"match_id":mid,"branch":branch,"day":played,"archive_revision":rev["digest"],"team_uid":team,"opponent_uid":opp,"pass_coverage":cov.get("passes"),"cross_coverage":cov.get("crosses"),"assigned_transfers":len(rows),"chains":len(seen_shots)})
 return dict(matches=matches,pairs=pairs,direct=direct,groups=grouped,group_members=g_members,group_matches=g_matches,group_pairs=g_pair,group_pair_matches=g_pair_matches,names=names,rows_by_pair=rows_by_pair,cross_senders=cross_senders)

def behaviour(q):
 if q["passes"]<10 or q["observed_matches"]<2 or not q["expected"]:return None
 affinity=q["passes"]/q["expected"]
 values=(bounded(50*affinity),100*q["both_directions"]/max(q["observed_matches"],q["event_shared_match"]),bounded(200*q["gain"]/q["passes"]),bounded(400*q["entry"]/q["passes"]),bounded(400*q["key"]/q["passes"]))
 return round(mean(values),1)

def development(rows):
 # Compare rates only when two players have verifiable nominal overlap and recorded transfers.
 avail=[r["stats"] for r in rows if r["stats"].get("event_shared_minutes",0)>0 and r["coverage"].get("passes") is not None]
 if len(avail)<4:return None
 split=len(avail)//2;first,last=avail[:split],avail[split:]
 def rate(x):return 90*sum(r.get("passes",0) for r in x)/sum(r["event_shared_minutes"] for r in x)
 a,b=rate(first),rate(last)
 return {"score":round(bounded(50+2*(b-a)),1),"first_per90":round(a,2),"last_per90":round(b,2),"matches":len(avail),"limit":"Testscore aus Differenz beobachteter Passraten, kein Kausalnachweis oder echte FM-Entwicklung"}

def combine(char,roles,q,rows):
 dev=development(rows);parts={"character":char["score"],"role":roles[0]["score"] if roles else None,"behaviour":behaviour(q),"development":dev["score"] if dev else None}
 coverage=sum(WEIGHTS[k] for k,v in parts.items() if v is not None);score=round(sum(WEIGHTS[k]*v for k,v in parts.items() if v is not None)/coverage,1) if coverage else None
 return {"score":score,"weight_coverage":coverage,"parts":parts,"weights":WEIGHTS,"development":dev,"state":"TEST / kein kalibriertes Erfolgsprozent","limit":"70% Trefferquote ist eine Abnahmevorgabe fuer zukuenftige unabhaengige native Partnerschaftslabels, nicht dieser Score. Keine fehlenden Werte als Null."}

def summarize(q):
 r={k:round(v,5) if isinstance(v,float) else v for k,v in q.items()};r["affinity"]=round(q["passes"]/q["expected"],2) if q["expected"] else None
 r["pass_per90_nominal"]=None # only rates for exact event-covered interval subset, not mismatched pass numerator
 r["chain_xg_per_100_transfers"]=round(100*q["chain_xg"]/q["passes"],3) if q["passes"] and q["chain_xg_n"] else None
 return r

def direct_stats(q):
 n=q["transfers"];k=q["linked_transfers"];rate=k/n if n else None
 ci=None
 if n>=10 and rate is not None and 0<=rate<=1:
  z=1.96;den=1+z*z/n; centre=(rate+z*z/(2*n))/den;radius=z*sqrt(rate*(1-rate)/n+z*z/(4*n*n))/den;ci=[round(100*max(0,centre-radius),1),round(100*min(1,centre+radius),1)]
 return dict(q)|{"linked_pct":round(100*rate,1) if rate is not None else None,"wilson_95_observed":ci,"xg_per_100_delivered":round(100*q["xg"]/n,3) if n and q["xg_n"] else None,"limit":"Nur angekommene, UID-zugeordnete Zuspiele. Fehlender Abschlusslink ist kein Beweis, dass keine Chance entstand; Wilson des beobachteten Anteils, ohne Clusterkorrektur."}

def candidates(root,src,groups,allp):
 ids={u for ps in groups["group_members"].values() for a,b in ps for u in (a,b)}
 # Exact same revision; never backdate attributes to historical matches.
 found=dict(allp)
 for i in range(0,len(ids),40):
  batch=sorted(ids)[i:i+40];found.update(players(root,src,batch))
 out=[]
 for key,q in groups["groups"].items():
  pa,pb,kind=key;members=groups["group_members"][key];games=groups["group_matches"][key]
  if "Position offen" in (pa,pb) or q["transfers"]<5 or q["shots"]==0:continue
  # Profile dimensions are predetermined; thresholds are current attributes of contributors, not fitted causality.
  akeys=("cross","creativity","progress") if kind=="Flanke" else ("creativity","build","progress")
  bkeys=("air","finish","control","tempo","offense")
  def vector(side,axes):
   us={ab[side] for ab in members};result=[]
   for axis in axes:
    vals=[measured(found[u],axis) for u in us if u in found];vals=[v for v in vals if v is not None]
    if vals:result.append({"axis":axis,"median":round(median(vals),1),"n":len(vals),"expected":len(us)})
   return result
  out.append({"profile_name":pa+" -> "+pb+" | "+kind,"positions":[pa,pb],"type":kind,"matches":len(games),"pairs":len(members),"stats":direct_stats(q),"sender_profile":vector(0,akeys),"receiver_profile":vector(1,bkeys),"status":"TEST / ausreichend fuer weitere Beobachtung" if q["transfers"]>=10 and len(members)>=2 and len(games)>=3 else "TEST / kleine Stichprobe","limit":"Aktuelle Attribut-Mediane der historischen UID-Zaehler; kein Nachweis damaliger Attribute oder kausaler Wirkung. Native Rollenvarianten unbekannt."})
  # Split each observed position path into current attribute-style combinations.
 bins=defaultdict(Counter);bin_members=defaultdict(set);bin_matches=defaultdict(set)
 for (gk,a,b),q in groups["group_pairs"].items():
  if a not in found or b not in found or "Position offen" in gk[:2]:continue
  aks=("cross","creativity","progress") if gk[2]=="Flanke" else ("creativity","build","progress")
  bks=("air","finish","control","tempo","offense")
  def signature(u,axes):
   vals=[(k,measured(found[u],k)) for k in axes]
   if any(v is None for _,v in vals):return None
   key,value=max(vals,key=lambda t:t[1]);return (key,"70+" if value>=70 else "unter 70")
  sa,sb=signature(a,aks),signature(b,bks)
  if sa is None or sb is None:continue
  bk=(gk,sa,sb);bins[bk].update(q);bin_members[bk].add((a,b));bin_matches[bk].update(groups["group_pair_matches"][(gk,a,b)])
 variants=[]
 for (gk,sa,sb),q in bins.items():
  members=bin_members[(gk,sa,sb)];games=bin_matches[(gk,sa,sb)]
  if q["transfers"]<3:continue
  variants.append({"path":list(gk),"sender_style":list(sa),"receiver_style":list(sb),"pairs":len(members),"matches":len(games),"stats":direct_stats(q),"status":"TEST / Vergleichsstichprobe" if q["transfers"]>=10 and len(members)>=2 and len(games)>=3 else "TEST / klein"})
 return sorted(out,key=lambda r:(not (r["stats"]["transfers"]>=10 and r["pairs"]>=2 and r["matches"]>=3),-(r["stats"]["xg_per_100_delivered"] or 0),-r["stats"]["transfers"],r["profile_name"])),sorted(variants,key=lambda r:(r["path"],-r["stats"]["transfers"],r["sender_style"],r["receiver_style"]))

POSITION_MAP={"ST":"stc","LS":"stc","RS":"stc","OM":"amc","LA":"aml","RA":"amr","LM":"ml","RM":"mr","ZM":"mc","DM":"dm","IV":"dc","RV":"dr","LV":"dl","RFV":"wbr","LFV":"wbl"}
def search_presets(profiles):
 """Versioned, searchable attribute hypotheses, not official FM roles or performance guarantees."""
 result=[]
 for r in profiles:
  if r["stats"]["transfers"]<10 or r["pairs"]<2 or r["matches"]<3:continue
  for side,vector,pos in (("Geber",r["sender_profile"],r["positions"][0]),("Abnehmer",r["receiver_profile"],r["positions"][1])):
   if pos not in POSITION_MAP:continue
   axes=sorted([x for x in vector if x["n"]>=2 and x["n"]==x["expected"]],key=lambda x:-x["median"])[:2]
   if len(axes)<2:continue
   result.append({"label":"TEST | "+r["profile_name"]+" | "+side,"position":POSITION_MAP[pos],"filters":[[a["axis"],int(a["median"]//5)*5] for a in axes],"matches":r["matches"],"pairs":r["pairs"],"transfers":r["stats"]["transfers"],"profile":"attribute_median_candidates_v1"})
 return result

def report(root,req,allowed_ids=None):
 root,doc,src,day=checked(root);rev=snapshot_id(doc)
 if req.get("revision")!=rev:raise ValueError("Datenstand gewechselt")
 a,b=req.get("uid_a"),req.get("uid_b");mode=req.get("mode","duo")
 if mode not in ("duo","combo"):raise ValueError("Labor-Modus")
 if mode=="duo" and (not uid(a) or not uid(b) or a==b):raise ValueError("Zwei verschiedene native Spieler-UIDs erforderlich")
 allp=players(root,src,[a,b]);data=collect(root,doc,day,allowed_ids)
 result={"schema":"leo.synergy.v1","revision":rev,"identity_context":scope_identity(doc,src,day),"data_day":day,"archive_matches":len(data["matches"]),"event_matches":sum(m["assigned_transfers"]>0 for m in data["matches"]),"assigned_transfers":sum(m["assigned_transfers"] for m in data["matches"]),"chains":sum(m["chains"] for m in data["matches"]),"mode":mode,"limit":"Gleiche Karriere, Match-ID, Zweig, Revision und native Spieler-UID. Keine FM-Partnerschaftslabels, keine Vorhersagewahrscheinlichkeit. Luecken bleiben offen. Historische Leistung und aktuelle Attribute getrennt."}
 if mode=="duo":
  if len(allp)!=2:raise ValueError("Spieler-UID nicht eindeutig im selben Attributstand")
  p,q=allp[a],allp[b];key=pair(a,b);stats=data["pairs"].get(key,Counter());rows=data["rows_by_pair"].get(key,[]);roles=role_profiles(p,q);ch=character(p,q)
  result.update(a={"uid":a,"name":p["name"],"position":p["position"]},b={"uid":b,"name":q["name"],"position":q["position"]},character=ch,role_profiles=roles,estimate=combine(ch,roles,stats,rows),stats=summarize(stats),match_rows=rows,ab=stats["ab" if a==key[0] else "ba"],ba=stats["ba" if a==key[0] else "ab"])
  directions=[]
  for x,y in ((a,b),(b,a)):
   for kind in ("Pass","Flanke"):
    q=data["direct"].get((x,y,kind),Counter());directions.append({"sender":x,"receiver":y,"kind":kind,"stats":direct_stats(q)})
  result["directions"]=directions
 else:
  ranked=[]
  sp,rp,sk=req.get("sender_pos") or "",req.get("receiver_pos") or "",req.get("supply_kind") or ""
  if sk not in ("","Pass","Flanke"):raise ValueError("Zuspielart")
  def selected(path):return (not sp or path[0]==sp) and (not rp or path[1]==rp) and (not sk or path[2]==sk)
  directs=data["direct"]
  if sp or rp or sk:
   directs=defaultdict(Counter)
   for (gk,x,y),q in data["group_pairs"].items():
    if selected(gk):directs[(x,y,gk[2])].update(q)
  for (x,y,kind),q in directs.items():
   if q["transfers"] and q["shots"]:ranked.append({"sender_uid":x,"receiver_uid":y,"sender":data["names"].get(x),"receiver":data["names"].get(y),"type":kind,"stats":direct_stats(q),"sender_total_crosses":data["cross_senders"].get(x) if kind=="Flanke" else None})
  result["direct_pairs"]=sorted(ranked,key=lambda r:(-r["stats"].get("xg",0),-r["stats"]["shots"],r["sender_uid"],r["receiver_uid"]))
  result["combination_profiles"],result["skill_variants"]=candidates(root,src,data,allp)
  result["search_presets"]=search_presets(result["combination_profiles"])
  result["filter"]={"sender_pos":sp,"receiver_pos":rp,"supply_kind":sk}
  result["combination_profiles"]=[r for r in result["combination_profiles"] if selected([*r["positions"],r["type"]])]
  result["skill_variants"]=[r for r in result["skill_variants"] if selected(r["path"])]
 if checked(root)[2]!=src or snapshot_id(accepted(root))!=rev:raise ValueError("Datenstand gewechselt")
 return result

def row(label,v,detail="",score=None):return {"label":str(label),"value":"-" if v is None else str(v),"detail":detail,"score":score}
def section(title,note,rows):return {"title":title,"note":note,"rows":rows}
def ui(root,req):
 x=report(root,req);sections=[]
 note=x["limit"];base=f'{x["event_matches"]}/{x["archive_matches"]} Spiele mit zugeordneten Aktionen | {x["assigned_transfers"]} angekommene Zuspiele | {x["chains"]} belegte Abschlussketten'
 if x["mode"]=="duo":
  title=x["a"]["name"]+" + "+x["b"]["name"]+" | Synergie-Labor";e=x["estimate"];q=x["stats"]
  sections.append(section("DUO-PROGNOSE / TEST",base+". Keine Erfolgswahrscheinlichkeit; 70% als spaeteres Testziel.",[row("LEO-Pruefscore",e["score"],str(e["weight_coverage"])+"/100 Bewertungsgewicht vorhanden",e["score"])]+[row(k,v,str(e["weights"][k])+"% Testgewicht",v) for k,v in e["parts"].items()]))
  sections.append(section("CHARAKTERKOMPASS",x["character"]["limit"],[row(r["label"],str(r["a"])+" / "+str(r["b"]),"Wert A/B, 1-20",r["score"]) for r in x["character"]["rows"]]))
  sections.append(section("ROLLEN- UND FAEHIGKEITSKOMPLEMENT", "Natuerliche Positionen und aktuelle Attribute, kein Nachweis einer eingesetzten FM-Rolle. Testprofile, bestes Profil wird gewichtet.",[row(r["label"],r["score"],"UID "+str(r["a_uid"])+" -> "+str(r["b_uid"]),r["score"]) for r in x["role_profiles"]]))
  stats=[("passes","Zugeordnete Zuspiele"),("observed_matches","Spiele mit Zuspiel"),("both_directions","Spiele in beide Richtungen"),("affinity","Passaffinitaet vs einfacher Erwartung"),("gain","Raumgewinn >=9%"),("entry","Eintritte letztes Drittel"),("key","Schluesselpaesse"),("chains","Abschlussketten"),("chain_goals","Tore in diesen Ketten"),("chain_xg","Ketten-xG"),("chain_xg_n","Ketten mit xG"),("one_two","Doppelpass in Abschlusskette"),("third_man","Dritter-Mann-Motiv in Kette"),("recovery_chains","Ketten mit belegtem Ballgewinn"),("shared_minutes","Gemeinsame nominale Minuten"),("event_shared_minutes","Nominale Minuten mit Ereignisabdeckung")]
  sections.append(section("BELEGTE GEMEINSAME WIRKUNG","Einzelne beobachtete Abschlusskette je Spiel/Abschluss einmal; kein Beweis kausaler Synergie. Unbekannte oder nicht beobachtete Aktionen bleiben offen.",[row(x["a"]["name"]+" -> "+x["b"]["name"],x["ab"]),row(x["b"]["name"]+" -> "+x["a"]["name"],x["ba"])]+[row(label,q.get(k,0) if q.get("passes",0)>0 and k not in ("affinity","chain_xg","shared_minutes","event_shared_minutes") else q.get(k)) for k,label in stats]))
  sections.append(section("VERSORGER & ABNEHMER", "Direkter letzter Pass / Flanke und belegter Abschluss; nicht jeder angekommene Pass soll einen Abschluss erzwingen. Richtungen separat.",[row(str(d["sender"])+" -> "+str(d["receiver"])+" | "+d["kind"],str(d["stats"].get("shots",0))+" / "+str(d["stats"].get("transfers",0)),"Abschluesse / Angekommene | Tore "+str(d["stats"].get("goals",0))+" | xG "+str(round(d["stats"].get("xg",0),2))) for d in x["directions"]]))
  sections.append(section("ENTWICKLUNG JE PARTIE","Nur belegte Einsatzintervalle; bei unbekanntem Wechsel keine Minuten erfinden.",[row(r["day"]+" | Spiel "+str(r["match_id"]),(str(r["stats"].get("passes",0))+" belegte Zuspiele" if r["coverage"].get("passes") is not None else "Passdaten fehlen"),"Ketten "+str(r["stats"].get("chains",0))+" | nominale gemeinsame Minuten "+str(r["stats"].get("shared_minutes","offen"))) for r in x["match_rows"]]))
 else:
  title="Kombinationslabor | Flanken & Tore";off=req.get("offset",0)
  if type(off) is not int or off<0:raise ValueError("Seite")
  sections.append(section("FILTER UND STICHPROBE","Direkte Paarwerte nur aus den gewaehlten tatsaechlichen Positionswegen; native Rollen unbekannt.",[row("Geber",x["filter"]["sender_pos"] or "Alle"),row("Abnehmer",x["filter"]["receiver_pos"] or "Alle"),row("Zuspiel",x["filter"]["supply_kind"] or "Alle"),row("Paare / Profile / Varianten",str(len(x["direct_pairs"]))+" / "+str(len(x["combination_profiles"]))+" / "+str(len(x["skill_variants"])),"Anzeigeseite "+str(off//30+1)+"; 30 pro Liste")]))
  sections.append(section("DIREKTE VERSORGER-ABNEHMER-KOMBINATIONEN",base+". Nach xG der eindeutig verknuepften direkten Abschluesse, keine behauptete native Rolle.",[row(r["sender"]+" -> "+r["receiver"]+" | "+r["type"],round(r["stats"].get("xg",0),2),str(r["stats"].get("shots",0))+" Abschluesse | "+str(r["stats"].get("goals",0))+" Tore | "+str(r["stats"]["transfers"])+" angekommene Zuspiele | UID "+str(r["sender_uid"])+"/"+str(r["receiver_uid"])) for r in x["direct_pairs"][off:off+30]]))
  sections.append(section("NEUE LEO-KOMBI-SUCHPROFILE / TEST","Im Scouting & GEM unter Kombi-Testprofile ladbar. Nur aktuelle Attribut-Mediane gerundet als experimentelle Mindestwerte; keine Aussage ueber native FM-Rollen oder Erfolgswahrscheinlichkeit.",[row(v["label"],v["position"],", ".join(k+" >= "+str(n) for k,n in v["filters"])+" | "+str(v["transfers"])+" Zuspiele") for v in x["search_presets"]]))
  sections.append(section("SKILLSET X + SKILLSET Y | BEOBACHTETE VARIANTEN","Je tatsaechlichem Positionsweg und Zuspielart getrennte aktuelle Attribut-Typen (70 als offene Testschwelle). Keine kausale Formel; Vergleich nur bei ausreichender Stichprobe, Spiele und Spieler sind nicht unabhaengig.",[row(" / ".join(v["path"])+" | "+" ".join(v["sender_style"])+" -> "+" ".join(v["receiver_style"]),str(v["stats"].get("xg_per_100_delivered") if v["stats"].get("xg_n") else "-"),"xG/100 angekommene | "+str(v["stats"]["transfers"])+" Zuspiele, "+str(v["pairs"])+" Paare, "+str(v["matches"])+" Spiele | "+v["status"]) for v in x["skill_variants"][off:off+30]]))
  for r in x["combination_profiles"][off:off+30]:
   s=r["stats"];members=str(r["pairs"])+" Paare / "+str(r["matches"])+" Partien"
   sections.append(section(r["profile_name"],r["status"]+" | "+members+" | "+r["limit"],[row("Angekommene Zuspiele",s["transfers"]),row("Direkt verknuepfte Abschluesse",s["shots"],"Tore "+str(s.get("goals",0))),row("xG/100 angekommene Zuspiele",s["xg_per_100_delivered"],"Keine Wahrscheinlichkeit")]+[row("Geber "+v["axis"],v["median"],str(v["n"])+"/"+str(v["expected"])+" aktuelle Spielerprofile",v["median"]) for v in r["sender_profile"]]+[row("Abnehmer "+v["axis"],v["median"],str(v["n"])+"/"+str(v["expected"])+" aktuelle Spielerprofile",v["median"]) for v in r["receiver_profile"]]))
 return {"schema":"leo.compass.ui.v1","revision":x["revision"],"day":x["data_day"],"title":title,"note":note,"sections":sections,"alternatives":[]}
if __name__=="__main__":
 try:r=ui(Path(sys.argv[1]),json.loads(sys.stdin.buffer.read(8193)))
 except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as e:r={"error":str(e)[:250]}
 print(json.dumps(r,ensure_ascii=True,allow_nan=False))

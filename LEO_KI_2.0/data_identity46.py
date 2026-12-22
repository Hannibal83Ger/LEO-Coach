"""Identity envelopes for KI 2.0: never infer a native ID or merge incompatible scopes."""
from collections import Counter
from contextlib import closing
from core import call
from wolke_store import career_key
from offline_data4 import connect

DEV_IDS=frozenset((1,2,3,4,5,48,49,50,51,52))

def uid(v):
 if type(v) is int and v>0:return v
 if type(v) is str and v.isascii() and v.isdecimal() and str(int(v))==v and int(v)>0:return int(v)
 return None

def require_match(mid):
 if type(mid) is not int or mid not in DEV_IDS:raise ValueError("Holdout / fremde Spiel-ID gesperrt")

def context(doc,src,day):
 key=career_key(doc)
 if not key:raise ValueError("Lokaler Karriereschluessel fehlt")
 return {"career_key":key,"native_career_uid":None,"source_revision":src,"data_day":day,"build":doc["source"]["build"],"managed_club_uid":doc["team"]["club_uid"],"managed_team_uid":doc["team"]["team_id"]}

def record(c,*,player_uid=None,club_uid=None,team_uid=None,team_kind=None,competition_uid=None,season_uid=None,match_id=None,branch=None,match_day=None,archive_revision=None,position=None,role=None,minutes=None,period=None,source=None,coverage=None):
 return {"career_key":c["career_key"],"native_career_uid":None,"player_uid":uid(player_uid),"club_uid":uid(club_uid),"team_uid":uid(team_uid),"team_kind":team_kind,"competition_uid":uid(competition_uid),"season_uid":uid(season_uid),"match_id":match_id,"archive_branch":branch,"match_day":match_day,"archive_revision":archive_revision,"data_day":c["data_day"],"source_revision":c["source_revision"],"actual_position":position,"actual_role":role,"minutes":minutes,"period":period,"source":source,"coverage":coverage}

def assert_match_header(p,mid,expected=None,side=None):
 require_match(mid)
 f=p.get("fixture") or {};r=p.get("revision") or {}
 if p.get("state")!="available" or f.get("id")!=mid or any(f.get(i) is None for i in ("branch","day","team","opponent")) or not r.get("build") or not r.get("save_day"):raise ValueError("Spielschluessel unvollstaendig")
 if side is not None and p.get("side")!=side:raise ValueError("Mannschaftsseite verwechselt")
 if expected is not None:
  er=expected["revision"]
  if f!=expected["fixture"] or any(r.get(i)!=er.get(i) for i in ("build","save_day","reader_version","schema_version")) or (r.get("digest") is not None and r["digest"]!=er.get("digest")):raise ValueError("Spiel/Revision verwechselt")
 return f,r

def dossier_scope(x,c,requested):
 if x.get("state")!="available":return x
 if uid(x.get("uid"))!=requested:raise ValueError("Spieler-UID abweichend")
 p=dict(x["player"]);day=p.get("day")
 # The old dossier has club_name even on national rows; it is registration, not representative team.
 old={**c,"data_day":day,"source_revision":None}
 rows=[]
 for raw in p.get("season",[]):
  r=dict(raw);kind=r.get("kind"); club=r.pop("club_name",None)
  own=kind in ("overall","league","cup")
  club_id=c["managed_club_uid"] if own and club==p.get("club") else None
  team_id=None # season aggregate does not establish exact squad/team UID
  tag=record(old,player_uid=requested,club_uid=club_id,team_uid=team_id,team_kind="club" if own else "national" if kind=="international" else "unknown",competition_uid=None,season_uid=None,minutes=r.get("minutes"),period="season_aggregate",source=x.get("source"),coverage="aggregate; competition/season/actual role not guaranteed")
  r["identity"]=tag;r["registered_club_name"]=club;r["competition_scope"]=kind;r["season_year"]=r.get("season_year")
  rows.append(r)
 p["season"]=rows
 return {**x,"identity":record(old,player_uid=requested,source=x.get("source"),coverage="dated catalogue"),"player":p,"warning":"Verein gesamt umfasst Liga/Pokal; nicht addieren. Nationalmannschaft getrennt; registrierter Verein ist keine Einsatzmannschaft. Kein nativer Saison-/Wettbewerbs-/Mannschaftsschluessel, wenn null."}

def scouting_scope(x,c,root):
 if x.get("state")!="available":return x
 if x.get("source_revision")!=c["source_revision"]:raise ValueError("Scouting-Revision gewechselt")
 single="player" in x
 rows=[x["player"]] if single else x.get("rows",[])
 ns=[r.get("n") for r in rows]
 if not all(type(n) is int for n in ns):raise ValueError("Scouting-Zeilenkennung fehlt")
 if not ns:return x
 with closing(connect(root/"Scouting.sqlite")) as db:
  found={n:(tag,name) for n,tag,name in db.execute("select n,tag,name from players where src=? and n in ("+",".join("?"*len(ns))+")",(c["source_revision"],*ns))}
  tags=sorted({v[0] for v in found.values() if uid(v[0])})
  counts=dict(db.execute("select tag,count(*) from players where src=? and tag in ("+",".join("?"*len(tags))+") group by tag",(c["source_revision"],*tags))) if tags else {}
  result=[]
  for orig in rows:
   r=dict(orig);v=found.get(r["n"]);u=uid(v[0]) if v and v[1]==r.get("name") else None
   if u and counts.get(str(u))!=1:u=None
   if single and (not u or uid(r.get("uid"))!=u):raise ValueError("Scouting-Profil UID unklar")
   r["uid"]=u; r["uid_status"]="BELEGT" if u else "NICHT VERFUEGBAR";result.append(r)
 return {**x,"identity_context":c,**({"player":result[0]} if single else {"rows":result}),"id_warning":"n ist nur Indexzeile dieser Revision, niemals Spieler-UID; Verknuepfung nur bei eindeutiger UID."}

def training_matches(raw,fixtures,fetch):
 # Legacy training projection has only local match-1 labels, not archive IDs.
 # Join only unique date + own score + both shots and xG matching the verified archive.
 out=[]
 for m in raw:
  possibilities=[f for f in fixtures if (f.get("day"),f.get("gf"),f.get("ga"))==(m.get("date"),m.get("gf"),m.get("ga"))]
  if len(possibilities)!=1:continue
  f=possibilities[0];mid=f["fixture_id"];require_match(mid);x=fetch(mid)
  a,b=x["value"]["own"],x["value"]["other"]
  if not all(type(m.get(k)) in (int,float) and type(v) in (int,float) and abs(m[k]-v)<.00015 for k,v in (("shots_for",a.get("shots")),("shots_against",b.get("shots")),("xg_for",a.get("expected_goals")),("xga",b.get("expected_goals")))):continue
  assert_match_header(x,mid)
  out.append({**m,"archive_match_id":mid,"fixture":x["fixture"],"archive_revision":x["revision"]["digest"],"identity_status":"verified date/score/shots/xG and unique archive fixture"})
 return out

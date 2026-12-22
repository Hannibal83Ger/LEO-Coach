"""Read-only first-team overview from one accepted FM27 save revision."""
import json,sys,sqlite3
from pathlib import Path
from contextlib import closing

def report(root):
 from source_plan341 import accepted
 from wolke_store import career_key
 from module_sync import committed
 from manual_tactics import snapshot_id
 from gem_nations474 import identity, EU
 doc=accepted(root); source=doc['source']; career=career_key(doc); team=doc['team']; picks=doc['stored_selection']
 club=next((x.get('club_name') for x in picks['starters'] if x.get('club_name')),None)
 def valid_pick(p):return p.get('club_uid')==team['club_uid'] and p.get('team_id')==team['team_id'] and p.get('team_slot')==0 and type(p.get('player_uid')) is int and p['player_uid']>0
 starters={p['player_uid']:p['slot']+1 for p in picks['starters'] if valid_pick(p)}
 bench={p['player_uid'] for p in picks['substitutes'] if valid_pick(p)}
 result=dict(snapshot=snapshot_id(doc),career=career,day=source['game_date'],build=source['build'],live_day=None,rows=[],scope='Startelf, Bank und belegte Ligaminuten der ersten Mannschaft')
 from datawatch49 import active
 catalog=active(root,doc)
 if catalog:
  # The exact accepted first-team roster is authoritative, not the GEM league-cache population.
  for p in catalog["players"]:
   uid=p["uid"]; d=catalog["dossiers"].get(str(uid),{}); ls=[s for s in d.get("season",[]) if s.get("kind")=="league" and s.get("team_uid")==team["team_id"] and s.get("team_scope")=="club"]
   stat=ls[0] if len(ls)==1 else {}
   result["rows"].append(dict(uid=uid,name=p["name"],positions=p.get("positions"),age=p.get("age"),ca=d.get("ability"),pa=d.get("potential"),market=p.get("market"),wage=p.get("wage"),contract_end=p.get("end"),selection="Startelf" if uid in starters else "Bank" if uid in bench else "Kader",slot=starters.get(uid),goals=stat.get("goals"),assists=stat.get("assists"),minutes=stat.get("minutes"),starts=stat.get("starts"),subs=stat.get("substitute_appearances"),rating=stat.get("average_rating")))
  result["rows"].sort(key=lambda row:(0 if row["selection"]=="Startelf" else 1 if row["selection"]=="Bank" else 2,row.get("slot") or 99,row["name"]))
  result["missing_selected"]=len((set(starters)|bench)-{row["uid"] for row in result["rows"]})
  result["scope"]="vollständige exakt zugeordnete erste Mannschaft, Liga separat"
  state=committed(root)
  result["revision"]=state[0] if state else snapshot_id(doc)
  return result
 path=root/'Scouting.sqlite';wal=path.with_name(path.name+'-wal');shm=path.with_name(path.name+'-shm')
 db=None
 try:
  db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);db.execute('select 1 from sources limit 1').fetchone()
 except sqlite3.Error:
  if db is not None:db.close()
  db=None
 # Immutable fallback only for completed, unchanged zero-WAL snapshots.
 with closing(db) if db is not None else _immutable(path,wal,shm) as db:
  db.row_factory=sqlite3.Row;db.execute('pragma trusted_schema=off');db.execute('begin')
  state=committed(root,db,allow_inherited_read=True)
  if not state:raise ValueError('Keine akzeptierte Scouting-Revision.')
  src=state[0];_,_,stamp=identity(root,db,src)
  nat_ok=db.execute('select 1 from gem_nation_state474 where src=? and stamp=?',(src,stamp)).fetchone() is not None
  stat_ok=db.execute('select 1 from gem_stat_state where src=?',(src,)).fetchone() is not None
  candidates={}
  for p in db.execute('select name,position,age,ca,pa,value_high,raw from players where src=? and club=?',(src,club)):
   raw=dict(json.loads(p['raw']));uid=raw.get('Spieler-ID')
   if type(uid) is not int or uid<1 or raw.get('Vertrag · Player uid')!=uid or raw.get('Vertrag · Club uid')!=team['club_uid'] or raw.get('Vertrag · Team id')!=team['team_id']:continue
   if uid in candidates: candidates[uid]=None;continue
   row=dict(uid=uid,name=p['name'],positions=p['position'],age=p['age'],ca=p['ca'],pa=p['pa'],market=p['value_high'],wage=raw.get('Vertrag · Wage'),contract_end=raw.get('Vertrag · End'))
   n=db.execute('select name,primary_db,club_uid from gem_nation474 where src=? and uid=?',(src,str(uid))).fetchone() if nat_ok else None
   if n and n['name']==p['name'] and n['club_uid']==team['club_uid'] and n['primary_db'] is not None:row['nation']=EU.get(n['primary_db'],'UID '+str(n['primary_db']))
   st=db.execute('select doc from gem_season where src=? and uid=?',(src,str(uid))).fetchone() if stat_ok else None
   stat=json.loads(st[0]) if st else {}
   if stat.get('benchmark')!='a-team-league-save-wide' or stat.get('club')!=club:stat={}
   # No youth inclusion from mere contract membership.
   if uid not in starters and uid not in bench and not (stat.get('minutes') or 0)>0:continue
   row.update(selection='Startelf' if uid in starters else 'Bank' if uid in bench else 'Ligaeinsatz',slot=starters.get(uid),goals=stat.get('goals'),assists=stat.get('assists'),minutes=stat.get('minutes'),starts=stat.get('starts'),subs=stat.get('substitute_appearances'),rating=stat.get('average_rating'))
   candidates[uid]=row
  result['rows']=sorted([r for r in candidates.values() if r],key=lambda r:(0 if r['selection']=='Startelf' else 1 if r['selection']=='Bank' else 2,r.get('slot') or 99,r['name']))
  result['revision']=src
  result['missing_selected']=len((set(starters)|bench)-{r['uid'] for r in result['rows']})
  if identity(root,db,src)[2]!=stamp:raise ValueError('Save wechselte während Abfrage.')
 return result

from contextlib import contextmanager
@contextmanager
def _immutable(path,wal,shm):
 def marker():return (path.stat().st_size,path.stat().st_mtime_ns,wal.stat().st_size if wal.exists() else 0,wal.stat().st_mtime_ns if wal.exists() else None)
 old=marker()
 if old[2]!=0:raise ValueError('Aktive WAL; keine verifizierbare Lesekopie.')
 with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:yield db
 if marker()!=old:raise ValueError('Datenbank wechselte während Abfrage.')

if __name__=='__main__':
 try:
  root=Path(sys.argv[1]).absolute();sys.path.insert(0,str(root.parent/'Programm'));result=report(root)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error) as e:result=dict(error='Mannschaftsübersicht momentan nicht eindeutig lesbar.')
 print(json.dumps(result,ensure_ascii=False,allow_nan=False))



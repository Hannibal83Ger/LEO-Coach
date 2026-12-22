
"""Local indexed, career-bound player dossier projection for Wölkchen 4.2."""
from contextlib import closing
from pathlib import Path
import hashlib,json,os,re,sqlite3,sys

GROUPS={
 "overall":"Verein gesamt","league":"Liga","cup":"Pokal","continental":"Kontinental",
 "international":"Nationalmannschaft","non_competitive":"Sonstige Spiele",
 "playoff":"Playoffs","reserve":"Reserve","youth":"Jugend",
}
S=(
 'starts substitute_appearances minutes rated_appearances average_rating player_of_the_match '
 'goals assists expected_goals non_penalty_expected_goals expected_assists shots shots_on_target '
 'penalties_taken penalties_scored key_passes clear_cut_chances_created progressive_passes '
 'passes_attempted passes_completed crosses_attempted crosses_completed dribbles offsides '
 'distance_km high_intensity_sprints possession_won possession_lost blocks shots_blocked '
 'clearances interceptions aerial_challenges_attempted headers_won key_headers tackles_attempted '
 'tackles_completed key_tackles fouls_made fouls_against yellow_cards red_cards '
 'mistakes_leading_to_goal clean_sheets goals_allowed saves_held saves_parried saves_tipped shots_on_target_faced'
).split()

def enum(r):
 return r.get("code") if isinstance(r,dict) else None

def measure(r,name):
 v=r.get(name)
 return v if type(v) in (float,int) and 0<=v<=10000000000 else None

def stats(r):
 k=enum(r.get('kind'))
 if not isinstance(k,str) or not re.fullmatch(r'[a-z_]{1,60}',k) or 'calendar' in k:return None
 doc={n:measure(r,n) for n in S}
 for key in ('club_name','season_year','competition_reference'):doc[key]=r.get(key)
 scope=GROUPS.get(k,k.replace('_',' '))
 if r.get('team_slot') not in (0,None):
  scope+=" · Mannschafts-Slot "+str(r['team_slot'])
 doc['registered_club_name']=r.get('club_name')
 if k=='international':doc['club_name']=None
 doc['team_scope']='national' if k=='international' else 'club' if k in ('overall','league','cup','continental') else 'unknown'
 doc['player_uid']=r.get('player_uid');doc['team_uid']=None;doc['competition_uid']=None;doc['season_uid']=None;doc['actual_role']=None;doc['actual_position']=None
 doc.update(label=scope,kind=k)
 return doc

def read_index(db,table,uid):
 sql="SELECT payload FROM record INDEXED BY record_uid WHERE dataset=? AND uid=? LIMIT 121"
 rows=db.execute(sql,(table,str(uid))).fetchall()
 if len(rows)>120:raise ValueError("Too many player rows")
 return [json.loads(r[0]) for r in rows]

def read_player(root,uid):
 from source_plan341 import accepted
 from wolke_store import club_profile,career_key
 current=accepted(root)
 cached=club_profile(root,current)
 if cached is None:return dict(error='Keine verknüpfte Katalogquelle für diese Karriere.')
 root=Path(root).resolve()
 save_day=current['source']['game_date']
 build=current['source']['build']
 # Historical catalogue is reused read-only; it must be confirmed by this exact
 # career's watched digests and the trusted scoped club snapshot.
 watcher=json.loads((root/'save-shadows'/'watch.json').read_bytes())
 anchor=Path(watcher['active'])
 if not anchor.is_absolute():return dict(error='Aktive Karriere hat keinen Dateibezug.')
 active=hashlib.sha256(os.path.normcase(str(anchor.resolve())).encode('utf-8')).hexdigest()
 scope=watcher['careers'].get(active[:24])
 if not isinstance(scope,dict) or active!=career_key(current):
  return dict(error='Archivquelle nicht eindeutig an diese Karriere gebunden.')
 hashes=set(scope.get('seen_digests',[]))
 hashes.add(scope.get('digest'))
 name='Fortuna-Save-Katalog-20261220T224816.sqlite'
 # A later completed catalogue may be available in this application's data folder.
 # A filename is discovery only; the watched save digest, build and date are still mandatory.
 local=sorted(root.glob("*-Save-Katalog-*.sqlite"),key=lambda p:p.name,reverse=True)[:24]
 legacy=Path(__file__).resolve().parent.parent/'LEO-Coach-4.1'/'Backend'/'Daten'/name
 for p in dict.fromkeys([*local,root/name,legacy]):
  if p.parent==root and p.resolve().parent!=root:continue
  if not p.is_file():continue
  # The catalogue is a completed immutable export; refuse if sidecars exist.
  if any(p.with_name(p.name+s).exists() for s in ('-wal','-shm','-journal')):continue
  with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
   db.execute('pragma trusted_schema=off')
   meta={k:json.loads(v) for k,v in db.execute('select key,payload from source')}
   day=meta.get('game_date','')
   if (meta.get('sha256') not in hashes or meta.get('edition')!='FM27' or meta.get('build')!=build or
       day!=cached['date'] or day>save_day):continue
   players=read_index(db,'players',uid)
   if len(players)!=1 or players[0].get('uid')!=uid:return dict(error='Spieler nicht eindeutig im datierten Katalog.')
   a=players[0];con=a.get('contract') or {}
   def collect(table):
    return [s for q in read_index(db,table,uid) if q.get('player_uid')==uid and (s:=stats(q))]
   season=collect('player_season_stats')
   priority={'overall':0,'league':1,'cup':2,'continental':3,'international':4,'non_competitive':5}
   season.sort(key=lambda s:(priority.get(s['kind'],10),s.get('club_name') or ''))
   history=[r for r in collect('player_season_history') if r.get('club_name') and r.get('season_year')]
   history.sort(key=lambda s:-(s['season_year']))
   attrs={k:v for k,v in (a.get('attributes') or {}).items() if type(v)==int and 1<=v<=20}
   from ability_compass46 import from_attrs
   position=' / '.join(a.get('natural_positions') or [])
   compass=list(from_attrs(attrs,position,detail=True).values())
   traits=[dict(code=t.get('raw'),name=(t.get('label') or {}).get('label'))
           for t in (a.get('traits') or []) if isinstance(t,dict)]
   pstatus=(con.get('squad_status') or {}).get('label') or {}
   return dict(day=day,build=build,source_digest=meta.get("sha256"),reader=meta.get('reader'),name=a.get('name'),club=a.get('club_name'),
       age=a.get('age'),birth_date=a.get('birth_date'),height_cm=a.get('height_cm'),
       positions=' / '.join(a.get('natural_positions') or []),left_foot=a.get('left_foot'),right_foot=a.get('right_foot'),
       ability=(a.get('ability') or {}).get('current'),potential=(a.get('ability') or {}).get('potential'),
       wage=con.get('wage'),contract_start=con.get('start'),contract_end=con.get('end'),
       market=a.get('transfer_value'),squad_status=pstatus.get('label'),attrs=attrs,traits=traits,compass=compass,
       morale=a.get('raw_morale'),suspensions=len(a['suspensions']) if isinstance(a.get('suspensions'),list) else None,
       season=season,history=history[:25])
 return dict(error='Kein geprüfter Katalog für diesen Save-, Build- und Karrierestand vorhanden.')

if __name__=='__main__':
 try:
  if len(sys.argv)!=3:raise ValueError()
  uid=int(sys.argv[2])
  if not (0<uid<=4294967294):raise ValueError()
  root=Path(sys.argv[1]).resolve(strict=True)
  sys.path.insert(0,str(root.parent/'Programm'))
  sys.path.insert(0,str(Path(__file__).resolve().parent/'Backend'/'Programm'))
  result=read_player(root,uid)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):
  result=dict(error='Der lokale Spielerkatalog ist vorübergehend nicht lesbar.')
 print(json.dumps(result,ensure_ascii=False,allow_nan=False))

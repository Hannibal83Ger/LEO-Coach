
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
    from datawatch49 import active
    d=active(root)
    if not d:return dict(error="Kein aktueller, exakt revisionsgebundener Spielerkatalog.")
    record=d.get("dossiers",{}).get(str(uid))
    if not record or record.get("uid")!=uid:return dict(error="Spieler nicht im aktuellen Erstmannschaftskatalog.")
    from ability_compass46 import from_attrs
    compass=list(from_attrs(record["attrs"],record["positions"],detail=True).values())
    return {**record,"compass":compass,"history_status":"Historische Saisons separat; kein aktueller Leistungswert."}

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

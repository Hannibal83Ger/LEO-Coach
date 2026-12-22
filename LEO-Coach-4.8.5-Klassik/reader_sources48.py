"""Read-only source coordinator. Independent scopes: saved, menu, live match, archive.
No writes, no automatic join, no FM launch, no network other than existing loopback GETs.
"""
import argparse,json,sys,pathlib,datetime
ROOT=pathlib.Path(__file__).resolve().parent
BACK=ROOT/'Backend'/'Programm'
LAB=pathlib.Path(__import__('os').environ.get('LEO_READER_ROOT', str(ROOT.parent/'FM27-Reader'))).expanduser()
sys.path[:0]=[str(LAB),str(BACK)]
import reader20,analysis_live,fmlens_archive
def src(status,detail,rows=()):
    return dict(status=status,detail=detail,rows=list(rows))
def menu_projection(live,club,team):
    if (live.get('club',{}).get('native_uid'),live.get('club',{}).get('native_team_id'))!=(club,team):
        raise ValueError('CLUB_TEAM_MISMATCH')
    players=live['players']; names={p['native_uid']:p['name'] for p in players}
    if len(names)!=len(players):raise ValueError('DUPLICATE_PLAYER_UID')
    data=live.get('tactics') or {}; tactics=data.get('tactics') or []; chosen=data.get('active_index_candidate')
    rows=[]
    if type(chosen) is int and 0<=chosen<len(tactics):
        t=tactics[chosen]; mb=t['in_possession']; ob=t['out_of_possession']; pairs=t['pairing_raw']
        if len(mb)!=11 or len(ob)!=11 or sorted(pairs)!=list(range(11)):raise ValueError('INVALID_POSITION_PAIRING')
        slots={s['slot']:s for s in data['slots']}
        def descr(s):return '{} {} [Pos {}]'.format(s.get('position_candidate',{}).get('value') or '?',s.get('role_code_candidate',{}).get('value') or '?',s['position_mask'])
        for i,j in enumerate(pairs):
            uid=slots.get(i,{}).get('native_uid')
            rows.append('{} | Native UID {} | MB {} | OB {}'.format(names.get(uid,'Nicht zugeordnet'),uid or '—',descr(mb[i]),descr(ob[j])))
        for i in sorted(slots):
            if i>=11 and slots[i].get('native_uid') in names:
                uid=slots[i]['native_uid']; rows.append('Bank {} | {} | Native UID {}'.format(i-10,names[uid],uid))
    return src('TEST / COMMUNITY',f"{live['game_date']} | {len(players)} Spieler | {len(tactics)} Taktiken | {len(rows)} Auswahl-Slots | Club {club} / Team {team}. Karrierebindung nicht bestätigt.",rows)
def match_projection(m,club):
    if not m.get('match') or not m.get('own') in ('home','away'):raise ValueError('MATCH_SCOPE_MISSING')
    rows=[f"{m['names'][side]}: "+', '.join(f'{analysis_live.TEAM_FIELDS.get(k,k)} {v}' for k,v in m['team'][side].items()) for side in ('home','away')]
    count=len(m.get('events',[])); xy=sum(p.get('xy') is not None for p in m.get('players',[]))
    rows.append(f'{count} Ereignisse | {xy} Spielerpositionen | Ereignisquelle '+('vorhanden' if m.get('events_available') else 'nicht verfügbar'))
    rows.extend(f"Tick {e['tick']} | {e['side']} | {e['event']} | Match-Spieler-ID {e.get('actor')}" for e in m.get('events',[])[-20:])
    return src('TEST / COMMUNITY',f"Match-ID {m['match']} | {m.get('date')} | Tick {m['tick']} | eigener Club {club}. Keine automatische UID-Verknüpfung.",rows)
def archive_projection(a,club):
    sides=[k for k in ('home','away') if a['teams'][k].get('clubUid')==club]
    if len(sides)!=1 or not a.get('matchId') or not a.get('date'):raise ValueError('ARCHIVE_SCOPE_MISMATCH')
    rows=[f"{a['teams'][k]['name']} | Club-UID {a['teams'][k]['clubUid']}" for k in ('home','away')]
    rows.append(f"{a['frames']} Frames | {a['positions']} Positionsproben | {len(a['events'])} Ereignisse | {len(a['tactics'])} Taktikbeobachtungen")
    rows.append(f"Spieler mit bestätigter Quell-UID: {sum(bool(p.get('uid')) for p in a['players'])}/{len(a['players'])}. Keine automatische Übernahme.")
    return src('TEST / COMMUNITY',f"{a['source']} | Match-ID {a['matchId']} | {a['date']}",rows)
def run(args):
    snapshot=reader20.load_save(str(ROOT/'Backend'/'Daten'/'fm-save-snapshots.sqlite3'))
    if not snapshot:raise ValueError('NO_SAVE_CONTEXT')
    team=snapshot['team']; club,tid=team['club_uid'],team['team_id']
    result={'schema':'leo.reader-sources.48.v1','saved':src('BELEGT (Save-Puffer)',f"{snapshot['source']['game_date']} | Club {club} / Team {tid}"),'menu':src('NICHT VERFÜGBAR','Noch keine Live-Lesung.'),'match':src('NICHT VERFÜGBAR','Noch keine Match-Lesung.'),'archive':src('NICHT VERFÜGBAR','Kein Archiv ausgewählt.')}
    if args.fixture:raise ValueError('PRIVATE_FIXTURE_NOT_DISTRIBUTED')
    if args.pid:
        try:
            with reader20.WindowsReader(args.pid) as rr: live=reader20.capture(rr,team.get('club_name') or team.get('name') or args.club,club)
            result['menu']=menu_projection(live,club,tid)
        except (reader20.ReaderError,OSError,ValueError,TypeError,KeyError) as e:
            result['menu']=src('NICHT VERFÜGBAR',str(e)[:160])
    try: result['match']=match_projection(analysis_live.capture(club),club)
    except (ValueError,OSError,KeyError,TypeError) as e:result['match']=src('NICHT VERFÜGBAR',str(e)[:180])
    if args.archive:
        try:result['archive']=archive_projection(fmlens_archive.read_capture(pathlib.Path(args.archive)),club)
        except (ValueError,OSError,KeyError,TypeError,IndexError) as e:result['archive']=src('NICHT VERFÜGBAR',str(e)[:180])
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--pid',type=int);p.add_argument('--club',default='');p.add_argument('--archive');p.add_argument('--fixture',action='store_true')
    a=p.parse_args()
    print(json.dumps(run(a),ensure_ascii=False))
if __name__=='__main__':main()

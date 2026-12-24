"""LEO career memory QA: independent session SQLite indexes, immutable verified objects.
Default queries are session-local. Historical data is opt-in. No game/production writes.
Raw captures retain every byte/frame; no missing data is synthesized.
"""
from __future__ import annotations
import argparse, contextlib, datetime as dt, hashlib, json, os, re, shutil, sqlite3, sys, tempfile, uuid, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'SessionArchiv-Labor'
PROJECT=ROOT.parent.parent
DECODER=PROJECT/'Entwicklung'/'LEO-MatchArchive-Labor'
GIB=1024**3
RESERVE=50*GIB
KINDS={'matchlens_raw','matchlens_unassigned_raw','save_raw','save_database','reader_snapshot','reader_database','ram_reader_validated','research_report','decoder_manifest'}
SIDES=('home','away')
CAT_SCHEMA='''CREATE TABLE IF NOT EXISTS session(id TEXT PRIMARY KEY, career TEXT NOT NULL, club INTEGER NOT NULL, token TEXT NOT NULL, opened TEXT NOT NULL, closed TEXT, state TEXT NOT NULL CHECK(state IN ('ACTIVE','SEALED','LEGACY')), UNIQUE(career,club,token));
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON session(career,club) WHERE state='ACTIVE';'''
SCORE_SCHEMA='''CREATE TABLE IF NOT EXISTS score_change(match_id TEXT NOT NULL REFERENCES match(match_id), tick INTEGER NOT NULL, side TEXT NOT NULL, display_tick INTEGER NOT NULL, period INTEGER NOT NULL, before_goals INTEGER NOT NULL, after_goals INTEGER NOT NULL, home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL, linked_seq INTEGER, link_status TEXT NOT NULL, PRIMARY KEY(match_id,tick,side))'''
SESSION_SCHEMA='''CREATE TABLE IF NOT EXISTS identity(id TEXT PRIMARY KEY, career TEXT NOT NULL, club INTEGER NOT NULL, token TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS asset(sha TEXT NOT NULL, kind TEXT NOT NULL, source_id TEXT NOT NULL, captured TEXT NOT NULL, bytes INTEGER NOT NULL, coverage TEXT NOT NULL, PRIMARY KEY(kind,source_id,sha));
CREATE TABLE IF NOT EXISTS match(match_id TEXT PRIMARY KEY, sha TEXT UNIQUE NOT NULL, day TEXT NOT NULL, home_uid INTEGER NOT NULL, away_uid INTEGER NOT NULL, home_name TEXT NOT NULL, away_name TEXT NOT NULL, home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL, frames INTEGER NOT NULL, event_count INTEGER NOT NULL, goal_coverage TEXT NOT NULL, stats TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event(match_id TEXT NOT NULL REFERENCES match(match_id), seq INTEGER NOT NULL, tick INTEGER NOT NULL, display_tick INTEGER, period INTEGER, side TEXT NOT NULL, type INTEGER NOT NULL, player_id INTEGER, receiver_id INTEGER, completion INTEGER, raw_json TEXT NOT NULL, PRIMARY KEY(match_id,seq));
CREATE INDEX IF NOT EXISTS event_type_time ON event(match_id,type,tick);
CREATE TABLE IF NOT EXISTS player(match_id TEXT NOT NULL REFERENCES match(match_id), side TEXT NOT NULL, player_id INTEGER NOT NULL, uid INTEGER, name TEXT NOT NULL, PRIMARY KEY(match_id,side,player_id));
CREATE TABLE IF NOT EXISTS period_stats(match_id TEXT NOT NULL REFERENCES match(match_id), period INTEGER NOT NULL, stats TEXT NOT NULL, PRIMARY KEY(match_id,period));
CREATE TABLE IF NOT EXISTS retained_fixture(source_sha TEXT NOT NULL, fixture TEXT NOT NULL, day TEXT NOT NULL, own_team INTEGER NOT NULL, opponent_team INTEGER NOT NULL, opponent TEXT, gf INTEGER NOT NULL, ga INTEGER NOT NULL, event_coverage TEXT NOT NULL, raw_json TEXT NOT NULL, PRIMARY KEY(source_sha,fixture));
CREATE TABLE IF NOT EXISTS retained_event(source_sha TEXT NOT NULL, fixture TEXT NOT NULL, kind TEXT NOT NULL, side TEXT NOT NULL, ordinal INTEGER NOT NULL, minute INTEGER, second INTEGER, native_clock INTEGER, outcome TEXT, raw_json TEXT NOT NULL, PRIMARY KEY(source_sha,fixture,kind,side,ordinal), FOREIGN KEY(source_sha,fixture) REFERENCES retained_fixture(source_sha,fixture));
CREATE INDEX IF NOT EXISTS retained_goal_search ON retained_event(kind,outcome,fixture);'''
def utc():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')
def js(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(s):return hashlib.sha256(s).hexdigest()
def sig(p):
 s=p.stat();return s.st_size,s.st_mtime_ns
@contextlib.contextmanager
def connect(path,readonly=False):
 path=Path(path).resolve();db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=10) if readonly else sqlite3.connect(path,timeout=10)
 try:
  db.row_factory=sqlite3.Row;db.execute('pragma foreign_keys=on');db.execute('pragma trusted_schema=off')
  if readonly:db.execute('pragma query_only=on')
  yield db
 finally:db.close()
class Archive:
 def __init__(self,root=ROOT,reserve=RESERVE):self.root=Path(root).resolve();self.reserve=reserve;self.catalog=self.root/'catalog.sqlite'
 def init(self):
  self.root.mkdir(parents=True,exist_ok=True)
  with connect(self.catalog) as db:db.executescript(CAT_SCHEMA)
 def space(self,n):
  if shutil.disk_usage(self.root).free < self.reserve+n:raise RuntimeError('Disk reserve: no capture committed; original untouched')
 def session_path(self,sid):
  if not re.fullmatch('[a-f0-9]{32}',sid):raise ValueError('invalid session id')
  return self.root/'sessions'/sid/'session.sqlite'
 def open(self,career,club,token,legacy=False):
  if not re.fullmatch('[a-f0-9]{64}',career) or type(club)is not int or club<=0 or not isinstance(token,str) or not 1<=len(token)<=200:raise ValueError('verified career/club/session token required')
  self.init();self.space(2*1024**2)
  with connect(self.catalog) as c:
   c.execute('begin immediate')
   old=c.execute('select * from session where career=? and club=? and token=?',(career,club,token)).fetchone()
   if old:
    if old['closed'] is not None or old['state']=='SEALED' or (old['state']=='LEGACY')!=legacy:raise ValueError('sealed or incompatible session cannot reopen')
    if not self.session_path(old['id']).is_file():raise RuntimeError('session file missing')
    c.commit();return dict(old)
   if not legacy and c.execute("select 1 from session where career=? and club=? and state='ACTIVE'",(career,club)).fetchone():raise ValueError('seal previous session before new session')
   sid=uuid.uuid4().hex;path=self.session_path(sid);path.parent.mkdir(parents=True,exist_ok=False)
   with connect(path) as d:
    d.executescript(SESSION_SCHEMA);d.execute(SCORE_SCHEMA);d.execute('insert into identity values (?,?,?,?)',(sid,career,club,token));d.commit()
   c.execute('insert into session values (?,?,?,?,?,null,?)',(sid,career,club,token,utc(),'LEGACY' if legacy else 'ACTIVE'));c.commit()
   return dict(c.execute('select * from session where id=?',(sid,)).fetchone())
 def get_session(self,sid):
  with connect(self.catalog,True) as c:
   s=c.execute('select * from session where id=?',(sid,)).fetchone()
   if not s:raise ValueError('unknown session')
   return dict(s)
 def current(self,career,club):
  if not self.catalog.is_file():return None
  with connect(self.catalog,True) as c:
   row=c.execute("select * from session where career=? and club=? and state in ('ACTIVE','SEALED') order by state='ACTIVE' desc,opened desc,id desc limit 1",(career,club)).fetchone()
   return dict(row) if row else None
 def history(self,career,club):
  if not self.catalog.is_file():return []
  with connect(self.catalog,True) as c:return [dict(r) for r in c.execute('select * from session where career=? and club=? order by opened desc,id desc',(career,club))]
 def seal(self,sid):
  with connect(self.catalog) as c:
   c.execute('begin immediate');s=c.execute('select * from session where id=?',(sid,)).fetchone()
   if not s or s['state'] not in ('ACTIVE','LEGACY') or s['closed'] is not None:raise ValueError('not open')
   with connect(self.session_path(sid),True) as d:
    if d.execute('pragma quick_check').fetchone()[0]!='ok':raise RuntimeError('session integrity')
   c.execute("update session set state=case when state='LEGACY' then 'LEGACY' else 'SEALED' end,closed=? where id=?",(utc(),sid));c.commit()
 def object_path(self,sha):
  if not re.fullmatch('[a-f0-9]{64}',sha):raise ValueError('invalid digest')
  return self.root/'objects'/sha[:2]/(sha+'.raw')
 def store(self,p):
  p=Path(p).resolve(strict=True);before=sig(p);self.space(before[0]);h=hashlib.sha256();temp=None
  incoming=self.root/'objects'/'incoming';incoming.mkdir(parents=True,exist_ok=True)
  try:
   with tempfile.NamedTemporaryFile(dir=incoming,prefix='capture-',suffix='.part',delete=False) as f, p.open('rb') as src:
    temp=Path(f.name)
    while True:
     block=src.read(1024**2)
     if not block:break
     h.update(block);f.write(block)
    f.flush();os.fsync(f.fileno())
   if sig(p)!=before or temp.stat().st_size!=before[0]:raise ValueError('source changed while reading')
   sha=h.hexdigest();obj=self.object_path(sha);obj.parent.mkdir(parents=True,exist_ok=True)
   if obj.exists():
    if obj.stat().st_size!=before[0] or self.hashfile(obj)!=sha:raise RuntimeError('existing object checksum conflict')
   else:os.replace(temp,obj);temp=None
   return sha,before[0]
  finally:
   if temp and temp.exists():temp.unlink()
 @staticmethod
 def hashfile(p):
  h=hashlib.sha256()
  with Path(p).open('rb') as f:
   for b in iter(lambda:f.read(1024**2),b''):h.update(b)
  return h.hexdigest()
 def _identity(self,db,s):
  row=db.execute('select * from identity').fetchall()
  if len(row)!=1 or tuple(row[0])!=(s['id'],s['career'],s['club'],s['token']):raise ValueError('session identity conflict')
 @contextlib.contextmanager
 def writable_session(self,sid):
  with connect(self.catalog) as cat:
   cat.execute('begin immediate');row=cat.execute('select * from session where id=?',(sid,)).fetchone()
   if not row or row['closed'] is not None or row['state']=='SEALED':raise ValueError('unknown or sealed session')
   with connect(self.session_path(sid)) as db:
    self._identity(db,dict(row));db.execute('begin immediate');yield db;db.commit()
   cat.commit()
 def ingest_asset(self,sid,path,kind,source_id,coverage):
  if kind not in KINDS or kind=='matchlens_raw' or not source_id or not coverage:raise ValueError('known asset kind and explicit source identity/coverage required')
  if kind=='matchlens_unassigned_raw' and (Path(path).suffix.lower()!='.fmlens' or '.pending' in Path(path).parts):raise ValueError('finalized native capture required')
  s=self.get_session(sid)
  if s['closed'] is not None or s['state']=='SEALED':raise ValueError('sealed archive immutable')
  sha,size=self.store(path)
  with self.writable_session(sid) as db:
   db.execute('insert or ignore into asset values (?,?,?,?,?,?)',(sha,kind,source_id,utc(),size,coverage))
  return {'sha':sha,'bytes':size,'kind':kind}
 def ingest_sqlite(self,sid,path,kind,source_id,coverage):
  # SQLite's backup API retains a coherent snapshot incl. committed WAL; never copy live DB file blindly.
  self.init();p=Path(path).resolve(strict=True);self.space(p.stat().st_size*2)
  with tempfile.TemporaryDirectory(dir=self.root,prefix='sql-snapshot-') as tmp:
   target=Path(tmp)/'snapshot.sqlite'
   with connect(p,True) as src,connect(target) as dst:src.backup(dst,pages=128,sleep=.01)
   with connect(target,True) as chk:
    if chk.execute('pragma quick_check').fetchone()[0]!='ok':raise RuntimeError('SQLite snapshot failed validation')
   return self.ingest_asset(sid,target,kind,source_id,coverage)
 def ingest_capture(self,sid,path):
  s=self.get_session(sid)
  if s['closed'] is not None or s['state']=='SEALED':raise ValueError('sealed archive immutable')
  p=Path(path).resolve(strict=True)
  if p.suffix.lower()!='.fmlens' or '.pending' in p.parts:raise ValueError('finalized native capture required')
  sha,size=self.store(p);obj=self.object_path(sha)
  # Parse archived copy, not a mutable live file.
  mid,meta,events,times,period_stats,n,score_changes=decode(obj)
  if sum(meta[x].get('clubUid')==s['club'] for x in SIDES)!=1:raise ValueError('club identity mismatch')
  day=dt.date.fromisoformat(meta['date']).isoformat();final=period_stats[max(period_stats)]
  count={side:sum(e['type']==1 and e['side']==side for e in events.values()) for side in SIDES}
  coverage='MATCHED_SCORE' if all(count[side]==final[side].get('goals',0) for side in SIDES) else 'OPEN_SCORE_EVENT_MISMATCH'
  with self.writable_session(sid) as db:
   old=db.execute('select sha from match where match_id=?',(mid,)).fetchone()
   if old:
    if old[0]!=sha:raise ValueError('same match id with differing bytes; quarantine for review')
    return {'status':'UNCHANGED','match_id':mid,'sha':sha,'frames':n,'goal_coverage':coverage}
   db.execute('insert into match values (?,?,?,?,?,?,?,?,?,?,?,?,?)',(mid,sha,day,meta['home']['clubUid'],meta['away']['clubUid'],meta['home']['name'],meta['away']['name'],final['home'].get('goals',0),final['away'].get('goals',0),n,len(events),coverage,js(final)))
   db.execute('insert into asset values (?,?,?,?,?,?)',(sha,'matchlens_raw',mid,utc(),size,'ALL_NATIVE_BYTES; '+coverage))
   db.executemany('insert into event values (?,?,?,?,?,?,?,?,?,?,?)',((mid,e['sequence'],e['tick'],times.get(e['tick'],(None,None))[0],times.get(e['tick'],(None,None))[1],e['side'],e['type'],e['playerId'],e['receiverId'],e['completion'],js(e)) for e in events.values()))
   db.executemany('insert into player values (?,?,?,?,?)',((mid,side,pid,m.get('uid'),m.get('name') or '') for (side,pid),m in ((k,v) for k,v in meta.items() if isinstance(k,tuple))))
   db.executemany('insert into period_stats values (?,?,?)',((mid,period,js(value)) for period,value in period_stats.items()));db.execute(SCORE_SCHEMA);db.executemany('insert into score_change values (?,?,?,?,?,?,?,?,?,?,?)',score_rows(mid,score_changes,events))
  return {'status':'PASS','match_id':mid,'sha':sha,'frames':n,'events':len(events),'goal_coverage':coverage}
 def ingest_retained(self,sid,path,source_id,team_id):
  asset=self.ingest_sqlite(sid,path,'save_database',source_id,'COMPLETE_CONSISTENT_SQLITE_BACKUP; retained evidence as available')
  sha=asset['sha'];obj=self.object_path(sha);s=self.get_session(sid);rows=[];events=[]
  with connect(obj,True) as src:
   raw=src.execute("select m.id,m.fixture,m.day,m.own,m.opponent,e.kind,b.data,b.raw_bytes,b.id from match m join evidence e on e.match_id=m.id join blob b on b.id=e.blob_id where m.own=? and e.kind in ('partie','shots','passes','crosses','actions') order by e.recorded,e.blob_id",(team_id,)).fetchall()
   packages={}
   for r in raw:
    if r['raw_bytes']>24*1024**2:raise ValueError('retained evidence too large')
    z=zlib.decompressobj();plain=z.decompress(r['data'],r['raw_bytes']+1)
    if len(plain)!=r['raw_bytes'] or not z.eof or z.unused_data or z.unconsumed_tail:raise ValueError('retained blob invalid')
    if digest(plain)!=r[8]:raise ValueError('retained blob digest mismatch')
    packages.setdefault(r[0],{'fixture':r[1],'day':r[2],'own':r[3],'opponent':r[4]})[r[5]]=json.loads(plain)
   for pack in packages.values():
    g=pack.get('partie');
    if not g or g.get('team_id')!=team_id or g.get('club_unique_id')!=s['club'] or g.get('opponent_id')!=pack['opponent'] or g.get('date')!=pack['day']:continue
    shots=pack.get('shots',{});counts={side:sum(x.get('result')=='Tor' for x in shots.get(side,[])) for side in ('own','other')};cov='MATCHED_SCORE' if shots and counts['own']==g['gf'] and counts['other']==g['ga'] else ('OPEN_SCORE_EVENT_MISMATCH' if shots else 'NO_RETAINED_SHOTS')
    fixture=pack['fixture'];rows.append((sha,fixture,pack['day'],team_id,pack['opponent'],g.get('opponent'),g['gf'],g['ga'],cov,js(g)))
    for kind in ('shots','passes','crosses','actions'):
     for side,items in pack.get(kind,{}).items():
      if side not in ('own','other') or not isinstance(items,list):continue
      for ordinal,event in enumerate(items):
       if not isinstance(event,dict):continue
       events.append((sha,fixture,kind,side,ordinal,event.get('minute'),event.get('second'),event.get('clock'),event.get('result'),js(event)))
  with self.writable_session(sid) as db:
   db.executemany('insert or ignore into retained_fixture values (?,?,?,?,?,?,?,?,?,?)',rows);db.executemany('insert or ignore into retained_event values (?,?,?,?,?,?,?,?,?,?)',events)
  return {'status':'PASS','asset':asset,'fixtures':len(rows),'events':len(events),'score_matched':sum(r[8]=='MATCHED_SCORE' for r in rows)}
 def retained_goals(self,sid):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   self._identity(db,s)
   return [dict(r) for r in db.execute("select f.day,f.opponent,f.gf,f.ga,f.event_coverage,e.side,e.minute,e.second,e.native_clock,e.ordinal,f.source_sha,f.fixture from retained_event e join retained_fixture f using(source_sha,fixture) where kind='shots' and outcome='Tor' and f.event_coverage='MATCHED_SCORE' order by f.day,e.native_clock")]
 def replay_source(self,sid,match_id):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   self._identity(db,s);row=db.execute('select sha,frames,goal_coverage from match where match_id=?',(match_id,)).fetchone()
   if not row:raise ValueError('capture absent in selected session')
   p=self.object_path(row['sha']);
   if not p.is_file() or self.hashfile(p)!=row['sha']:raise RuntimeError('raw replay source invalid')
   return {'match_id':match_id,'sha':row['sha'],'frames':row['frames'],'path':str(p),'coverage':row['goal_coverage']}
 def reindex_scores(self,sid):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   rows=db.execute('select match_id,sha from match order by day').fetchall()
  done=0;count=0
  for row in rows:
   if (Path(__file__).resolve().parent/'STOP').exists() or (Path(__file__).resolve().parent/'.inference-qa.lock').exists():raise RuntimeError('STOP/competing work')
   p=self.object_path(row['sha']);
   if self.hashfile(p)!=row['sha']:raise RuntimeError('raw replay source invalid')
   mid,meta,events,times,periods,n,changes=decode(p)
   if mid!=row['match_id']:raise ValueError('raw match identity changed')
   items=list(score_rows(mid,changes,events));
   with self.writable_session(sid) as db:
    db.execute(SCORE_SCHEMA);db.executemany('insert or ignore into score_change values (?,?,?,?,?,?,?,?,?,?,?)',items)
   done+=1;count+=len(items)
  return {'status':'PASS','matches':done,'score_changes':count}
 def score_timeline(self,sid,match_id=None):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   self._identity(db,s)
   if not db.execute("select 1 from sqlite_master where name='score_change'").fetchone():return []
   q=' where s.match_id=?' if match_id else '';args=(match_id,) if match_id else ()
   return [dict(r) for r in db.execute('select m.day,s.*,e.player_id,p.uid,p.name from score_change s join match m on m.match_id=s.match_id left join event e on e.match_id=s.match_id and e.seq=s.linked_seq left join player p on p.match_id=e.match_id and p.side=e.side and p.player_id=e.player_id'+q+' order by m.day,s.tick,s.side',args)]
 def summary(self,sid):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   self._identity(db,s);n=db.execute('select count(*),coalesce(sum(frames),0),coalesce(sum(event_count),0) from match').fetchone(); assets=db.execute('select kind,count(*),sum(bytes) from asset group by kind').fetchall()
   return {'session':s,'matches':n[0],'frames':n[1],'events':n[2],'assets':[dict(r) for r in assets],'retained_fixtures':db.execute('select count(*) from retained_fixture').fetchone()[0],'retained_events':db.execute('select count(*) from retained_event').fetchone()[0],'integrity':db.execute('pragma quick_check').fetchone()[0]}
 def goals(self,sid,match_id=None):
  s=self.get_session(sid)
  with connect(self.session_path(sid),True) as db:
   self._identity(db,s);where=' and m.match_id=?' if match_id else '';args=(match_id,) if match_id else ()
   return [dict(r) for r in db.execute('select m.match_id,m.day,m.home_name,m.away_name,m.goal_coverage,e.seq,e.tick,e.period,e.display_tick,e.side,e.player_id,p.uid,p.name,m.sha from event e join match m on m.match_id=e.match_id left join player p on p.match_id=e.match_id and p.side=e.side and p.player_id=e.player_id where e.type=1'+where+' order by m.day,e.tick',args)]
def decode(path):
 sys.path.insert(0,str(DECODER));import fmlens_archive as l
 meta={};mid=None;events={};times={};periods={};n=0;changes=[];last_score=(0,0)
 for k,d in l.records(path):
  if k==0:mid=d
  elif k in (1,5):l.metadata(d,meta,k==5)
  elif k==2:
   for t,dp,per,owner,z,w,ln,teams,players,ev,ta,bx,by in l.block(*d,include_ball=True):
    n+=1;times[t]=(dp,per);periods[per]={s:teams[s].copy() for s in SIDES}
    now=tuple(teams[s].get('goals',0) for s in SIDES)
    for i,side in enumerate(SIDES):
     if now[i]!=last_score[i]:changes.append((t,side,dp,per,last_score[i],now[i],now[0],now[1],n==1))
    last_score=now
    for e in ev:events[e['sequence']]=e.copy()
 if not mid or not n or not periods or not all(k in meta for k in ('date','home','away')):raise ValueError('incomplete native archive')
 return mid,meta,events,times,periods,n,changes
def score_rows(mid,changes,events):
 for t,side,dp,per,before,after,home,away,initial in changes:
  hit=[e for e in events.values() if ((e['type']==1 and e['side']==side) or e['type']==49) and abs(e['completion']-t)<=8]
  if initial:seq=None;state='INITIAL_NONZERO'
  elif after-before!=1:seq=None;state='SCORE_REVISED_OR_JUMP'
  elif len(hit)==1:seq=hit[0]['sequence'];state='UNIQUE_NATIVE_EVENT'
  else:seq=None;state='SCORE_TIME_ONLY' if not hit else 'AMBIGUOUS_EVENT'
  yield(mid,t,side,dp,per,before,after,home,away,seq,state)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=ROOT);sub=p.add_subparsers(dest='cmd',required=True)
 for cmd in ('open','legacy','current','history'):
  a=sub.add_parser(cmd);a.add_argument('--career',required=True);a.add_argument('--club',required=True,type=int)
  if cmd in ('open','legacy'):a.add_argument('--token',required=True)
 for cmd in ('seal','summary','goals','retained-goals','replay-source','score-timeline','reindex-scores','capture','asset','sqlite','retained'):
  a=sub.add_parser(cmd);a.add_argument('--session',required=True)
  if cmd in ('goals','replay-source','score-timeline'):a.add_argument('--match',required=cmd=='replay-source')
  if cmd in ('capture','asset','sqlite','retained'):a.add_argument('--path',required=True,type=Path)
  if cmd=='retained':a.add_argument('--source-id',required=True);a.add_argument('--team-id',required=True,type=int)
  if cmd in ('asset','sqlite'):a.add_argument('--kind',required=True,choices=sorted(KINDS-{'matchlens_raw'}));a.add_argument('--source-id',required=True);a.add_argument('--coverage',required=True)
 a=p.parse_args();ar=Archive(a.root)
 if a.cmd in ('open','legacy','seal','capture','asset','sqlite','retained','reindex-scores') and os.environ.get('LEO_SESSION_ARCHIVE_AUTHORIZED')!='1':raise ValueError('session archive write authorization required')
 if a.cmd in ('open','legacy'):r=ar.open(a.career,a.club,a.token,a.cmd=='legacy')
 elif a.cmd=='current':r=ar.current(a.career,a.club)
 elif a.cmd=='history':r=ar.history(a.career,a.club)
 elif a.cmd=='seal':ar.seal(a.session);r=ar.summary(a.session)
 elif a.cmd=='summary':r=ar.summary(a.session)
 elif a.cmd=='goals':r=ar.goals(a.session,a.match)
 elif a.cmd=='retained-goals':r=ar.retained_goals(a.session)
 elif a.cmd=='score-timeline':r=ar.score_timeline(a.session,a.match)
 elif a.cmd=='reindex-scores':r=ar.reindex_scores(a.session)
 elif a.cmd=='replay-source':r=ar.replay_source(a.session,a.match)
 elif a.cmd=='retained':r=ar.ingest_retained(a.session,a.path,a.source_id,a.team_id)
 elif a.cmd=='capture':r=ar.ingest_capture(a.session,a.path)
 elif a.cmd=='asset':r=ar.ingest_asset(a.session,a.path,a.kind,a.source_id,a.coverage)
 else:r=ar.ingest_sqlite(a.session,a.path,a.kind,a.source_id,a.coverage)
 print(js(r))
if __name__=='__main__':main()

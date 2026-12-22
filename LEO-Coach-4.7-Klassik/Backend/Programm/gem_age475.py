"""Age/position peer reference for a single accepted career revision; no FM writes."""
from bisect import bisect_left,bisect_right
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import gzip,json,os,sqlite3,threading
from role_panel import natural
VERSION=475
MIN_PEERS=30
CORE={
 'gk':('reflexes','handling','oneonones','positioning','aerialreach','communication'),
 'dc':('marking','tackling','positioning','anticipation','heading','jumpingreach','strength','pace'),
 'dm':('tackling','positioning','anticipation','passing','vision','decisions','strength','teamwork'),
 'dl':('acceleration','pace','stamina','tackling','positioning','crossing','passing','workrate'),
 'mc':('passing','vision','firsttouch','technique','decisions','anticipation','teamwork','stamina'),
 'amc':('passing','vision','firsttouch','technique','decisions','offtheball','dribbling','flair'),
 'aml':('acceleration','pace','dribbling','firsttouch','crossing','technique','offtheball','decisions'),
 'stc':('finishing','offtheball','anticipation','composure','firsttouch','acceleration','pace','strength')}
for a,b in {'sw':'dc','dr':'dl','wbl':'dl','wbr':'dl','amr':'aml','ml':'aml','mr':'aml'}.items():CORE[a]=CORE[b]
_lock=threading.RLock();_scope_cache={};_age_cache={}
def scope(root,db,src):
 if root is None:return None
 from league_reference471 import open_ref
 from module_sync import committed
 from source_plan341 import accepted
 import hashlib
 try:
  state=committed(root,db,allow_inherited_read=True)
  if not state or state[0]!=src:return None
  doc=accepted(root);source=doc['source'];path=Path(state[1]).resolve()
  if path!=Path(source['file']).resolve():return None
  meta=json.loads(path.with_suffix('.origin.json').read_bytes());digest=meta.get('digest')
  if not isinstance(digest,str) or len(digest)!=64:return None
  career=hashlib.sha256(os.path.normcase(str(Path(state[2]).resolve())).encode()).hexdigest()
  sid='save:'+career[:24]+':'+digest
  with closing(open_ref()) as rd:
   d=rd.execute("select game_date from source where source_id=? and source_type='CAREER' and career_id=?",(sid,career)).fetchone()
   g=rd.execute('select gender from club where source_id=? and club_uid=?',(sid,doc['team']['club_uid'])).fetchone()
   if not d or d[0]!=source['game_date'] or not g or g[0] not in (0,1):return None
   ref=dict(source=sid,day=d[0],gender=g[0])
   key=(str(Path(root).resolve()),src,ref['source'])
   with _lock:
    if key in _scope_cache:return _scope_cache[key]
    genders={str(uid):g for uid,g in rd.execute('select player_uid,gender from player where source_id=?',(ref['source'],)) if g in (0,1)}
    info=dict(key=key,src=src,reference=ref['source'],day=ref['day'],target_gender=ref['gender'],genders=genders)
    _scope_cache.clear();_scope_cache[key]=info
    return info
 except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):return None

def gender_ok(info,uid):
 return not info or info['genders'].get(str(uid)) in (None,info['target_gender'])
def gender_status(info,uid):
 if not info or str(uid) not in info['genders']:return 'NICHT VERFUEGBAR'
 return 'PASSEND' if gender_ok(info,uid) else 'ANDERE WETTBEWERBSKATEGORIE'
def raw_score(attrs,pos,ca,pa):
 from gem_practice473 import youth_basis
 keys=CORE.get(pos,());values=[attrs.get(k) for k in keys]
 if not keys or not all(type(v)==int and 1<=v<=20 for v in values) or not all(type(v)==int and 1<=v<=200 for v in (ca,pa)) or pa<ca:return None
 m=youth_basis(attrs,pos,0)['score']
 if m is None:return None
 core=5*sum(values)/len(values)
 return round(.50*core+.30*m+.10*ca/2+.10*pa/2,4),round(core,1),m

def percentile(values,value):
 if len(values)<MIN_PEERS:return None
 return round(50*(bisect_left(values,value)+bisect_right(values,value))/len(values),2)

def build(root,db,src,info,readonly=False,cancel=None):
 if not info:return None
 key=info['key'];path=Path(root)/'gem-age475-cache.json.gz';stamp=[VERSION,*key]
 with _lock:
  if key in _age_cache:return _age_cache[key]
  try:
   with gzip.open(path,'rt',encoding='utf-8') as f:cache=json.load(f)
   if cache.get('stamp')==stamp and isinstance(cache.get('rows'),dict) and isinstance(cache.get('bins'),dict):
    _age_cache.clear();_age_cache[key]=cache;return cache
  except (OSError,ValueError,TypeError):pass
  from gem_intelligence import adjusted_attributes
  rows={};bins=defaultdict(list);seen=set();duplicates=set()
  for i,r in enumerate(db.execute('select tag,age,position,ca,pa,raw from players where src=? and age between 12 and 20',(src,))):
   if i%128==0 and cancel and cancel.is_set():return None
   uid=str(r[0]);gender=info['genders'].get(uid)
   if gender not in (0,1):continue
   if uid in seen:duplicates.add(uid);continue
   seen.add(uid)
   attrs=adjusted_attributes(r[5]);vals={}
   for pos in natural(r[2]):
    if (v:=raw_score(attrs,pos,r[3],r[4])) is not None:vals[pos]=v
   if vals:rows[uid]=[r[1],gender,vals]
  for uid in duplicates:rows.pop(uid,None)
  for age,g,vals in rows.values():
   for pos,v in vals.items():bins[f'{age}:{g}:{pos}'].append(v[0])
  cache={'stamp':stamp,'rows':rows,'bins':{k:sorted(v) for k,v in bins.items()}}
  if not readonly:
   import tempfile
   temp=None
   try:
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='gem-age475-',suffix='.tmp',delete=False) as t:temp=Path(t.name)
    with gzip.open(temp,'wt',encoding='utf-8',compresslevel=3) as f:json.dump(cache,f,separators=(',',':'))
    os.replace(temp,path)
   except OSError:
    if temp is not None:
     try:temp.unlink(missing_ok=True)
     except OSError:pass
  _age_cache.clear();_age_cache[key]=cache;return cache

def lookup(cache,info,uid,position=None):
 uid=str(uid);missing={'index':None,'status':'NICHT VERFUEGBAR','uid':uid,'gender_status':gender_status(info,uid)}
 if not cache or not info or uid not in cache['rows']:return missing
 age,g,vals=cache['rows'][uid];pos=position if position else max(vals,key=lambda p:(vals[p][1],p))
 if pos not in vals:return missing
 score,core,mental=vals[pos];pool=cache['bins'].get(f'{age}:{g}:{pos}',[]);pct=percentile(pool,score)
 return dict(index=pct,absolute_core=core,mental=mental,raw_composite=score,age=age,position=pos,gender=g,peers=len(pool),peers_strictly_better=len(pool)-bisect_right(pool,score),peers_equal=bisect_right(pool,score)-bisect_left(pool,score),uid=uid,source_revision=info['src'],reference=info['reference'],data_day=info['day'],gender_status=gender_status(info,uid),status='TEST: Perzentil Altersjahr/Position/Kategorie' if pct is not None else 'NICHT VERFUEGBAR: zu wenige Peers')

def for_player(root,db,src,uid,position=None):
 info=scope(root,db,src);return lookup(build(root,db,src,info,True),info,uid,position)

def attach(row,doc,youth_focus=False):
 row['age475']=doc
 if youth_focus:
  row['gem_absolute475']=round(row['gemfit']*5,1)
 if 'advanced' in row:row['advanced']['age475']=doc;row['advanced']['gem_absolute475']=row.get('gem_absolute475')
 return row

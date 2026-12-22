"""Snapshot-scoped nationality supplement; no live reader or FM writes."""
from pathlib import Path
import json,sys,sqlite3,warnings
EU={755:"AT",757:"BE",760:"BG",761:"HR",762:"CY",763:"CZ",764:"DK",766:"EE",768:"FI",769:"FR",771:"DE",772:"GR",773:"HU",776:"IT",777:"LV",779:"LT",780:"LU",782:"MT",784:"NL",787:"PL",788:"PT",789:"IE",790:"RO",794:"SK",795:"SI",796:"ES",797:"SE"}
REGIONS=("Alle","Deutschland","EU-Nationalität","EU-intern")
DUAL=("Ja","Nein")
SCHEMA="""CREATE TABLE IF NOT EXISTS gem_nation474(src TEXT NOT NULL,uid TEXT NOT NULL,name TEXT NOT NULL,game_uid INTEGER,primary_db INTEGER,secondary_db TEXT NOT NULL,club_db INTEGER,club_uid INTEGER,PRIMARY KEY(src,uid));
CREATE TABLE IF NOT EXISTS gem_nation_state474(src TEXT PRIMARY KEY,stamp TEXT NOT NULL,count INTEGER NOT NULL);"""
def identity(root,db,src):
 if root is None:raise ValueError("Keine aktuelle Save-Quelle für Nationalitätsfilter")
 from source_plan341 import accepted
 from module_sync import committed
 import hashlib,os
 doc=accepted(root);source=doc["source"];path=Path(source["file"])
 row=db.execute("select name,stats from sources where id=?",(src,)).fetchone()
 state=committed(root,db,allow_inherited_read=True)
 if not row or not state or state[0]!=src or Path(state[1]).resolve()!=path.resolve():raise ValueError("Nationalität nur im exakt übernommenen Save verfügbar")
 career=hashlib.sha256(os.path.normcase(str(Path(state[2]).resolve())).encode()).hexdigest()
 stats=json.loads(row["stats"]);signature=[path.stat().st_size,path.stat().st_mtime_ns]
 if path.name!=row["name"] or stats.get("loc")!=career or stats.get("date")!=source["game_date"] or stats.get("build")!=source["build"] or signature!=source["signature"]:raise ValueError("Nationalitätsquelle passt nicht zur Suchrevision")
 return doc,path,json.dumps({"schema":1,"src":src,"signature":signature,"date":source["game_date"],"build":source["build"],"career":stats["loc"]},sort_keys=True)
def cached(db,src,stamp):
 try:
  r=db.execute("select count from gem_nation_state474 where src=? and stamp=?",(src,stamp)).fetchone()
  if not r:return None
  rows=db.execute("select * from gem_nation474 where src=?",(src,)).fetchall()
  if len(rows)!=r[0]:return None
  return {x["uid"]:{"name":x["name"],"game_uid":x["game_uid"],"primary":x["primary_db"],"secondary":json.loads(x["secondary_db"]),"club":x["club_db"],"club_uid":x["club_uid"]} for x in rows}
 except sqlite3.Error:return None
def load(root,db,src,cancel=None,progress=None,readonly=False):
 doc,path,stamp=identity(root,db,src)
 if (rows:=cached(db,src,stamp)) is not None:return rows
 if readonly:raise ValueError("Nationalitätsindex für diese Revision noch nicht vorbereitet")
 if progress:progress("Nationalitäten aus vorhandenem Save lesen")
 vendor=Path(__file__).with_name("vendor")
 if str(vendor) not in sys.path:sys.path.insert(0,str(vendor))
 import fmsave
 names={};dupes=set()
 for x in db.execute("select tag,name from players where src=?",(src,)):
  if x["tag"] in names:dupes.add(x["tag"])
  names[x["tag"]]=x["name"]
 found=[]
 with warnings.catch_warnings():
  warnings.simplefilter("ignore")
  with fmsave.open(path) as fm:
   if str(fm.info.game_date)!=doc["source"]["game_date"] or str(fm.info.build)!=doc["source"]["build"]:raise ValueError("Save-Identität geändert")
   nations={n.nation_id:n.database_id for n in fm.nations()}
   if not set(EU)<=set(nations.values()):raise ValueError("EU-Länderkatalog nicht vollständig bestätigt")
   for i,x in enumerate(fm.players()):
    if i%256==0 and cancel and cancel.is_set():return {}
    uid=str(x.uid)
    if uid in dupes or not x.name or names.get(uid)!=x.name:continue
    secondary=sorted({nations[n] for n in x.second_nation_ids if n in nations})
    found.append((src,uid,x.name,x.unique_id,nations.get(x.nation_id),json.dumps(secondary),nations.get(x.club_nation_id),x.club_uid))
 if cancel and cancel.is_set():return {}
 _,_,again=identity(root,db,src)
 if again!=stamp:raise ValueError("Save während Nationalitätsimport gewechselt")
 if not found:raise ValueError("Keine eindeutigen Nationalitätszuordnungen")
 db.executescript(SCHEMA)
 with db:
  db.execute("delete from gem_nation474 where src=?",(src,))
  db.executemany("insert into gem_nation474 values (?,?,?,?,?,?,?,?)",found)
  db.execute("insert or replace into gem_nation_state474 values (?,?,?)",(src,stamp,len(found)))
 return cached(db,src,stamp)
def matches(info,region,dual=True):
 if region=="Alle":return True
 if region not in REGIONS or not info:return False
 vals={info["primary"]}
 if dual:vals.update(info["secondary"])
 if region=="Deutschland":return 771 in vals
 if region=="EU-Nationalität":return bool(vals&EU.keys())
 if region=="EU-intern":return bool(vals&EU.keys()) and info["club"] in EU
 return False
def label(info):
 if not info:return "Unbekannt"
 primary=EU.get(info["primary"],"Nicht-EU" if info["primary"] is not None else "?")
 second=", ".join(EU[k] for k in info["secondary"] if k in EU)
 return primary+(" + "+second if second else "")+(" · Klub "+EU[info["club"]] if info["club"] in EU else " · Klub außerhalb EU/unklar")

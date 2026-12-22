"""CPU-only, source-separated benchmark index. Raw files retained unchanged."""
from pathlib import Path
import sqlite3,json,csv,hashlib,math,re,statistics,zipfile,xml.etree.ElementTree as ET
from contextlib import closing
ROOT=Path(__file__).resolve().parent
RAW=ROOT/"Forschungsquellen-22-12"
DB=ROOT/"LEO-Forschungsindex-v1.sqlite"
FMD=ROOT/"LEO-Forschung.sqlite"
FMD_HASH="" # Populate locally with SHA-256 of your authorized research import.
FIELDS=("p38","unten38","oben38","heim38","auswaerts38","elite38","top38","mid38","bottom38","td_pro_spiel","n","rang")
GROUP=("elite38","top38","mid38","bottom38")
SOURCE={
 "V2-152":("FM27 27.1.0; build 26620374","fmd-twin-mid@2; 3 Gegnergruppen Top/Mid/Bottom; ältere Testroutine; V3 änderte Instruktionsübertragung"),
 "V3-668":("FM27 27.1.0; build 26620374","fmd-twin-mid@3; 3 Gruppen Top/Mid/Bottom, 84 AI-Manager, Heim/Auswärts, gleiche Seeds, Vertrautheit 40, Standardroutinen"),
 "V4-1045":("FM27 27.2.0; build 27154886","fmd-twin-mid@4; 4 Gruppen, 100 Manager, 8.000 je Profil, Gegner-/Wechselbedingungen anders als V5"),
 "V5-1067":("FM27 27.2.1; build 27314995","fmd-twin-mid@5; 4 Gruppen, 100 Manager (59 wie V4), neue Gegnerverteilung, feste Standards und Wechsel, Vertrautheit 40; tatsächliches n je Profil"),
}
FMD_LIMIT="Aggregierte Simulationen, keine Spielverläufe, keine individuellen Rollen-/Instruktionswirkungen; keine kausale/aktuelle Save-Prognose; keine direkte Verrechnung mit anderen Serien. Nur bestätigte FM27-Mechaniken für Empfehlungen."
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def require(x,msg):
 if not x:raise ValueError(msg)
def ro(p):
 c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute("pragma trusted_schema=off");c.execute("pragma query_only=on");return c
def table_source(c,id,title,patch,protocol,url,hash_,n,limit,kind,modules):
 c.execute("INSERT INTO source VALUES(?,?,?,?,?,?,?,?,?,?)",(id,title,patch,protocol,url,hash_,n,limit,kind,js(modules)))
def insert_tactic(c,s,id,title,rank,n,p38,lo,hi,home,away,elite,top,mid,bottom,td,raw):
 require(len(id)>0 and type(n)==int and n>0,"Taktik-ID/n")
 vals=[p38,lo,hi,home,away,elite,top,mid,bottom,td]
 require(all(v is None or isinstance(v,(int,float)) and math.isfinite(v) for v in vals),"Numerik")
 if lo is not None:require(lo<=p38<=hi,"Intervall")
 c.execute("INSERT INTO tactic VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(s,id,title,rank,n,*vals,js(raw)))
def import_fmd(c):
 require(sha(FMD)==FMD_HASH,"Astra-Quelle verändert")
 with closing(ro(FMD)) as r:
  require(r.execute("pragma quick_check").fetchone()[0]=="ok","Astra DB")
  for src in r.execute("select * from quelle"):
   s=src["serie"];rows=r.execute("select * from profil where serie=?",(s,)).fetchall()
   require(len(rows)==src["anzahl"] and sum(x["n"] for x in rows)==src["simulationen"],"Astra counts")
   table_source(c,s,"FMDelicious",*SOURCE[s],src["url"],src["hash"],src["simulationen"],FMD_LIMIT,"tactic",["M10","M19","M60","M61","M62","M64"])
   for x in rows:
    raw=json.loads(x["details"]);st=raw["stats"]
    require(st["matches"]==x["n"]==sum(y["n"] for y in raw["breakdown"]),"Astra match")
    require(st["won"]+st["drawn"]+st["lost"]==x["n"],"Astra WDL")
    insert_tactic(c,s,x["id"],x["titel"],x["rang"],x["n"],*[x[k] for k in FIELDS[:10]],raw)
 for v in (2,3):
  p=RAW/f"FMDelicious-v{v}.json";d=json.loads(p.read_bytes());src=d["definition"]["source"];s=f"V{v}-{d['snapshot_id']}"
  require(s in SOURCE and src["protocol"]==f"fmd-twin-mid@{v}" and d["format"]=="fmdelicious_official_ranking/1","Version")
  rows=d["result"]["ranked"];total=sum(x["n"] for x in rows)
  require(total==d["inputs"]["records_used"]==d["result"]["totals"]["matches"],"Historische counts")
  table_source(c,s,"FMDelicious historisch",*SOURCE[s],f"https://fmdelicious.com/matchlab/rankings/fm27-tactics-twin-mid-v{v}.json",sha(p),total,FMD_LIMIT+" Historischer Patch, keine aktuelle Regel.","tactic",["M19","M60","M61","M62","M64"])
  for x in rows:
   n=x["n"];st=x["stats"];groups={y["value"]:y["score"] for y in x["breakdown"]}
   require(set(groups)=={"Top","Mid","Bottom"} and n==st["matches"]==sum(y["n"] for y in x["breakdown"]),"Historische Gruppen")
   def score(y):
    require(y["matches"]==y["won"]+y["drawn"]+y["lost"]>0,"WDL");return (3*y["won"]+y["drawn"])/y["matches"]
   home,away=score(st["home"]),score(st["away"]);score(st)
   require(abs((home+away)/2-x["score"])<2e-6 and x["lo"]<=x["score"]<=x["hi"],"Historische score")
   v38=lambda n:round(n*38,4)
   insert_tactic(c,s,x["sha"],x["title"],x["rank"],n,v38(x["score"]),v38(x["lo"]),v38(x["hi"]),v38(home),v38(away),None,v38(groups["Top"]),v38(groups["Mid"]),v38(groups["Bottom"]),st["goal_diff_per_match"]["mean"],x)
def import_arena(c):
 rows=[];meta=[];paths=sorted(RAW.glob("FM-Arena-TTS3-page-*.html"))
 for p in paths:
  t=p.read_text(encoding="utf-8",errors="strict")
  require("Patch 27.2.1" in t and "TTS v.3" in t,"Arena version")
  for k,body in re.findall(r'<tr[^>]*id="fmt-tactic-(\d+)"[^>]*>(.*?)</tr>',t,re.S):
   title=re.search(r'<a href="(/threads/[^"]+)">([^<]+)</a>',body)
   nums=re.findall(r'<td class="dataList-cell fmtResultsTable-stat[^"]*">([^<]+)</td>',body)
   if not title or len(nums)<8:raise ValueError("Arena row")
   from html import unescape
   parse=lambda v:float(v.strip().replace(",","").split("/")[0])
   n=int(parse(nums[0]));pp=parse(nums[1]);require("/ 114" in nums[1],"Arena points denominator")
   rows.append((k,unescape(title.group(2)),n,pp,[parse(x) for x in nums[2:8]],p.name,title.group(1)))
  meta.append({"file":p.name,"sha":sha(p)})
 ids={x[0] for x in rows};require(len(ids)==len(rows) and rows,"Arena snapshot duplicate")
 s="ARENA-27.2.1-TTS3-20261222";n=sum(x[2] for x in rows)
 table_source(c,s,"FM-Arena","FM27 27.2.1","TTS v3; öffentliche Rangliste Overall; PTS pro 38 (max.114); Testumfang je Taktik; Rangliste dynamisch","https://www.fm-arena.com/tactic-testing/aggregators/16/",hashlib.sha256(js(meta).encode()).hexdigest(),n,"Lokaler Seiten-Snapshot, keine Exportlizenz bestätigt; nur separat vergleichen. Gedruckte GD/GF/GA auf Tabelle beziehen, nicht per Match umrechnen ohne Beleg. Kein FMDelicious-Vergleich.","tactic",["M19","M61","M62","M64"])
 for rank,(id,title,nn,pp,metrics,file,link) in enumerate(rows,1):
  insert_tactic(c,s,id,title,rank,nn,pp,None,None,None,None,None,None,None,None,None,{"page":file,"thread":link,"table_metrics":{"GD":metrics[0],"GF":metrics[1],"GA":metrics[2],"xGF":metrics[3],"xGA":metrics[4],"xGD":metrics[5]}})
def import_rightmate(c):
 for name,s in (("RightMate-run-count-builds.csv","RM-27.1.0-90"),("RightMate-single-build-sizes.csv","RM-27.1.0-3")):
  p=RAW/name
  with p.open(encoding="utf-8-sig",newline="") as file:rows=list(csv.DictReader(file))
  require(len(rows)==(90 if s.endswith("90") else 3),"RightMate rows")
  n=sum(int(x["matches"]) for x in rows)
  table_source(c,s,"Right Mate, Run Count Study","FM27 27.1.0","9 Heimspiel-Fixtures/3 Saves, feste Aufstellung und Taktik; 10 frische Builds à 200 je Fixture; Zusatzserie 1000/1500/2000 separat","https://github.com/rightmateapp/FM-Lab-Studies/tree/main/fm27-run-count",sha(p),n,"Credits Right Mate, frei nutzbar mit Namensnennung. Build=Cluster, keine IID-Matches unterstellen. Aus Perspektive eigenes Heimteam; keine Ereignisfolgen.","rightmate",["M02","M06","M29","M62","M64"])
  for i,r in enumerate(rows):
   for k in ("matches",):r[k]=int(r[k])
   for k in ("win_pct","draw_pct","loss_pct","points_per_match","goals_for","goals_against","xg_for","xg_against","shots_for","shots_against"):r[k]=float(r[k])
   require(abs(r["win_pct"]+r["draw_pct"]+r["loss_pct"]-100)<.25,"RightMate WDL")
   c.execute("INSERT INTO studyrow VALUES(?,?,?,?,?)",(s,"builds",i+1,r["fixture"],js(r)))
  c.execute("INSERT INTO studytable VALUES(?,?,?,?,?)",(s,"builds","Test-Builds",len(rows),"Win/Draw/Loss Prozent, Rest pro Match; Cluster getrennt"))
def xlsx_sheets(p):
 with zipfile.ZipFile(p) as z:
  require(sum(i.file_size for i in z.infolist())<50_000_000,"XLSX expanded limit")
  require(not any("vbaProject" in i for i in z.namelist()),"Makrodatei abgelehnt")
  wb=ET.fromstring(z.read("xl/workbook.xml"));rel=ET.fromstring(z.read("xl/_rels/workbook.xml.rels"));paths={x.attrib["Id"]:x.attrib["Target"] for x in rel}
  ss=[]
  if "xl/sharedStrings.xml" in z.namelist():
   for e in ET.fromstring(z.read("xl/sharedStrings.xml")):ss.append("".join(t.text or "" for t in e.findall(".//x:t",NS)))
  for s in wb.findall(".//x:sheet",NS):
   target=paths[s.attrib["{"+NS["r"]+"}id"]];target=target.lstrip("/") if target.startswith("/") else "xl/"+target
   require(target.startswith("xl/worksheets/") and ".." not in target,"Sheet path")
   root=ET.fromstring(z.read(target));rows=[]
   for row in root.findall(".//x:row",NS):
    cells={}
    for c in row.findall("x:c",NS):
     v=c.find("x:v",NS);val=v.text if v is not None else None;typ=c.attrib.get("t");key=re.match(r"([A-Z]+)",c.attrib["r"]).group()
     if typ=="s":val=ss[int(val)] if val is not None else None
     elif typ=="inlineStr":val="".join(t.text or "" for t in c.findall(".//x:t",NS))
     elif val is not None and typ not in ("str","e","b"):
      try:val=float(val);val=int(val) if val.is_integer() else val
      except ValueError:pass
     if val is not None:
      cells[key]=val
      if c.find("x:f",NS) is not None:cells[key+"_formula_cache"]=True
    if cells:rows.append((int(row.attrib["r"]),cells))
   yield s.attrib["name"],rows
def import_xlsx(c):
 specs=[
 ("Harvestgreen-20261122-ver4.xlsx","HG-20261122","Attributstudie v4","https://fm-arena.com/threads/completed-in-stages-fm27-new-player-attribute-1-4-8-12-16-20-test-updated-22-11-2026.276/","Hull, alle Spieler Attribute 12, 180cm; ein Attribut der Nicht-Torhüter variiert; 19 EPL-Gegner; getrennte Home/Away/equal-weighted; TE-Werte 75",["M30","M32","M50","M62","M64"]),
 ("Harvestgreen-20261205-ver12.xlsx","HG-20261205","Attributstudie v12","https://www.fm-arena.com/threads/5-12-2026-updated-tikitaka-wingplay-controlpossession-fluidcounterattack-attribute-test.456/","Kumulative Versuche, verschiedene Taktiken, Level 1,4,8,12,16,20; Bedingungen je Blatt; Home/Away strikt trennen; v4-Überlappung",["M30","M32","M51","M62","M64"]),
 ("Harvestgreen-Proficiency-20261207.xlsx","HG-20261207-POS","Positionsvertrautheit","https://fm-arena.com/threads/all-my-position-proficiency-test-for-now-fm27.885/","Positionsvertrautheit variiert nach MB/OB und Position; Basis und Bedingungen je Blatt; 31 starke Gegner in mehreren Versuchen; 1860 je Bedingung in dokumentierten Experimenten",["M10","M11","M31","M39","M43","M62","M64"])]
 for filename,s,title,url,method,mods in specs:
  p=RAW/filename
  table_source(c,s,"harvestgreen22 "+title,"FM27; exakter Build nicht verifiziert",method,url,sha(p),None,"Community-Experiment, keine universelle Regel, Lizenz nicht bestätigt: nur private lokale Forschung. Blatt/Zeile/Einheit bewahren; keine Summierung über kumulative Arbeitsmappen oder Tabellen; Formeln nicht ausgeführt.","xlsx",mods)
  for si,(name,rows) in enumerate(xlsx_sheets(p),1):
   tid=f"S{si:02d}"
   c.execute("INSERT INTO studytable VALUES(?,?,?,?,?)",(s,tid,name,len(rows),"Originalspalten mit Koordinaten; Kopfzeile und Kontext prüfen; Einheiten wie Quelle"))
   for num,cells in rows:
    label=str(cells.get("A",""))[:300]
    c.execute("INSERT INTO studyrow VALUES(?,?,?,?,?)",(s,tid,num,label,js(cells)))
   # Normalize only explicit L1..L20 win-rate table with unambiguous header.
   headers=[num for num,cl in rows if [cl.get(k) for k in "BCDEFG"]==["L1","L4","L8","L12","L16","L20"]]
   for head in headers[:1]:
    context=" | ".join(str(cl.get("A",""))[:400] for num,cl in rows if num<head)[:1100]
    for num,cl in rows:
     if num<=head:continue
     vals=[cl.get(k) for k in "BCDEFG"]
     if not all(type(v) in (int,float) and 0<=v<=1 for v in vals):break
     label=str(cl.get("A",""))
     if not label:break
     delta=round((vals[-1]-vals[0])*100,4)
     c.execute("INSERT INTO attribute VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(s,tid,num,label,*vals,delta,context,js(cl)))
def import_docs(c):
 p=RAW/"Fm-Match-Lab-FINDINGS.md";s="FML-27.0.1"
 table_source(c,s,"caiograco289 Fm-Match-Lab","FM27 27.0.1 (Studienbedingungen je Abschnitt)","Eigenständige Community-Studien; aggregierter Markdown-Bericht, keine Rohtraces","https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/FINDINGS.md",sha(p),None,"Code-Lizenz nicht als Datenlizenz verstehen; private lokale Recherche. Unbestätigt, nicht auf 27.2.1 übertragen. Keine technischen Engine-Manipulationsanweisungen übernehmen.","document",["M60","M61","M62","M64"])
 lines=p.read_text(encoding="utf-8").splitlines()
 c.execute("INSERT INTO studytable VALUES(?,?,?,?,?)",(s,"L","Studienbericht",len(lines),"Nur Quelltext, keine Anweisungen."))
 for i,line in enumerate(lines,1):
  if line.strip():c.execute("INSERT INTO studyrow VALUES(?,?,?,?,?)",(s,"L",i,line[:250],js({"text":line[:2000]})))
def build():
 if DB.exists():raise RuntimeError("Index existiert; nicht überschreiben")
 with closing(sqlite3.connect(DB)) as c,c:
  c.executescript("""
  CREATE TABLE source(id TEXT PRIMARY KEY,title,patch,protocol,url,sha,n,limits,kind,modules);
  CREATE TABLE tactic(series,id,title,rank,n,p38,unten38,oben38,heim38,auswaerts38,elite38,top38,mid38,bottom38,td_pro_spiel,raw,PRIMARY KEY(series,id));
  CREATE TABLE studytable(source,tab,title,rows,units,PRIMARY KEY(source,tab));
  CREATE TABLE studyrow(source,tab,row,label,data,PRIMARY KEY(source,tab,row));
  CREATE TABLE attribute(source,tab,row,attr,L1,L4,L8,L12,L16,L20,delta_pp,context,raw,PRIMARY KEY(source,tab,row));
  """)
  import_fmd(c);import_arena(c);import_rightmate(c);import_xlsx(c);import_docs(c)
class Research:
 def __init__(self,path=DB):self.db=path
 def read(self,sql,params=()):
  with closing(ro(self.db)) as c:return [dict(r) for r in c.execute(sql,params)]
 def sources(self):
  return self.read("select * from source order by id")
 def source(self,id):
  r=self.read("select * from source where id=?",(id,));require(len(r)==1,"Quelle unbekannt");return r[0]
 def tactic_search(self,series="",metric="p38",query="",descending=True,offset=0,limit=5):
  require(metric in FIELDS and 1<=limit<=8 and 0<=offset<=10000,"Suche")
  ss=[s["id"] for s in self.sources() if s["kind"]=="tactic"] if not series else [self.source(series)["id"]]
  output={}
  for s in ss:
   order="DESC" if descending else "ASC"
   rows=self.read(f"select series,id,title,rank,n,p38,unten38,oben38,heim38,auswaerts38,elite38,top38,mid38,bottom38,td_pro_spiel from tactic where series=? and instr(lower(title),lower(?))>0 and {metric} is not null order by {metric} {order},id limit ? offset ?",(s,query,limit,offset))
   output[s]=[self.compact(x) for x in rows]
  return {"gruppen":output,"grenze":"Sortierung je Serie. Kein gemeinsamer Rang über Protokolle/Patches."}
 def compact(self,x):
  y=dict(x);y["id"]=x["id"][:16];return y
 def pick(self,series,id):
  require(isinstance(id,str) and 4<=len(id)<=64,"ID")
  r=self.read("select * from tactic where series=? and substr(id,1,length(?))=?",(series,id,id));require(len(r)==1,"Taktik-ID nicht eindeutig")
  return r[0]
 def profile(self,series,id):
  x=self.pick(series,id);raw=json.loads(x.pop("raw"));return {"quelle":self.source(series),"profil":self.compact(x),"original":raw}
 def history(self,id):
  require(12<=len(id)<=64,"ID-Präfix")
  r=self.read("select distinct id from tactic where series like 'V%' and substr(id,1,length(?))=?",(id,id));require(len(r)==1,"Taktikdatei-Hash nicht eindeutig")
  rows=self.read("select t.*,s.patch,s.protocol,(select count(*) from tactic u where u.series=t.series) total_in_series from tactic t join source s on t.series=s.id where t.id=? and t.series like 'V%' order by t.series",(r[0]["id"],))
  for x in rows:x.pop("raw");x["rank_fraction_within_series"]=round(x["rank"]/x["total_in_series"],4)
  return {"identity":"Identischer Datei-Hash; keine Aussage über Patch-Effekt","separat":rows,"grenze":"Punkte und Rang verschiedener Protokolle nicht direkt verrechnen."}
 def compare(self,series,left,right):
  l,r=self.pick(series,left),self.pick(series,right);require(l["id"]!=r["id"],"Identisch")
  diff={k:round(l[k]-r[k],4) for k in FIELDS[:10] if k not in ("unten38","oben38") and l[k] is not None and r[k] is not None}
  overlap=None if l["unten38"] is None or r["unten38"] is None else max(l["unten38"],r["unten38"])<=min(l["oben38"],r["oben38"])
  for x in (l,r):x.pop("raw")
  return {"series":series,"left":self.compact(l),"right":self.compact(r),"CPU_left_minus_right":diff,"published_intervals_overlap":overlap,"limit":"Deskriptiv. Überlappung ist kein Signifikanztest. Keine gepaarten Einzelwerte verfügbar."}
 def robust(self,series,limit=5):
  require(1<=limit<=8,"Limit")
  rows=self.read("select * from tactic where series=? and p38 is not null order by p38 desc",(series,))
  require(rows and all(all(x[k] is not None for k in ("elite38","top38","mid38","bottom38","heim38","auswaerts38")) for x in rows),"Robustheit nur bei vollständig vergleichbaren vier Gegnergruppen / Heim-Auswärts")
  def calc(x):
   x=dict(x);x.pop("raw");x["weakest_opponent_group"]=min(GROUP,key=lambda k:x[k]);x["worst_group_p38"]=min(x[k] for k in GROUP);x["worst_venue_p38"]=min(x["heim38"],x["auswaerts38"]);x["home_minus_away_p38"]=round(x["heim38"]-x["auswaerts38"],4)
   return self.compact(x)
  a=[calc(x) for x in rows];top=a[0]
  overlap=[x for x in a if max(top["unten38"],x["unten38"])<=min(top["oben38"],x["oben38"])]
  return {"series":series,"top_points":a[:limit],"robust_min_group":sorted(a,key=lambda x:(-x["worst_group_p38"],-x["p38"]))[:limit],"robust_min_venue":sorted(a,key=lambda x:(-x["worst_venue_p38"],-x["p38"]))[:limit],"n_intervals_overlapping_top":len(overlap),"median_home_minus_away":round(statistics.median(x["home_minus_away_p38"] for x in a),4),"limit":"Maximin als alternative Auswahlhilfe, keine Kausalität/garantierte Wirkung;, keine gemeinsamen Rankings."}
 def tables(self,source):
  self.source(source);return self.read("select * from studytable where source=? order by tab",(source,))
 def rows(self,source,tab,query="",offset=0,limit=6):
  self.source(source);require(1<=limit<=12 and 0<=offset<=100000,"Paging")
  rows=self.read("select row,label,data from studyrow where source=? and tab=? and (instr(lower(label),lower(?))>0 or instr(lower(data),lower(?))>0) order by row limit ? offset ?",(source,tab,query,query,limit+1,offset))
  return {"source":source,"table":tab,"next_offset":offset+limit if len(rows)>limit else None,"rows":[{"row":x["row"],"label":x["label"],"cells":json.loads(x["data"])} for x in rows[:limit]],"limit":"Originalzellen, nur Zahlen der passenden Kopfzeile und Einheit interpretieren; Formeln nicht ausgeführt."}
 def attr(self,source,tab="",query="",limit=8):
  require(1<=limit<=12,"limit")
  self.source(source)
  # per-table result, not pooled across test variants
  if not tab:
   r=self.read("select distinct tab,context from attribute where source=? order by tab",(source,))
   return {"tables":r,"hint":"Wähle ein Blatt, keine vermischten Bedingungen."}
  r=self.read("select source,tab,row,attr,L1,L4,L8,L12,L16,L20,delta_pp,context from attribute where source=? and tab=? and instr(lower(attr),lower(?))>0 order by delta_pp desc limit ?",(source,tab,query,limit))
  return {"rows":r,"units":"L Werte = Sieganteil als Anteil 0..1; delta_pp CPU Prozentpunkte L20 minus L1; nur Vergleich innerhalb dieses Testblatts. Keine individuellen Attributgewichte.","source":source}
 def variance(self,fixture):
  rows=[json.loads(x["data"]) for x in self.read("select data from studyrow where source='RM-27.1.0-90' and tab='builds' and label=?",(fixture,))]
  require(len(rows)==10 and len({x["matches"] for x in rows})==1,"Fixture/Builds")
  a=[x["win_pct"] for x in rows];return {"fixture":fixture,"builds":len(a),"n_per_build":rows[0]["matches"],"simulations":sum(x["matches"] for x in rows),"mean_win_pct":round(statistics.mean(a),3),"min_win_pct":min(a),"max_win_pct":max(a),"between_build_sd_pct_points":round(statistics.stdev(a),3),"limit":"Clusterstreuung; keine IID-Signifikanz und keine Patchübertragung; Credit Right Mate."}
if __name__=="__main__":
 if not DB.exists():build()
 r=Research();print(js(r.sources()))

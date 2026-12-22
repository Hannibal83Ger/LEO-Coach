"""LEO Training Center: FM27 source projections and local drafts only."""
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from collections import Counter
import hashlib,json,zlib
HERE=Path(__file__).parent
LEGACY=Path(__file__).parent / "data" / "training.json"
CATEGORIES={"TacticalUnderstanding":"Taktische Vertrautheit","MatchPreparation":"Spielvorbereitung",
 "FootballingDevelopment":"Spielerentwicklung","PhysicalRecovery":"Kondition und Erholung",
 "ExtraCurricular":"Team und Verein","Fixed":"Kalender"}
DE={
0:"Passstil",1:"Spielaufbau",2:"Chancenerarbeitung",3:"Formation mit Ball",4:"Pressinglinie",5:"Pressingintensität",6:"Pressingfalle",7:"Formation ohne Ball",
100:"Pressing umgehen",101:"Ball nach vorne bringen",102:"Letztes Drittel",103:"Defensivblock",104:"Defensive Positionierung",105:"Defensives Anlaufen",
106:"Ecken",107:"Freistöße",108:"Elfmeter",200:"Individuelle Entwicklung",201:"Offensive Ballarbeit",202:"Defensive Ballarbeit",203:"Ballbesitztraining",
204:"Angriff ausgewogen",205:"Angriff geduldig",206:"Angriff direkt",207:"Flügelangriffe",208:"Verteidigung ausgewogen",209:"Aktiv verteidigen",210:"Passiv verteidigen",
211:"Breit verteidigen",212:"Offensive Laufmuster",213:"Defensive Laufmuster",214:"Chancen erarbeiten",215:"Chancen verwerten",216:"Ball sichern",217:"Bodenverteidigung",
218:"Luftverteidigung",219:"Umschalten absichern",220:"Umschaltpressing",221:"Umschalten nach vorne",222:"Torwart ausgewogen",223:"Schüsse parieren",224:"Bälle festhalten",
225:"Torwart Eins gegen Eins",226:"Torwartverteilung",227:"Standards hereinbringen",228:"Elfmetertechnik",300:"Frei",301:"Regeneration",302:"Leichte Kondition",
303:"Kondition",304:"Intensive Kondition",400:"Teamzusammenhalt",401:"Vereinsumfeld",402:"Reise",500:"Spiel"}
def load_library(path=LEGACY):
    obj=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    assert obj["meta"]["game"]=="FM27"
    return {r["code"]:{k:r[k] for k in ("name","category","code","kind","leo_use","max_per_week") if k in r}
            for r in obj["sessions"] if type(r.get("code")) is int}
LIB=load_library()
LOCKS={k for k,v in LIB.items() if v["kind"]!="normal"}
def now():return datetime.now(timezone.utc).isoformat(timespec="microseconds")
def canonical(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode()
def monday(day):return day-timedelta(days=day.weekday())
def strict_date(x):
    d=date.fromisoformat(x)
    if d.isoformat()!=x:raise ValueError("Datum muss als JJJJ-MM-TT angegeben werden.")
    return d
def slot(d,i):
    if type(i) is not int or not 0<=i<=2:raise ValueError("FM27 hat drei Kalenderslots pro Tag.")
    return (d.isoformat() if isinstance(d,date) else strict_date(d).isoformat(),i)
def index(s):return strict_date(s[0]).toordinal()*3+s[1]
def indexed(i):return date.fromordinal(i//3).isoformat(),i%3
def label(code):
    if code is None:return "Nicht belegt"
    if code not in LIB:return f"Unbekannter FM27-Code {code}"
    return DE.get(code,LIB[code]["name"])
def empty(origin="fm_save",note="Nicht eingelesen"):
    return {"source":origin,"state":"unavailable","note":note,"date":None,"build":None,"club":None,"club_id":None,"team_id":None,"slots":[],"locks":[],"weeks":{}}
def read_saved(path,expected_club=None):
    """Call only the established library's public FM27 readers. No process access."""
    import fmsave
    from fmsave._errors import FmsaveError
    fallback=empty()
    with fmsave.open(path) as fm:
        fallback.update(date=str(fm.info.game_date),build=str(fm.info.build))
        if not fallback["build"].startswith("27."):
            raise ValueError("Nur FM27-Spielstände werden im Trainingscenter verarbeitet.")
        cl=[r for r in fm.managed_clubs() if expected_club is None or r.club_uid==expected_club]
        if len(cl)!=1:return fallback|{"note":"Betreuter Verein nicht eindeutig"}
        club=cl[0];fallback.update(club=club.club_name,club_id=club.club_uid)
        teams=[(c,t) for c in fm.clubs() if c.uid==club.club_uid for t in c.teams if t.slot==0 and not t.is_affiliate and t.club_uid==c.uid]
        if len(teams)!=1:return fallback|{"note":"Erste Mannschaft nicht eindeutig"}
        uid=teams[0][1].team_id;fallback["team_id"]=uid
        try:
            fallback["locks"]=sorted({str(r.date) for r in fm.fixtures() if isinstance(r.date,date)
               and uid in (r.home_team_id,r.away_team_id)})
        except FmsaveError:pass
        try:found=[r for r in fm.training() if r.club_uid==club.club_uid and r.team_id==uid and r.team_slot==0]
        except FmsaveError as e:return fallback|{"note":"Trainingskalender dieses Saves nicht verifiziert: "+type(e).__name__}
        if len(found)!=1:return fallback|{"note":"Kein eindeutiger gespeicherter Trainingskalender"}
        cells,headers={},{}
        for week in found[0].weeks:
            if not isinstance(week.week_start,date) or week.week_start.weekday()!=0 or len(week.days)!=7:continue
            headers[week.week_start.isoformat()]=week.schedule_name
            for i,day in enumerate(week.days):
                if day.day!=week.week_start+timedelta(days=i) or len(day.sessions)!=3:continue
                for j,session in enumerate(day.sessions):
                    if type(session.raw) is int:
                        k=slot(day.day,j)
                        if k in cells and cells[k]!=session.raw:raise ValueError("Doppelter Trainingsslot mit Widerspruch")
                        cells[k]=session.raw
        return fallback|{"state":"available" if cells else "unavailable","note":"Gespeicherter Kalender; keine Abschluss- oder Ist-Aussage.",
                         "slots":[[d,i,code] for (d,i),code in sorted(cells.items())],"weeks":headers}
def read_menu(packet):
    f=empty("fm_menu")
    if not packet or packet.get("source")!="visible_fm_menu" or packet.get("mode")!="outside_3d":return f
    tr=(packet.get("observations") or {}).get("Training")
    if not tr:return f
    f.update(club=packet.get("club"),date=packet.get("game_date"))
    data=[]
    for key,v in tr.get("values",{}).items():
        if not key.startswith("slot:"):continue
        parts=key.split(":")
        if len(parts)!=3 or parts[-1] not in ("1","2","3") or type(v) is not int:continue
        d,i=slot(parts[1],int(parts[2])-1);data.append([d,i,v])
    return f|{"slots":data,"state":"observed" if data else "unavailable",
              "note":"Bestätigte Menübeobachtung; derzeit keine automatische Game-Pass-Menüerfassung."}
class Plan:
    def __init__(self,src=None,draft=()):
        self.source=src or empty();self.base={(x,i):v for x,i,v in self.source["slots"]}
        self.locks=set(self.source["locks"]);self.draft={(x,i):v for x,i,v in draft}
        self.past=[];self.future=[]
    def available(self,k):
        return k[0] not in self.locks and self.base.get(k) not in LOCKS and self.base.get(k,0) in (None,*LIB)
    def get(self,k):return self.draft[k] if k in self.draft else self.base.get(k)
    def commit(self,change):
        for k,v in change.items():
            slot(*k)
            if not self.available(k):raise ValueError("Spieltag, Reise oder nicht eindeutig behandelbarer Slot.")
            if v is not None and (v not in LIB or v in LOCKS):raise ValueError("Diese Einheit ist nicht im lokalen Entwurf setzbar.")
        new=self.draft|change
        new={k:v for k,v in new.items() if v!=self.base.get(k)}
        if new==self.draft:return
        self.past.append(self.draft);self.past=self.past[-60:];self.future.clear();self.draft=new
    def move(self,items,target,*,copy=False):
        items=sorted(set(items),key=index)
        if not items:return
        if any(self.get(x) is None for x in items):raise ValueError("Nicht belegte Einheit kann nicht verschoben werden.")
        shift=index(target)-index(items[0])
        if not shift:return
        targets=[indexed(index(x)+shift) for x in items]
        if not copy and len(items)==1 and self.get(target) is not None:
            self.commit({items[0]:self.get(target),target:self.get(items[0])});return
        if any(self.get(x) is not None and (copy or x not in items) for x in targets):
            raise ValueError("Mindestens ein Ziel ist belegt; Verschieben abgebrochen.")
        patch={} if copy else {x:None for x in items}
        patch.update({y:self.get(x) for x,y in zip(items,targets)});self.commit(patch)
    def apply_block(self,target,values):
        self.commit({indexed(index(target)+off):v for off,v in values})
    def subtract(self,keys):self.commit({k:None for k in keys})
    def block(self,anchor,days):
        return [(i,self.get(indexed(index(anchor)+i))) for i in range(3*days)
                if self.available(indexed(index(anchor)+i)) and self.get(indexed(index(anchor)+i)) in LIB and self.get(indexed(index(anchor)+i)) not in LOCKS]
    def undo(self):
        if self.past:self.future.append(self.draft);self.draft=self.past.pop()
    def redo(self):
        if self.future:self.past.append(self.draft);self.draft=self.future.pop()
    def dump(self):return [[d,i,v] for (d,i),v in sorted(self.draft.items())]
def schema(db):
    db.execute("""create table if not exists leo_training_v1 (
       scope text,kind text,digest text,created text not null,payload blob not null,primary key(scope,kind,digest)
    ) without rowid""")
def store(db,scope,kind,payload):
    raw=canonical(payload);digest=hashlib.sha256(raw).hexdigest()
    with db:
        schema(db)
        db.execute("insert or ignore into leo_training_v1 values (?,?,?,?,?)",(scope,kind,digest,now(),zlib.compress(raw,6)))
    return digest
def recent(db,scope,kind,n=1):
    schema(db)
    return [json.loads(zlib.decompress(r[0])) for r in db.execute(
        "select payload from leo_training_v1 where scope=? and kind=? order by created desc,digest desc limit ?",(scope,kind,n))]
def scope(path,key=None):
    return hashlib.sha256(canonical([str(Path(path).resolve()).casefold() if path else 'LEO lokal',key])).hexdigest()



"""FM27-only development suggestions and team calendar snapshots. No live edits."""
from datetime import date,timedelta
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import os,hashlib
import training_center as m
PACK=Path(__file__).parent / "data" / "fm27-training-schedules.zip"
FORUM="https://sortitoutsi.net/content/78226/optimal-training-schedules?page=4"
RESEARCH="https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/24-familiarity-areas.md"
OFFICIAL="https://www.footballmanager.com/fm27/features/fm27-training-and-tactical-effectiveness"
TEMPLATE_SOURCE="https://github.com/jamiebolden/fm-scoring/releases/tag/schedules-v1"
def read_teams(path,expected_club=None):
    """Reuse the public parser; team IDs are exact, reserve/youth labels need separate evidence."""
    import fmsave
    from fmsave._errors import FmsaveError
    with fmsave.open(path) as fm:
        day=fm.info.game_date;build=str(fm.info.build)
        if not build.startswith("27."):raise ValueError("Nur bestätigte FM27-Quellen.")
        managed=[x for x in fm.managed_clubs() if expected_club is None or x.club_uid==expected_club]
        if len(managed)!=1:raise ValueError("Betreuter Verein nicht eindeutig.")
        cl=managed[0];club=next((x for x in fm.clubs() if x.uid==cl.club_uid),None)
        if club is None:raise ValueError("Kein eindeutig passender Clubdatensatz.")
        teams={t.team_id:(m.empty()|{"club":cl.club_name,"club_id":cl.club_uid,"date":str(day),"build":build,
                     "team_id":t.team_id,"team_slot":t.slot,"affiliate":t.is_affiliate,"team_name":"Erste Mannschaft" if t.slot==0 else f"{'Partnerteam' if t.is_affiliate else 'Mannschaftslot'} {t.slot} · Team {t.team_id}",
                     "locks":[],"fixtures_verified":False,"players":[]})
               for t in club.teams if t.is_affiliate or t.club_uid==cl.club_uid}
        if not teams:raise ValueError("Keine Mannschaften zugeordnet.")
        try:
            fixtures=list(fm.fixtures())
            locks={k:set() for k in teams}
            for f in fixtures:
                if isinstance(f.date,date):
                    for k in (f.home_team_id,f.away_team_id):
                        if k in locks:locks[k].add(str(f.date))
            for k,v in teams.items():v.update(locks=sorted(locks[k]),fixtures_verified=bool(locks[k]),fixtures_until=max(locks[k],default=None))
        except FmsaveError:pass
        try:rows=list(fm.training())
        except FmsaveError as exc:
            rows=()
            for v in teams.values():v["note"]="Gespeicherter Kalender nicht verifiziert: "+type(exc).__name__
        for r in rows:
            if r.club_uid!=cl.club_uid or r.team_id not in teams:continue
            entries={};headers={}
            for w in r.weeks:
                if not isinstance(w.week_start,date) or w.week_start.weekday()!=0 or len(w.days)!=7:continue
                headers[str(w.week_start)]=w.schedule_name
                for i,s in enumerate(w.days):
                    if s.day!=w.week_start+timedelta(days=i) or len(s.sessions)!=3:continue
                    for j,v in enumerate(s.sessions):
                        if type(v.raw) is int:
                            key=m.slot(s.day,j)
                            if key in entries and entries[key]!=v.raw:raise ValueError("Mehrdeutige belegte Trainingseinheit.")
                            entries[key]=v.raw
            if entries:teams[r.team_id].update(state="available",note="Gespeicherter Teamkalender; nicht als absolviertes Training gewertet.",
                slots=[[d,i,code] for (d,i),code in sorted(entries.items())],weeks=headers)
        fields=("first_touch","passing","decisions","off_the_ball","finishing","tackling","positioning","anticipation",
                "acceleration","stamina","natural_fitness","reflexes","handling","kicking")
        try:
            for p in fm.players():
                if p.team_id not in teams or p.club_uid!=cl.club_uid or not p.name or not p.uid:continue
                a={k:getattr(p.attributes,k,None) for k in fields}
                a={k:v for k,v in a.items() if type(v) is int and 1<=v<=20}
                teams[p.team_id]["players"].append({"uid":p.uid,"name":p.name,"age":p.age,
                    "attributes":a,"individual_intensity":p.individual_training_intensity})
        except FmsaveError:pass
    return teams
AREAS={
 "Ballannahme und Passspiel":("first_touch","passing","decisions"),
 "Bewegung und Abschluss":("off_the_ball","finishing","anticipation"),
 "Defensives Timing":("positioning","anticipation","tackling")
}
def personal(p):
    attrs=p.get("attributes") or {};intensity=p.get("individual_intensity")
    if len(attrs)<4:return {"focus":None,"rationale":"Zu wenig bestätigte Attribute; keinen automatischen Schwerpunkt setzen.","intensity":intensity}
    if attrs.get("handling",0)>=7 and attrs.get("reflexes",0)>=7:
        goals={"Torwarttechnik":("handling","reflexes"),"Torwartverteilung":("kicking","decisions")}
    else:goals=AREAS
    ranked=[]
    for name,keys in goals.items():
        vals={k:attrs[k] for k in keys if k in attrs}
        if len(vals)>=2:ranked.append((sum(vals.values())/len(vals),name,vals))
    if not ranked:return {"focus":None,"rationale":"Keine Vergleichsgruppe ausreichend belegt.","intensity":intensity}
    score,focus,vals=min(ranked)
    return {"focus":focus,"rationale":"Niedrigste belegte Gruppe im eigenen Profil. Nur als Prüfhinweis; Positionsanforderung, Spielminuten, Fitness und Verletzungen separat prüfen.",
            "attributes":vals,"intensity":intensity}
def recommend_week(src,monday,focus="Entwicklung",youth=False):
    if not src.get("fixtures_verified"):return [],"Spieltermine nicht eindeutig belegt. Kein automatischer Wochenentwurf."
    stop=monday+timedelta(days=7)
    if src.get("fixtures_until") and m.strict_date(src["fixtures_until"])<stop-timedelta(days=1):return [],"Diese Woche reicht über die belegten Spieltermine hinaus."
    matches={m.strict_date(d) for d in src.get("locks",())}
    protected={(m.strict_date(d),i) for d,i,c in src.get("slots",()) if c in m.LOCKS or c not in m.LIB}
    n=sum(monday<=d<stop for d in matches)
    out=[];due=[];recovery=0;deferred=0
    start=monday-timedelta(days=14)
    for offset in range(21):
        day=start+timedelta(days=offset)
        if day in matches:
            due.extend((day,day))
            continue
        planned=False
        for slotnum in range(3):
            if (day,slotnum) in protected:continue
            if due:
                match_day=due.pop(0)
                if monday<=day<stop:
                    out.append(((day-monday).days*3+slotnum,301));recovery+=1
                    if day>match_day+timedelta(days=1):deferred+=1
                planned=True
                continue
            if not monday<=day<stop or planned:continue
            i=(day-monday).days
            if day+timedelta(days=1) in matches:code=100 if focus=="Umschaltspiel" else 3
            elif focus=="Taktische Vertrautheit":code=(3,6,0,1)[i%4]
            elif focus=="Ball sichern":code=(203,216)[i%2]
            elif focus=="Defensivblock":code=(103,104)[i%2]
            elif focus=="Umschaltspiel":code=(219,220,221)[i%3]
            elif youth:code=(200,201,202,203)[i%4]
            else:code=(203,214,217,3)[i%4]
            if n>=2 and code not in (100,3) and i not in (1,4):code=300
            out.append((i*3+slotnum,code));planned=True
    reasons=f"{n} bestätigte Spieltage · {recovery} Regenerationseinheiten in dieser Woche"
    if deferred:reasons+=f" · {deferred} wegen Sperren später eingeplant"
    if due:reasons+=f" · noch {len(due)} am Wochenende fällig (nächste freie Slots)"
    return out,reasons+". Lokaler Vorschlag, keine Wachstums- oder Belastungsgarantie."
def automatic_focus(fixture_doc,team_id):
    """Use only the current team's saved reports. Heuristic prompts, not diagnoses."""
    rows=[g for g in (fixture_doc or {}).get("games",[]) if g.get("team_id")==team_id and g.get("own") and g.get("other")][:3]
    if len(rows)<3:return "Entwicklung","Keine drei vergleichbaren Teamberichte. Kein erfundener Schwerpunkt."
    def safe(side,k):return [r[side].get(k) for r in rows]
    completed,attempts=safe("own","passes_completed"),safe("own","passes_attempted")
    if all(type(x) is int for x in completed+attempts) and sum(attempts)>=150:
        ratio=sum(completed)/sum(attempts)
        if ratio<.75:return "Ball sichern",f"LEO-Prüfschwelle: {ratio:.0%} Passquote über drei Berichte. Gegnertyp und Fehlerzonen im Data Center prüfen."
    own,other=safe("own","expected_goals"),safe("other","expected_goals")
    if all(type(v) in (float,int) for v in own+other) and sum(other)-sum(own)>=1:
        return "Defensivblock",f"Über drei Berichte {sum(other):.1f} gegnerische vs. {sum(own):.1f} eigene xG. Trainingsidee, keine Ursachenfeststellung."
    return "Entwicklung","Keine klare Auffälligkeit nach den lokalen Prüfschwellen. Kein taktischer Mangel behauptet."
def templates():
    if not PACK.is_file():return []
    with ZipFile(PACK) as z:
        return sorted(i.filename for i in z.infolist() if i.file_size<=2_000_000 and i.filename.lower().endswith(".fmf"))
def stage_original(entry,directory):
    """Copy an existing community FM27 template unchanged. Do not decode native archives."""
    if entry not in templates():raise ValueError("Nur eine bekannte Originalvorlage auswählen.")
    name=Path(entry).name
    if not name or Path(name).suffix.casefold()!=".fmf" or any(c in name for c in '\\/:*?"<>|'):raise ValueError("Ungültiger Vorlagenname.")
    root=Path(directory).resolve(strict=True)
    if root.name.casefold()!="football manager 27":raise ValueError("Bitte den lokalen FM27-Benutzerordner wählen.")
    folder=root/'schedules';folder.mkdir(exist_ok=True)
    if folder.resolve().parent!=root:raise ValueError("Der Trainingsordner liegt außerhalb des FM27-Ordners.")
    path=folder/name
    with ZipFile(PACK) as z:data=z.read(entry)
    if not data or len(data)>2_000_000:raise ValueError("Ungültige Vorlagengröße.")
    if path.exists():
        if path.is_file() and path.read_bytes()==data:return path,False
        raise FileExistsError("Gleichnamige FM-Vorlage bleibt unverändert.")
    try:
        with path.open('xb') as f:f.write(data)
    except FileExistsError:raise
    return path,True


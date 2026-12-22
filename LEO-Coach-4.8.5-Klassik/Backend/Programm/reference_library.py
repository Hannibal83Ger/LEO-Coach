"""Small offline reference catalogue. Native templates are immutable opaque files."""
from pathlib import Path
import hashlib,sqlite3
from datetime import datetime,timezone
CATEGORIES=("Taktik","Training","Standards")
EXT={".fmf",".tac",".json",".txt",".md"}
MAX=6*1024*1024
def migrate(db):
    db.execute("""create table if not exists leo_reference_blob_v1 (
       id text primary key, bytes blob not null, size integer not null
    ) without rowid""")
    db.execute("""create table if not exists leo_reference_item_v1 (
       edition integer, category text, title text, origin text, source text, status text,
       blob_id text, added text, note text, primary key(edition,category,title,origin,blob_id)
    ) without rowid""")
    db.execute("create index if not exists leo_reference_query_v1 on leo_reference_item_v1(edition,category,title)")
def put(db,edition,category,title,origin,source,note="",content=None):
    if edition not in (26,27) or category not in CATEGORIES:raise ValueError("FM26 oder FM27 und eine Kategorie wählen.")
    if origin not in ("LEO-Entwurf","lokale Originaldatei","öffentliche Quelle","Originalvorlage"):raise ValueError("Ungeklärte Herkunft.")
    if any(not isinstance(value,str) or len(value)>limit for value,limit in ((title,160),(source,480),(note,1000))) or not title.strip() or not source.strip():raise ValueError("Titel und Herkunft belegen.")
    if content is not None and (not isinstance(content,bytes) or not 1<=len(content)<=MAX):raise ValueError("Vorlage ist zu groß oder leer.")
    h=hashlib.sha256(content).hexdigest() if content is not None else "-"
    status="Opaque Originaldatei" if content is not None and Path(title).suffix.lower() in (".fmf",".tac") else "Referenz, keine aktuelle Menübeobachtung"
    with db:
        migrate(db)
        if content is not None:db.execute("insert or ignore into leo_reference_blob_v1 values (?,?,?)",(h,content,len(content)))
        return db.execute("insert or ignore into leo_reference_item_v1 values (?,?,?,?,?,?,?,?,?)",(
            edition,category,title.strip(),origin,source,status,h,datetime.now(timezone.utc).isoformat(),note)).rowcount
def file(db,edition,category,path):
    p=Path(path).resolve(strict=True)
    if p.suffix.lower() not in EXT or not p.is_file() or p.stat().st_size>MAX:
        raise ValueError("Nur eine kleine, unterstützte Originaldatei wählen.")
    payload=p.read_bytes()
    return put(db,edition,category,p.name[:160],"lokale Originaldatei","Manuell bestätigte FM-Ausgabe","Keine Interpretation des nativen Inhalts.",payload)
def entries(db,edition,category,query=""):
    migrate(db)
    return list(db.execute("""select edition,category,title,origin,source,status,blob_id,note from leo_reference_item_v1
        where edition=? and category=? and instr(lower(title||' '||note),lower(?))>0 order by lower(title) limit 500""",(edition,category,query[:120])))
def save_as(db,row,path):
    if row[6]=="-":raise ValueError("Dieser Eintrag ist ein Quellenhinweis, keine Originaldatei.")
    h,=row[6:7]
    blob=db.execute("select bytes,size from leo_reference_blob_v1 where id=?",(h,)).fetchone()
    if not blob or len(blob[0])!=blob[1] or hashlib.sha256(blob[0]).hexdigest()!=h:raise ValueError("Vorlage konnte nicht validiert werden.")
    p=Path(path)
    if p.suffix.lower()!=Path(row[2]).suffix.lower():raise ValueError("Die Original-Dateiendung muss erhalten bleiben.")
    with p.open("xb") as f:f.write(blob[0])
    return p
def seed(db):
    import training_teams
    from zipfile import ZipFile
    count=0
    if training_teams.PACK.is_file():
        with ZipFile(training_teams.PACK) as z:
            for n in training_teams.templates():
                count+=put(db,27,"Training",Path(n).name,"Originalvorlage",training_teams.TEMPLATE_SOURCE,
                           "Bereits vorhandene FM27-Originalvorlage. Abdeckung des aktuellen Builds nicht garantiert.",z.read(n))
    refs=(
       (27,"Training","Sports Interactive: Training und Tactical Effectiveness","https://www.footballmanager.com/fm27/features/fm27-training-and-tactical-effectiveness","FM27-Funktionsbeschreibung; keine Messung von Attributwachstum."),
       (27,"Training","FM Match Lab: acht Vertrautheitsbereiche","https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/24-familiarity-areas.md","Korrigierte Zuordnung vom 7. Dezember. Interne Skalen sind keine UI-Prozente."),
       (27,"Standards","Defensive Hybrid-Ecke · 27.1.0 Test","https://www.patreon.com/DeliciousStory/posts/fm27-set-pieces-176815618","4 Raum / 4 Duell / 1 Kante / 1 Auslass: Community-Benchmark, kein Nachweis auf Fortuna oder 27.2.1."),
       (27,"Standards","Fernpfostenecke · Fallstudie","https://fmrensie.com/set-pieces/fm27-far-post-corner-kick-routine-supported-by-data-and-feelings/","Community-Muster aus einer Karriere. Versuchszahlen und Version beim Vergleich beachten."),
       (26,"Standards","Eckball-Ideen in FM26","https://community.sports-interactive.com/forums/topic/594516-corners-on-fm-26/","Historischer Forumstest. Nicht als FM27-Effekt übernommen."),
       (27,"Taktik","Sports Interactive: Tactical Effectiveness","https://www.footballmanager.com/the-dugout/tactical-effectiveness-understanding-fm27s-key-new-feature","Fähigkeit und Positionspassung getrennt vom Verständnis betrachten."),
    )
    for e,k,t,u,n in refs:count+=put(db,e,k,t,"öffentliche Quelle",u,n)
    return count

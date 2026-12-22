"""Career-scoped fixed snapshots and reproducible time windows."""
from datetime import date
import hashlib,json

RANGES={"Einzelspiel":1,"Letzte 3 Spiele":3,"Letzte 5 Spiele":5,"Letzte 10 Spiele":10,"Letzte 10 mit Berichten":10,"Letzte 15 Spiele":15,"Letzte 20 Spiele":20,
        "Alle im Save":None,"Eigener Zeitraum":None}
SCHEMA="""create table if not exists leo_analysis_history(
  career text,src text,game_date text,build text,rev int,doc text,
  primary key(career,src,rev)
)"""

def identity(db,src,club_uid):
    if not src or not club_uid:return None
    r=db.execute("select stats from sources where id=?",(src,)).fetchone()
    info=json.loads(r[0]) if r else {}
    p=info.get("loc")
    if not isinstance(p,str) or not p:return None
    # Stable across re-saves of the same tracked path and club; no path exposed via model.
    return hashlib.sha256(f"{p.casefold()}\0{club_uid}".encode()).hexdigest()

EVENT_SCHEMA = """create table if not exists leo_saved_scenes(
    career text, rev int, build text, fixture text, fingerprint text, source text,
    saved_day text, payload blob, conflict int default 0,
    primary key(career,rev,build,fixture,fingerprint))"""
EVENT_KEYS = ("retained_events","retained_crosses","event_paths","event_players","half_pitch")


def archive_scenes(db, career, src, rev, doc):
    """Restore only same-career fixtures with identical score, reports and roster history."""
    import zlib
    db.execute(EVENT_SCHEMA)
    for game in doc.get("games",()):
        if not game.get("club_unique_id") or not game.get("own") or not game.get("other"):
            continue
        # Position/starting labels are additive UI metadata; they must never
        # invalidate the previously verified raw event stream by themselves.
        added={"match_position","match_position_raw","match_starter"}
        history=[{k:v for k,v in p.items() if k not in added} for p in game["players"]]
        evidence = [game["club_unique_id"],game["team_id"],game["own_side"],game["gf"],game["ga"],
                    game["own"],game["other"],sorted(history,key=lambda p:(p["side"],p["id"]))]
        digest = hashlib.sha256(json.dumps(evidence,sort_keys=True,allow_nan=False).encode()).hexdigest()
        key = (career,rev,doc["build"],json.dumps(game["key"]),digest)
        if game.get("retained_events") and not game.get("scene_source"):
            data = {k:game[k] for k in EVENT_KEYS if k in game}
            payload = zlib.compress(json.dumps(data,sort_keys=True,allow_nan=False).encode())
            db.execute("""insert into leo_saved_scenes values (?,?,?,?,?,?,?,?,0)
                on conflict(career,rev,build,fixture,fingerprint) do update set conflict=1
                where payload != excluded.payload""",(*key,src,doc["date"],payload))
        elif not game.get("retained_events") and not game.get("inexact_time") and game.get("team_slot")==0:
            row = db.execute("""select source,payload from leo_saved_scenes where career=? and rev=?
                and build=? and fixture=? and fingerprint=? and saved_day<=? and conflict=0""",
                (*key,doc["date"])).fetchone()
            if row is None and rev==7:
                row = db.execute("""select source,payload from leo_saved_scenes where career=? and rev=6
                    and build=? and fixture=? and fingerprint=? and saved_day<=? and conflict=0
                    and not exists(select 1 from leo_saved_scenes where career=? and rev=7
                                  and build=? and fixture=? and fingerprint=?)""",
                    (key[0],*key[2:],doc["date"],key[0],*key[2:])).fetchone()
            if row:
                game.update(json.loads(zlib.decompress(row[1])))
                game["scene_source"] = row[0]


def store(db,career,src,rev,doc):
    if not career or not doc:return
    with db:
        db.execute(SCHEMA)
        archive_scenes(db,career,src,rev,doc)
        db.execute("insert or ignore into leo_analysis_history values (?,?,?,?,?,?)",
                   (career,src,doc["date"],doc["build"],rev,json.dumps(doc,ensure_ascii=False,allow_nan=False)))

def index(db,career):
    if not career:return []
    db.execute(SCHEMA)
    return list(db.execute("""select a.src,a.game_date,a.build,a.rev from leo_analysis_history a
         where a.career=? and a.rev=(select max(b.rev) from leo_analysis_history b
                                    where b.career=a.career and b.src=a.src)
         order by a.game_date desc, a.rowid desc limit 200""",(career,)))

def get(db,career,src,rev):
    if not career:return None
    row=db.execute("select doc from leo_analysis_history where career=? and src=? and rev=?",(career,src,rev)).fetchone()
    return json.loads(row[0]) if row else None

def apply(games,mode,*,club_match=None,lower="",upper="",competition=""):
    if mode not in RANGES:raise ValueError("Unbekannter Auswertungszeitraum.")
    rows=sorted((g for g in games if g.get("date") and (not competition or g.get("competition")==competition)),
                key=lambda g:(g["date"],str(g.get("key",""))),reverse=True)
    if mode=="Letzte 10 mit Berichten":
        rows=[g for g in rows if g.get("own") or g.get("other")]
    if mode=="Einzelspiel":
        return [g for g in rows if g.get("key")==club_match][:1] if club_match else rows[:1]
    if mode=="Eigener Zeitraum":
        try:
            lo=date.fromisoformat(lower).isoformat();hi=date.fromisoformat(upper).isoformat()
        except ValueError as exc:raise ValueError("Von und bis bitte als JJJJ-MM-TT eingeben.") from exc
        if lo>hi:raise ValueError("Das Startdatum liegt nach dem Enddatum.")
        return [g for g in rows if lo<=g["date"]<=hi]
    return rows[:RANGES[mode]]

def earlier(selected,games):
    """Previous nonoverlapping same-competition fixture window, not a causal control."""
    if not selected:return []
    competitions={g["competition"] for g in selected}
    lo=min(g["date"] for g in selected)
    return sorted((g for g in games if g["date"]<lo and g["competition"] in competitions),
                  key=lambda g:(g["date"],str(g.get("key",""))),reverse=True)[:len(selected)]

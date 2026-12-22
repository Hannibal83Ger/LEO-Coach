"""Versioned, opt-in save snapshots. Never write to the source .fm."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import json, sqlite3
from save_source import plain
from tactics_compat_03 import install, phase_checks

SCHEMA = 1

def signature(path):
    stat = Path(path).stat()
    return [stat.st_size, stat.st_mtime_ns]

def key(path):
    import os
    from shadow_save4 import original
    return os.path.normcase(str(original(path)))

def club_key(club):
    return " ".join(club.casefold().split()).removesuffix(" 1895") if isinstance(club,str) else club

def connect(root):
    db = sqlite3.connect(Path(root) / "fm-save-snapshots.sqlite3")
    db.execute("""CREATE TABLE IF NOT EXISTS snapshots(
      id INTEGER PRIMARY KEY, career TEXT NOT NULL, club INTEGER NOT NULL,
      schema INTEGER NOT NULL, captured TEXT NOT NULL, payload TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS snapshot_key ON snapshots(career,club,schema,id)")
    return db

def latest(root, career, club):
    path = Path(root) / "fm-save-snapshots.sqlite3"
    if not path.is_file(): return None
    with closing(connect(root)) as db:
        row = db.execute("SELECT payload FROM snapshots WHERE career=? AND club=? AND schema=? ORDER BY id DESC LIMIT 1",
                         (key(career), club_key(club), SCHEMA)).fetchone()
        return json.loads(row[0]) if row else None

def accept(root, career, club, path, *, reader=None):
    """Call only after an affirmative UI action; transaction leaves old snapshot intact on failure."""
    path = Path(path).resolve(strict=True)
    if path.suffix.casefold() != ".fm" or not path.is_file():
        raise ValueError("Keine lokale .fm-Datei.")
    before = signature(path)
    doc = (reader or read)(path, club)
    if signature(path) != before:
        raise ValueError("Die Save-Datei wurde beim Lesen verändert. Der alte Stand bleibt erhalten.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    doc["source"].update(file=str(path), signature=before, captured_at=now,
                         saved_at=datetime.fromtimestamp(before[1]/1e9, timezone.utc).isoformat(timespec="seconds"))
    with closing(connect(root)) as db, db:
        last = db.execute("SELECT payload FROM snapshots WHERE career=? AND club=? AND schema=? ORDER BY id DESC LIMIT 1",
                          (key(career),club_key(club),SCHEMA)).fetchone()
        if last:
            src = json.loads(last[0])["source"]
            if Path(src["file"]).resolve() == path and src["signature"] == before:
                return json.loads(last[0])
        db.execute("INSERT INTO snapshots(career,club,schema,captured,payload) VALUES(?,?,?,?,?)",
                   (key(career),club_key(club),SCHEMA,now,json.dumps(doc,ensure_ascii=False,allow_nan=False)))
    return doc

def read(path, club):
    import fmsave
    from snapshot_translate import translate
    with fmsave.open(path) as fm, install(fmsave):
        if not str(fm.info.build).startswith("27."):
            raise ValueError("Dieser Adapter liest nur FM27.")
        managers=list(fm.managed_clubs())
        if isinstance(club,str):
            normalize=lambda x: " ".join(x.casefold().split()).removesuffix(" 1895")
            matches={x.club_uid for x in managers if x.club_name and normalize(x.club_name)==normalize(club)}
            if len(matches)!=1: raise ValueError("Verein im Save nicht eindeutig erkannt.")
            club=next(iter(matches))
        owned = {x.club_uid for x in managers}
        if club not in owned: raise ValueError("Spielstand gehört nicht zum gewählten Verein.")
        def senior(rows):
            return [r for r in rows if r.club_uid == club and r.team_slot == 0]
        picks = senior(fm.selections())
        teams = {r.team_id for r in picks}
        if len(teams) != 1: raise ValueError("Erste Mannschaft nicht eindeutig erkannt.")
        team = next(iter(teams))
        starters = [plain(r) for r in picks if not r.substitute]
        bench = [plain(r) for r in picks if r.substitute]
        if not starters or len({r["slot"] for r in starters}) != len(starters):
            raise ValueError("Gespeicherte Startelf fehlt oder enthält doppelte Slots.")
        tactics = []
        for t in senior(fm.tactics()):
            if t.team_id != team: continue
            raw=plain(t)
            raw["leo_phase_coverage"] = phase_checks(t.slots)
            tactics.append(translate(raw,[]))
        if not tactics: raise ValueError("Keine gespeicherten Taktiken für diese Mannschaft gefunden.")
        try:
            standards = [plain(r) for r in fm.set_pieces() if r.club_uid == club and r.team_id == team]
            standard_error = None
        except (ValueError,RuntimeError,AttributeError,KeyError) as e:
            standards, standard_error = [], str(e)
        return {"source":{"game_date":str(fm.info.game_date or ""), "build":str(fm.info.build),
                          "reader":fmsave.__version__, "adapter":"0.3"},
                "team":{"club_uid":club,"team_id":team},
                "stored_selection":{"starters":starters,"substitutes":bench,"scope":"team_only"},
                "active_tactic":{"state":"not_evidenced"}, "tactics":tactics,
                "standards":standards,"standards_error":standard_error}

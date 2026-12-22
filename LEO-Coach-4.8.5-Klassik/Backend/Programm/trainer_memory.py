"""Career-scoped decisions and experiments; only explicit UI writes."""
from contextlib import closing
from datetime import date, datetime, timezone
import json
import math
import sqlite3

from leo_memory import scope_key

KINDS = ("Trainerpräferenz", "Taktische Entscheidung", "Transferstrategie", "Beobachtung",
         "Experiment", "Empfehlung", "Ergebnis")
STATES = ("Offen", "Bestätigt", "Ausgewertet")
METRICS = {"goals": "Tore/Spiel", "against": "Gegentore/Spiel",
           "xg": "xG/Spiel", "xga": "xGA/Spiel", "shots": "Schüsse/Spiel"}
SCHEMA = """create table if not exists trainer_entries (
    id integer primary key, scope text not null, kind text not null,
    status text not null, day text, revision text, stamp text not null, payload text not null
)"""


def _path(folder):
    return folder / "Trainerwissen.sqlite"


def _day(value):
    return date.fromisoformat(value).isoformat()


def _metric(row, metric):
    if metric in ("goals", "against"):
        value = row.get("ga" if metric == "against" else "gf")
    else:
        side = row.get("other" if metric == "xga" else "own") or {}
        value = side.get("shots" if metric == "shots" else "expected_goals")
    return value if type(value) in (float, int) and math.isfinite(value) and value >= 0 else None


def sample(games, day, competition, metric, size, *, after=False):
    """First eligible completed games after decision, or most recent before/on it."""
    from data_center_api import fixture_ref
    if not competition or not day or metric not in METRICS or not 1 <= size <= 10:
        return [], None
    filter_day = (lambda d: d > day) if after else (lambda d: d <= day)
    selected = {}
    for g in games:
        score = (g.get("gf"), g.get("ga"))
        if (g.get("competition") != competition or not g.get("date") or not filter_day(g["date"])
                or any(type(v) is not int or v < 0 for v in score)):
            continue
        selected.setdefault(fixture_ref(g), g)
    ranked = sorted(selected.items(), key=lambda p: (p[1]["date"], p[0]), reverse=not after)[:size]
    rows = [{"partie": ref, "datum": game["date"], "wert": _metric(game, metric)} for ref, game in ranked]
    vals = [r["wert"] for r in rows if r["wert"] is not None]
    return rows, round(sum(vals) / size, 4) if len(vals) == size else None


def add(folder, scope, kind, status, title, *, detail="", day=None, revision=None,
        tactic="", change="", goal="", metric=None, competition=None, size=5, games=()):
    key = scope_key(scope)
    if folder is None or not key:
        raise ValueError("Zuerst einen eindeutig betreuten Verein laden.")
    if kind not in KINDS or status not in STATES:
        raise ValueError("Kategorie oder Status unbekannt.")
    if status == "Ausgewertet" and kind != "Ergebnis":
        raise ValueError("Für eine bestätigte Auswertung die Kategorie Ergebnis wählen.")
    if kind == "Empfehlung" and status != "Offen":
        raise ValueError("Eine Empfehlung ist keine beschlossene Änderung.")
    fields = {"titel": title, "detail": detail, "ausgangstaktik": tactic, "änderung": change, "ziel": goal}
    if not title.strip() or any(len(v.strip()) > (1000 if k == "detail" else 400) for k, v in fields.items()):
        raise ValueError("Bitte einen Titel und kurze Beschreibungen eingeben.")
    payload = {k: v.strip() for k, v in fields.items() if v.strip()}
    if day:
        day = _day(day)
    if kind == "Experiment":
        if not (tactic.strip() and change.strip() and goal.strip() and day and metric in METRICS and 1 <= size <= 10):
            raise ValueError("Ein Experiment braucht FM-Datum, Ausgangstaktik, Änderung, Ziel und Messgröße.")
        if status == "Bestätigt" and not competition:
            raise ValueError("Für einen bestätigten Versuch den Wettbewerb wählen.")
        refs, base = sample(games, day, competition, metric, size)
        payload.update(messgröße=metric, wettbewerb=competition, spiele_geplant=size,
                       referenzpartien=refs, ausgangswert=base)
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(_path(folder), timeout=.4)) as db:
        with db:
            db.execute(SCHEMA)
            db.execute("create index if not exists trainer_scope on trainer_entries(scope,id desc)")
            cursor = db.execute("insert into trainer_entries(scope,kind,status,day,revision,stamp,payload) values(?,?,?,?,?,?,?)",
                            (key, kind, status, day, revision, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             json.dumps(payload, ensure_ascii=False, allow_nan=False)))
            return cursor.lastrowid


def records(folder, scope, limit=30):
    key = scope_key(scope)
    if folder is None or not key or not _path(folder).is_file():
        return []
    with closing(sqlite3.connect(_path(folder).resolve().as_uri() + "?mode=ro", uri=True, timeout=.4)) as db:
        db.row_factory = sqlite3.Row
        return [{k: r[k] for k in ("id", "kind", "status", "day", "revision", "stamp")} | json.loads(r["payload"])
                for r in db.execute("select * from trainer_entries where scope=? order by id desc limit ?",
                                    (key, min(max(1, limit), 100)))]


def confirm(folder, scope, ident, *, day, revision, games):
    """Promote this specific open plan. The saved day is the actual confirmation."""
    key=scope_key(scope)
    if folder is None or not key or not _path(folder).is_file() or type(ident) is not int:
        return False
    if not day:
        raise ValueError("FM-Datum für die Bestätigung fehlt.")
    day=_day(day)
    with closing(sqlite3.connect(_path(folder),timeout=.4)) as db:
        with db:
            row=db.execute("select kind,payload from trainer_entries where scope=? and id=? and status='Offen'",
                           (key,ident)).fetchone()
            if not row or row[0] not in ("Experiment","Taktische Entscheidung"):
                return False
            payload=json.loads(row[1])
            if row[0]=="Experiment":
                if not payload.get("wettbewerb"):raise ValueError("Im Experiment fehlt ein gewählter Wettbewerb.")
                refs,base=sample(games,day,payload["wettbewerb"],payload["messgröße"],payload["spiele_geplant"])
                payload.update(referenzpartien=refs,ausgangswert=base)
            sql="""update trainer_entries set status='Bestätigt',day=?,revision=?,stamp=?,payload=?
                   where id=? and scope=? and status='Offen'"""
            return db.execute(sql,(day,revision,datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  json.dumps(payload,ensure_ascii=False,allow_nan=False),ident,key)).rowcount==1

def remove(folder, scope, ident):
    key = scope_key(scope)
    if folder is None or not key or not _path(folder).is_file() or type(ident) is not int:
        return False
    with closing(sqlite3.connect(_path(folder), timeout=.4)) as db:
        with db:
            return db.execute("delete from trainer_entries where scope=? and id=?", (key, ident)).rowcount == 1


def evaluate(row, games):
    """Never infer adoption or causation; compare only two complete same-competition samples."""
    if row["kind"] != "Experiment" or row["status"] != "Bestätigt":
        return None
    n = row["spiele_geplant"]
    post, value = sample(games, row["day"], row["wettbewerb"], row["messgröße"], n, after=True)
    base = row["ausgangswert"]
    return {"messgröße": METRICS[row["messgröße"]], "vorher": base, "nachher": value,
            "differenz": round(value - base, 4) if base is not None and value is not None else None,
            "spiele_geplant": n, "spiele_seit_änderung": len(post),
            "spiele_mit_messwert": sum(p["wert"] is not None for p in post),
            "vergleichspartien": post,
            "einschränkung": "Vorher/Nachher ohne Kausalnachweis. Durchgehende Nutzung der Änderung nicht verifiziert."}

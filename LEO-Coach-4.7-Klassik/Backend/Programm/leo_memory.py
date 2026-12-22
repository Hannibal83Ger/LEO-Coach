"""Local, user-curated coach memory. Never writes from model output."""
import hashlib
from heapq import nlargest
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

WELCOME="LEO is a local football assistant. Stay curious, honest and evidence-aware."

CHARACTER="Respect the trainer. Challenge assumptions with evidence. Never confuse a hypothesis with a fact. Keep careers and data sources separate."

KINDS = {"Erinnerung": "Vereinsübergreifend", "Erfahrung": "Nur in diesem Spielstand und Verein"}
LIMIT = 1000


def memory_folder(desk):
    root = getattr(desk, "root", None)
    if root is None:
        return None
    return (root.parent if root.name.casefold() == "scouting" else root) / "KI" / "Gedaechtnis"


def scope_key(scope):
    if not isinstance(scope, str) or not scope.strip():
        return None
    return hashlib.sha256(scope.encode("utf-8")).hexdigest()


@contextmanager
def _open(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "Leo.sqlite", timeout=2)
    try:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
            scope TEXT NOT NULL, note TEXT NOT NULL, stamp TEXT NOT NULL,
            UNIQUE(kind, scope, note))""")
        with db:
            yield db
    finally:
        db.close()


def save(folder, kind, scope, note):
    scope = "" if kind == "Erinnerung" else scope_key(scope)
    if kind not in KINDS or scope is None:
        raise ValueError("Für Erfahrungen zuerst einen eindeutig betreuten Verein laden.")
    note = note.strip()
    if not note or len(note) > LIMIT:
        raise ValueError(f"Eine Notiz braucht 1 bis {LIMIT} Zeichen.")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _open(folder) as db:
        db.execute("INSERT OR IGNORE INTO notes(kind,scope,note,stamp) VALUES(?,?,?,?)",
                   (kind, scope, note, stamp))


def list_notes(folder, scope):
    if folder is None or not (folder / "Leo.sqlite").is_file():
        return []
    with _open(folder) as db:
        return [dict(row) for row in db.execute(
            "SELECT id,kind,note,stamp FROM notes WHERE scope IN ('',?) ORDER BY id DESC",
            (scope_key(scope),))]


def delete(folder, ident, scope):
    if folder is None or not (folder / "Leo.sqlite").is_file():
        return
    with _open(folder) as db:
        db.execute("DELETE FROM notes WHERE id=? AND scope IN ('',?)", (ident, scope_key(scope)))


def _terms(text):
    return set(re.findall(r"[^\W_]{4,}", text.casefold())) - {"eine", "einen", "einer", "einem", "mein",
           "meine", "meiner", "unser", "unsere", "welche", "welcher", "kann", "kannst", "oder", "über", "wenn"}


def relevant(folder, scope, question):
    words = _terms(question)
    if not words:
        return []
    def matching():
        for row in list_notes(folder, scope):
            if score := len(words & _terms(row["note"])):
                yield score, row["id"], row
    best = nlargest(4, matching(), key=lambda item: item[:2])
    return [{"Art": row["kind"], "Notiz": row["note"][:360],
             "Gespeichert (UTC)": row["stamp"][:10],
             "Herkunft": "Von Trainer gespeichert"} for _, _, row in best]

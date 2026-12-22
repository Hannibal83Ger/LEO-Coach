"""Read-only Classic projection of the accepted career's durable match archive."""
from contextlib import closing
from pathlib import Path
import sqlite3

import post_match_archive as archive
from source_plan341 import team_archive_context


def projection(root, *, cancel=None):
    accepted, _, scope = team_archive_context(root)
    team_id = accepted["team"]["team_id"]
    source = accepted["source"]
    accepted_day = archive.iso(source["game_date"])
    doc = {"date": accepted_day, "build": source["build"], "games": [], "season": [],
           "tables": [], "coverage": {}, "fixture_count": 0, "scope": scope,
           "branch": None, "team_id": team_id}
    path = Path(root) / "LEO-Nachspiel.sqlite"
    if not path.is_file():
        return doc
    with closing(archive.open_readonly(path)) as db:
        db.execute("begin")
        current = db.execute("select branch,day from cursor where scope=?", (scope,)).fetchone()
        if current is None:
            return doc
        branch, archive_day = current
        doc.update(branch=branch, archive_day=archive_day)
        offset = 0
        while True:
            page = archive.catalog(db, scope, branch, end=accepted_day, limit=200, offset=offset)
            if not page:
                break
            for row in page:
                if cancel and cancel():
                    return None
                if row["team"] != team_id:
                    continue
                from wolke_store import archive_revision
                revision = archive_revision(archive.snapshots(db,branch,row["id"]),accepted_day)
                if revision is None:
                    continue
                try:
                    game = archive.view_match(db, branch, row["id"], revision["digest"])
                    if game["team_id"] != team_id or game["date"] != row["day"]:
                        raise ValueError("archive fixture identity mismatch")
                    game["archive_revision"] = revision["digest"]
                    game["archive_save_day"] = revision["save_day"]
                    doc["games"].append(game)
                except (KeyError, TypeError, ValueError, sqlite3.Error) as exc:
                    doc["coverage"][str(row["id"])] = {"error": type(exc).__name__}
            if len(page) < 200:
                break
            offset += len(page)
    doc["games"].reverse()
    doc["fixture_count"] = len(doc["games"])
    return doc

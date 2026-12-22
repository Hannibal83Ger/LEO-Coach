"""Component routing for 3.4.1. No observation/live data and no substitute values."""
from contextlib import closing
from pathlib import Path
import json,sqlite3
PLAN={
 "Übersicht":("Save-Metadaten","Kaderübersicht"),
 "Aufstellung":("Bestätigter Save-Puffer","Startelf & Bank"),
 "Taktik":("Bestätigter Save-Puffer","Positionen, Rollen und Anweisungen"),
 "Scouting":("Importierter Save-Index","Spieler, Attribute, Verträge & GEM"),
 "Spielanalyse":("Spielarchiv","Abgeschlossene Partien; Ereignisse soweit vorhanden"),
 "Training":("Lokale Trainingspläne","Entwürfe & gespeicherte Trainingsdaten"),
 "Standards":("Lokaler Standardplaner","Standards & Rollen getrennt vom Save"),
 "Mystic Stats":("Lokale Saisonberichte","Berichtswerte; keine Live-Daten"),
 "Verlauf":("Lokaler Karriereverlauf","Gespeicherte Zeitpunkte"),
 "Leo & Daten":("Quellenübersicht","Dateien, Revisionen und Verfügbarkeit"),
}

def accepted(root):
    path=(Path(root)/"fm-save-snapshots.sqlite3").resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=4)) as db:
        active=None
        selector=Path(root)/"save-shadows"/"watch.json"
        if selector.is_file():
            if selector.stat().st_size>256000:raise ValueError("Karriereauswahl ist ungültig.")
            active=json.loads(selector.read_bytes()).get("active")
        if active:
            import os
            career=os.path.normcase(str(Path(active).resolve()))
            row=db.execute("select payload from snapshots where career=? order by id desc limit 1",(career,)).fetchone()
        else:
            row=db.execute("select payload from snapshots order by id desc limit 1").fetchone()
    if not row:raise ValueError("Kein bestätigter Save-Puffer vorhanden.")
    return json.loads(row[0])

def team_archive_context(root):
    import post_match_archive as archive
    import save_source
    doc=accepted(root)
    src,team=doc["source"],doc["team"]
    if type(team["team_id"]) is not int or type(team["club_uid"]) is not int:
        raise ValueError("Keine eindeutige Mannschaft im Save-Puffer.")
    path=Path(src["file"])
    scope=archive.hashlib.sha256(archive.canonical([
        save_source.info_key(root,path),team["team_id"],team["club_uid"]
    ])).hexdigest()
    return doc,path,scope

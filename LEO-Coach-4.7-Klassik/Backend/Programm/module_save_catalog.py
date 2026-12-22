"""Read only the fields needed by a module, from the last accepted save revision."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
from leo_universal_reader import compile_catalog, db_open, status, page
from saved_tactics_snapshot import latest, signature, key

GROUPS = {
    "aufstellung": ("managed_clubs","selections","squad_planner"),
    "taktik": ("managed_clubs","tactics","selections","set_pieces"),
    "training": ("managed_clubs","training","mentoring","facilities"),
    "scouting": ("players","clubs","player_season_stats"),
    "gem": ("players","clubs","player_season_stats"),
    "transfers": ("contracts","transfer_offers","loan_offers","transfer_windows","finances"),
    "data_center": ("fixtures","team_match_stats","player_match_stats","match_events","movement_paths"),
    "mystic_stats": ("clubs","competitions","league_tables","facilities","sponsorships","finances"),
}


def for_module(root,career,club,module,*,vendor=None):
    names=GROUPS[module]
    snapshot=latest(root,career,club)
    if not snapshot:raise ValueError("Kein bestätigter Save-Stand vorhanden.")
    origin=snapshot["source"]
    path=Path(origin["file"])
    rev=sha256(json.dumps([key(path),origin["signature"],names,1],ensure_ascii=True).encode()).hexdigest()[:24]
    out=Path(root)/f"FM-Modul-{rev}.sqlite"
    if out.is_file():return out
    if signature(path)!=origin["signature"]:
        raise ValueError("Bestätigte Datei wurde inzwischen geändert. Zuerst den neuen Save-Stand bestätigen.")
    compile_catalog(path,out,selected=names,vendor=vendor,source_signature=origin["signature"])
    if signature(path)!=origin["signature"]:
        raise ValueError("Save-Stand hat sich beim Lesen geändert; Ergebnis nicht verwenden.")
    return out

def dataset(catalog,name,**selectors):
    with closing(db_open(catalog)) as db:
        return page(db,name,**selectors)

def coverage(catalog):
    with closing(db_open(catalog)) as db:
        return status(db)
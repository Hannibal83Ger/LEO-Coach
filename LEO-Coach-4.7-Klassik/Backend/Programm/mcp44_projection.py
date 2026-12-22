"""Read-only API projections from existing 4.3 UI catalogues and archive evidence."""
from contextlib import closing
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
import re
import sqlite3

from offline_data4 import connect
from source_plan341 import accepted

@lru_cache(maxsize=3)
def _load_native(name):
    """Wrap the deployed UI bridge, but never execute its CLI entry point."""
    if name not in ("player_dossier42", "kader_atmosphaere42"):
        raise ValueError("unapproved projection")
    source = Path(__file__).resolve().parents[2] / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, source)
    if not spec or not spec.loader:
        raise OSError("projection unavailable")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def dossier(root, uid):
    row = _load_native("player_dossier42").read_player(root, uid)
    if not row.get("day") or row.get("error"):
        return None
    # Match the saved native dossier, but avoid the exact birth date in the API.
    keys = ("day", "reader", "name", "club", "age", "height_cm", "positions",
            "left_foot", "right_foot", "ability", "potential", "wage", "contract_start",
            "contract_end", "market", "squad_status", "attrs", "traits", "morale",
            "suspensions", "season", "history")
    return {"quality": "BELEGT", "uid": uid, "player": {k: row[k] for k in keys if k in row}}

def atmosphere(root, offset, limit):
    from data_center_api import page
    row = _load_native("kader_atmosphaere42").report(root)
    if row.get("error") or not row.get("day"):
        return None
    return {"quality": "BELEGT", "as_of": row["day"], "snapshot_day": row["save_day"],
            "build": row["build"], "roster_total": row["roster_total"],
            "mentoring_data_available": row.get("mentoring") is True,
            "team_cohesion_known": False, "player_complaints_inferred": False,
            **page(row["players"], offset, limit)}

def penalties(root, offset, limit):
    from classic_data41 import club_name
    from data_center_api import page
    from shadow_save4 import original
    from training_center import scope
    doc = accepted(root)
    club = club_name(doc)
    path = Path(doc["source"]["file"]).resolve(strict=True)
    anchor = Path(original(path)).resolve()
    # original() checks app-managed shadow roots (including the inherited
    # read-only 4.2 origin), and this endpoint also checks the active career.
    watch_file=root/"save-shadows"/"watch.json"
    if not club or path == anchor or not watch_file.is_file() or watch_file.stat().st_size>256000:
        return None
    active=json.loads(watch_file.read_bytes()).get("active")
    if not isinstance(active,str) or not active or not Path(active).is_absolute() or Path(active).resolve()!=anchor:
        return None
    catalog = []
    dates = set()
    ref = _load_native("player_dossier42")
    team = doc["team"]
    picks = doc["stored_selection"]
    seen = set()
    for pick in (picks["starters"] + picks.get("substitutes", []))[:50]:
        uid = pick.get("player_uid")
        if (type(uid) is not int or uid < 1 or uid in seen or not isinstance(pick.get("player_name"), str)
            or pick.get("club_uid") != team.get("club_uid") or pick.get("team_id") != team.get("team_id")):
            continue
        seen.add(uid)
        try:
            row = ref.read_player(root, uid)
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
            continue
        if not row.get("day"):
            continue
        attrs = {re.sub(r"[^a-z0-9]","",k.casefold()):v for k,v in row.get("attrs",{}).items() if isinstance(k,str)}
        a, b = attrs.get("penaltytaking"), attrs.get("composure")
        if a is None or b is None:
            continue
        dates.add(row["day"])
        catalog.append({"uid":uid,"name":pick["player_name"],"penalty_taking":a,"composure":b})
    if len(dates) != 1:
        catalog = []
    catalog.sort(key=lambda r: (-r["penalty_taking"], -r["composure"], r["name"].casefold(), r["uid"]))
    order = None
    dbpath = root/"Scouting.sqlite"
    if dbpath.is_file():
        with closing(connect(dbpath)) as db:
            if db.execute("select 1 from sqlite_master where type='table' and name='leo_set_piece_v1'").fetchone():
                hit = db.execute("""select payload from leo_set_piece_v1 where scope=? and kind=? and mode=?
                      and side=? and length(payload)<=65536 order by saved desc,digest desc limit 1""",
                      (scope(anchor,club),"Elfmeter-Schützenliste","Angriff","Neutral")).fetchone()
                if hit:
                    payload = json.loads(hit[0])
                    if payload.get("schema") == "leo.fm27.penalty-draft.v1":
                        used = set()
                        takers = []
                        for r in payload.get("takers",[])[:50]:
                            if isinstance(r,dict) and type(r.get("uid")) is int and r["uid"]>0 and r["uid"] not in used \
                               and isinstance(r.get("name"),str) and 0<len(r["name"])<=160:
                                used.add(r["uid"])
                                takers.append({"uid":r["uid"],"name":r["name"]})
                        options = payload.get("settings", {})
                        order = {"takers":takers,"settings":{k:options.get(k) is True for k in ("pen_two","pen_taken","pen_missed")}}
    return {"candidate_quality":"BELEGT" if catalog else "NICHT VERFÜGBAR",
            "candidate_as_of":next(iter(dates)) if catalog else None,
            "draft":order,"draft_source":"local_workshop" if order is not None else None,
            "active_in_fm_known":False,"ordering_quality":"BERECHNET" if catalog else "NICHT VERFÜGBAR",
            **page(catalog,offset,limit)}

def archive_evidence(db, match_id, rev, side, kind, offset, limit):
    from data_center_api import page
    from insight_events42 import evidence42
    from post_match_archive import get
    # Deliberately omit tracking, reports and tactical blobs.
    stored = {}
    keep = ("partie","spielerzuordnung","passes","shots","actions","crosses")
    marks = ",".join("?" for _ in keep)
    for k,b in db.execute(f"select kind,blob_id from seen where match_id=? and snapshot=? and kind in ({marks})",
                          (match_id,rev,*keep)):
        if k in stored:
            return None
        stored[k] = get(db,b)
    if "partie" not in stored or not any(k in stored for k in ("passes","shots","actions","crosses")):
        return None
    game = dict(stored["partie"])
    game.update(event_players=stored.get("spielerzuordnung",{}),
                retained_events={k:stored[k] for k in ("passes","shots","actions") if k in stored},
                retained_crosses=stored.get("crosses"))
    evidence = evidence42(game)
    e = evidence[side]
    payload = {"coverage":e["coverage"],"quality":"BELEGT","coordinate_frame":"side-relative",
               "effect_inferred":False,"missing_is_not_zero":True}
    if kind == "coverage":
        return payload
    if kind == "sequences":
        rows = e["sequences"]
        observed = e["coverage"]["shots"] is not None
    elif kind == "goals":
        links = {a["shot"]["event_id"]:a for a in e["sequences"]
                 if a["shot"]["goal"] and a["shot"]["event_id"] is not None}
        from collections import Counter
        goals = [a for a in e["actions"] if a["kind"]=="Schuss" and a["goal"]]
        counts = Counter(a["event_id"] for a in goals)
        rows = [{"shot":a,"sequence":links.get(a["event_id"]) if counts[a["event_id"]]==1 else None}
                for a in goals]
        observed = e["coverage"]["shots"] is not None
    elif kind == "losses":
        rows = [a for a in e["actions"] if a["kind"]=="Aktion" and a["detail"]=="Ballverlust"]
        observed = e["coverage"]["actions"] is not None
    else:
        rows = e["actions"]
        observed = any(e["coverage"][k] is not None for k in ("passes","shots","crosses","actions"))
    return {**payload, "observed":observed, **page(rows,offset,limit)} if observed else None

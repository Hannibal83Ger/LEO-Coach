"""Read-only squad and tactic snapshot for exactly one imported save revision."""
import hashlib
import json
import re
import sys
import warnings
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import save_source as live
import scouting as s

REPORT_REV = 4
READERS = ("managed_clubs", "clubs", "players", "tactics", "selections")
POS = {
    0: ("TW", .50, .89), 2: ("RV", .89, .72), 3: ("LV", .11, .72),
    4: ("IV", .50, .72), 101: ("LWB", .11, .60), 102: ("RWB", .89, .60), 103: ("SW", .50, .80), 7: ("DM", .50, .55), 8: ("RM", .89, .38),
    9: ("LM", .11, .38), 10: ("ZM", .50, .38), 11: ("RA", .89, .22),
    12: ("LA", .11, .22), 13: ("OM", .50, .22), 14: ("ST", .50, .07),
}
MENTALITY = {1:"Sehr defensiv", 2:"Defensiv", 3:"Vorsichtig", 4:"Ausgewogen",
             5:"Positiv", 6:"Offensiv", 7:"Sehr offensiv"}

def cached(db, source):
    hit = db.execute("select data from team_snapshots where src=?", (source,)).fetchone()
    if not hit:
        return None
    data = json.loads(hit[0])
    # Never keep returning the old, class-name-only failure after a diagnostic update.
    if data.get("report_rev")!=REPORT_REV:
        return None
    return data

# Only structural fields written by the parser are allowed. Never copy save names,
# file paths, player names, arbitrary exception text or raw bytes to the clipboard.
SAFE_TACTIC_PARTS = (
    "the header's constant byte", "a team block's marker", "a selection label",
    "a block's selection slots", "a selection's end marker", "the first selector list",
    "the second selector list", "a block's single selector", "a block's set-piece marker",
    "a set-piece list", "a block's order marker", "an order list", "a block's tactic count",
    "a tactic's team instructions", "a tactic's style code", "a tactic name",
    "a tactic's name", "a tactic's style name", "a style name", "a tactic style name",
)
_PARTS = "|".join(re.escape(part) for part in SAFE_TACTIC_PARTS)
SAFE_TACTIC_DETAIL = re.compile(
    r"(?:" + _PARTS + r") (?:is not where fmsave expects it|is not led as fmsave expects|"
    r"is not valid UTF-8|claims [0-9]{1,10} bytes, outside the [0-9]{1,10} to [0-9]{1,10} fmsave expects|"
    r"claims [0-9]{1,10} entries and the section ends first)"
    r"|the section ends inside (?:(?:the length of |the count of )?(?:" + _PARTS + r"))"
    r"|an entry of (?:" + _PARTS + r") is not led as fmsave expects"
    r"|the section holds [0-9]{1,10} bytes, too few for its [0-9]{1,10}-byte header"
    r"|the byte in front of a block's tactic count is not zero as fmsave expects"
    r"|the tactics manager does not match|the senior team's tactics are ambiguous|"
    r"the tactics block count does not match"
)
SECTION_SCHEMAS = ("save_game_summary","game_db","humans","tactics_man")

def structural_reason(exc):
    if type(exc).__name__ != "ReaderCheckError":
        return None
    # Match the generated structural detail, never the text before the section delimiter.
    msg = str(exc)
    if ": section 'tactics_man': " not in msg:
        return None
    message = msg.rsplit(": section 'tactics_man': ",1)[1]
    detail = message.split(", so the save layout differs from ",1)[0].strip()
    if SAFE_TACTIC_DETAIL.fullmatch(detail):
        return detail
    return None

def reader_location(exc):
    allowed={"fmsave.readers.tactics":"tactics","fmsave._layouts":"layouts",
             "fmsave._save":"save","fmsave.readers._common":"reader"}
    tb=exc.__traceback__
    last=None
    while tb is not None:
        mod=allowed.get(tb.tb_frame.f_globals.get("__name__"))
        if mod:
            last=f"{mod}:{tb.tb_lineno}"
        tb=tb.tb_next
    return last

def schema_status(fm):
    schemas = getattr(getattr(fm,"info",None),"section_schemas",{})
    return {name:schemas[name] for name in SECTION_SCHEMAS
            if type(schemas.get(name)) is int and 0<=schemas[name]<=1_000_000}

def read_save(root, src, path):
    with closing(s.open_db(root)) as db:
        data = cached(db, src)
        if data is not None:
            return data
        p = Path(path).resolve(strict=True)
        signature = live.sig(p)
        key = "fm27:" + hashlib.sha256((live.info_key(root,p)+str(signature)).encode()).hexdigest()
        if src != key:
            raise ValueError("Diese Save-Version ist nicht mehr auf der Platte. Bitte den Spielstand aktualisieren.")
        if str(Path(__file__).with_name("vendor")) not in sys.path:
            sys.path.insert(0, str(Path(__file__).with_name("vendor")))
        import fmsave
        from fm_tactics_compat import install
        install()
        rows = list(db.execute("select n,name,tag from players where src=?", (src,)))
        with fmsave.open(p) as fm:
            data = build_snapshot(fm, rows)
        if live.sig(p) != signature:
            raise ValueError("FM hat beim Lesen gespeichert. Auf die nächste Aktualisierung warten.")
        with db:
            db.execute("insert or replace into team_snapshots select id,? from sources where id=?",
                       (json.dumps(data,ensure_ascii=False,separators=(",",":")), src))
        return data

def build_snapshot(fm, rows):
    counts = Counter(str(r["tag"]) for r in rows if r["tag"])
    resolve = {str(r["tag"]):(r["n"],r["name"]) for r in rows if counts[str(r["tag"])] == 1}
    status, tables = {}, {}
    for key in READERS:
        try:
            with warnings.catch_warnings(record=True) as notes:
                warnings.simplefilter("always")
                tables[key] = list(getattr(fm,key)())
            status[key] = {"rows":len(tables[key]),"warnings":len(notes)}
        except Exception as exc:
            tables[key] = []
            status[key] = {"error":type(exc).__name__}
            if key in ("tactics","selections"):
                reason = structural_reason(exc)
                if reason:
                    status[key]["reason"] = reason
                where = reader_location(exc)
                if where:
                    status[key]["where"] = where

    owned = {c.club_uid:c.club_name for c in tables["managed_clubs"]}
    teams = {}
    def add(team_id,club_uid,name):
        if team_id is None or club_uid is None or not name:
            return None
        k = str(team_id)
        if k not in teams:
            teams[k] = {"club":name,"club_id":club_uid,"own":club_uid in owned,
                        "players":[],"picks":[],"tactics":[],"game_id":None,"live_players":{}}
        return teams[k] if teams[k]["club_id"] == club_uid else None
    for club in tables["clubs"]:
        for t in club.teams:
            if t.slot == 0 and not t.is_affiliate and t.club_uid == club.uid:
                item=add(t.team_id,club.uid,club.name)
                if item is not None:
                    item["game_id"]=getattr(club,"unique_id",None)
    for p in tables["players"]:
        # For a club's own senior team, team_club_uid is normally absent;
        # that field identifies the separate host of an affiliate team.
        if p.team_slot != 0 or (p.team_club_uid is not None and p.team_club_uid != p.club_uid):
            continue
        t = add(p.team_id,p.club_uid,p.club_name)
        hit = resolve.get(str(p.uid))
        if t and hit and hit[1] == p.name:
            t["players"].append(hit[0])
            game_uid=getattr(p,"unique_id",None)
            if t["own"] and type(game_uid) is int and game_uid>0:
                u=str(game_uid)
                t["live_players"][u]=list(hit) if u not in t["live_players"] else None
    for pick in tables["selections"]:
        if pick.team_slot != 0 or not 0 <= pick.slot < (15 if pick.substitute else 11):
            continue
        t = add(pick.team_id,pick.club_uid,pick.club_name)
        if t is None:
            continue
        hit = resolve.get(str(pick.player_uid))
        t["picks"].append({"slot":pick.slot,"bench":bool(pick.substitute),
                           "name":pick.player_name,"n":hit[0] if hit else None})
    for tactic in tables["tactics"]:
        if tactic.team_slot != 0:
            continue
        t = add(tactic.team_id,tactic.club_uid,tactic.club_name)
        if t is not None:
            t["tactics"].append(tactic_summary(tactic))
    teams = {k:v for k,v in teams.items() if v["own"] or v["players"] or v["picks"] or v["tactics"]}
    return {"teams":teams,"managed":list(owned.values()),"status":status,
            "report_rev":REPORT_REV,"schemas":schema_status(fm)}

def tactic_summary(tactic):
    slots = []
    for row in tactic.slots:
        slot = {"number":row.number,"defend":row.out_of_possession_position_index}
        for phase,field in (("ip","in_possession"),("oop","out_of_possession")):
            slot[phase] = {"codes":[x.raw for x in getattr(row,field+"_positions")],
                           "mask":getattr(row,field+"_mask"),
                           "role":getattr(row,field+"_role")}
        slots.append(slot)
    return {"index":tactic.index,"name":tactic.name,"style":tactic.style_name,
            "mentality":MENTALITY.get(tactic.mentality.raw),"slots":slots}

def board(tactic, phase):
    """Return layout by physical slot, following OOP mapping only when a full permutation."""
    slots = tactic["slots"]
    by = {q["number"]:q for q in slots}
    defend = [q["defend"] for q in slots]
    valid = len(slots)==11 and set(by)==set(range(11)) and set(defend)==set(range(11))
    inverse = {q["defend"]:q["number"] for q in slots} if valid else {}
    result = []
    groups = defaultdict(list)
    for i,slot in sorted(by.items()):
        node = slot[phase]
        codes = node["codes"]
        loc = POS.get(codes[0]) if len(codes)==1 else None
        row = {"slot":i,"pick":i if phase=="ip" else inverse.get(i),"pos":loc[0] if loc else None,
               "role":node["role"],"xy":None,"mask":node["mask"]}
        result.append(row)
        if loc:
            groups[loc].append(row)
    for (_,x,y),group in groups.items():
        # Repeated positions are separated in stored order, not measured coordinates.
        for j,r in enumerate(group):
            r["xy"] = (max(.085,min(.915,x+(j-(len(group)-1)/2)*.185)),y)
    return result, valid

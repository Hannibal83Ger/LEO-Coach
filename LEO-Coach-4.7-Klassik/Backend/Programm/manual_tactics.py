"""Evidence-bound tactical labels and manual preferences for immutable snapshots."""
import hashlib
import json
from pathlib import Path
from contextlib import closing
from collections import defaultdict
from functools import lru_cache

from saved_tactics_snapshot import connect
from astra_roles.rollenhilfe import translate
HERE=Path(__file__).resolve().parent
PHASE={"mb":("ip","in_possession"),"ob":("oop","out_of_possession")}

def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def sign(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()

def snapshot_id(doc):
    return sign({"source":doc["source"],"team":doc["team"],
                 "tactics":[t["native_record"] for t in doc["tactics"]]})

def tactic_id(t):
    return sign(t["native_record"])

def selected(root,doc):
    if not (Path(root)/"fm-save-snapshots.sqlite3").is_file():return None
    with closing(connect(root)) as db:
        exists=db.execute("SELECT 1 FROM sqlite_master WHERE name='manual_active_tactics'").fetchone()
        if not exists:return None
        row=db.execute("SELECT tactic_id FROM manual_active_tactics WHERE snapshot_id=?",(snapshot_id(doc),)).fetchone()
    return next((t for t in doc["tactics"] if row and tactic_id(t)==row[0]),None)

def choose(root,doc,t,checked):
    tid=tactic_id(t)
    if tid not in {tactic_id(x) for x in doc["tactics"]}:raise ValueError("Taktik gehört nicht zu diesem Save-Stand.")
    sid=snapshot_id(doc)
    with closing(connect(root)) as db,db:
        db.execute("""CREATE TABLE IF NOT EXISTS manual_active_tactics(
          snapshot_id TEXT PRIMARY KEY, tactic_id TEXT NOT NULL,
          checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        if checked:
            db.execute("INSERT OR REPLACE INTO manual_active_tactics(snapshot_id,tactic_id) VALUES(?,?)",(sid,tid))
        else:
            db.execute("DELETE FROM manual_active_tactics WHERE snapshot_id=? AND tactic_id=?",(sid,tid))

@lru_cache(maxsize=1)
def dictionaries():
    base=json.loads((HERE/"data-rollen-fm27.json").read_bytes())["roles"]
    ref=json.loads((HERE/"daten-rollen-evidenz.json").read_bytes())["entries"]
    de=defaultdict(set)
    for r in base:
        for name in (r["key"],r["name"]):de[r["phase"],name.casefold()].add(r["name_de"])
    strict=defaultdict(set)
    for r in ref:
        k=r["key"]; v=r.get("confirmed_reader_role")
        if r["status"]=="confirmed" and isinstance(v,str) and k["last_setting"] is not None:
            strict[(k["build"],k["phase"],k["position_mask"],tuple(k["position_raw"]),
                    k["role_bits"],encode(k["last_setting"]))].add(v)
    return de,strict

def role(phase,slot,build):
    de,strict=dictionaries()
    mark,phase_name=PHASE[phase]
    raw=slot.get("role_upstream_name")
    evidence="Save-Reader"
    if not raw:
        units=slot.get("individual_instruction_units_raw") or []
        if not units:return None,None
        key=(build,phase_name,slot["position_mask_raw"],tuple(x["code"] for x in slot["positions"]),
             slot["role_raw"],encode(units[-1]))
        match=strict.get(key,set())
        if len(match)!=1:return None,None
        raw=next(iter(match))
        evidence="Exakter Referenzabgleich"
    names=de.get((mark,raw.casefold()),set())
    return (translate(phase,raw) or (next(iter(names)) if len(names)==1 else raw)),evidence

def visible_roles(t,build,phase):
    return {entry[phase+"_slot"]+1:role(phase,entry[phase],build)
            for entry in t["display"]["slots_by_mb_identity"]}

def lineup(t,doc):
    """Only join the saved picks after an explicit choice and a complete slot permutation."""
    pick=doc["stored_selection"]
    expected=set(range(11))
    mapped=t["display"]["slot_mapping_mb_to_ob"]
    rows=pick["starters"]
    if len(mapped)!=11 or set(mapped)!=expected or len(rows)!=11 or {r["slot"] for r in rows}!=expected:return {}
    if any(r["team_id"]!=t["identity"]["team_id"] for r in rows):return {}
    return {r["slot"]+1:r["player_name"] for r in rows if r.get("player_name")}

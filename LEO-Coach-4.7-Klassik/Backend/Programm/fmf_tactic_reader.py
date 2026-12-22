"""Read documented open tactic exports or report why native tactic data is unavailable.

Tactic interchange v1 (UTF-8 JSON, no keys outside those shown):
{
  "schema": "leo.fm.tactics.v1",
  "provenance": {"producer": "LEO", "export_kind": "operator-declared export"},
  "source_sha256": "<optional, required for an explicit sidecar>",
  "tactic": {
    "name": "Example", "game": "FM27", "build": "optional",
    "phases": {
      "with_ball": {"formation": "4-2-3-1", "complete": false, "slots": [
        {"id": "st", "position": "ST", "role": {"code": "raw-role", "name": "Optional"},
         "coordinates": {"x": 0.5, "y": 0.8},
         "instructions": [{"key":"movement","value":"example"}]}
      ], "team_instructions": [{"key":"tempo","value":2}]},
      "without_ball": {"complete": false, "slots": []}
    },
    "general_instructions": [],
    "transition_instructions": [],
    "standards": [{"id":"c1","kind":"corner","side":"attacking","instructions":[]}]
  }
}
Optional null/missing fields are unavailable. Empty instruction and routine lists
mean the producer explicitly recorded none, not a missing field. "complete": true
requires 11 distinct formation-slot IDs; it does not prove a lineup or active tactic.
Coordinates, if given, are producer-supplied [0,1] fractions in its original orientation.
Role identifiers and instruction values are not translated, estimated, or silently merged.
A ZIP additionally needs a valid leo.football-archive.v1 tactics manifest plus root
tactic.json. An explicit sidecar must bind a selected opaque file by exact SHA-256.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import zipfile
import zlib
from pathlib import Path

from football_archives import ArchiveError, GAMES, FILE_MAX, inspect_archive


TACTIC_SCHEMA = "leo.fm.tactics.v1"
TACTIC_MAX = 512 * 1024
PHASES = ("with_ball", "without_ball")
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}")
DIGEST = re.compile(r"[0-9a-f]{64}")
EXTENSIONS = {".fmf", ".tac", ".zip", ".json"}


class TacticError(ValueError):
    """Invalid or ambiguous open data, with a stable diagnostic code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _pairs(values):
    out = {}
    for key, value in values:
        if key in out:
            raise TacticError("duplicate_json_key")
        out[key] = value
    return out


def _invalid_constant(_):
    raise TacticError("nonfinite_value")


def _json(raw: bytes) -> dict | None:
    if len(raw) > TACTIC_MAX:
        raise TacticError("tactic_document_too_large")
    try:
        raw = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs,
                         parse_constant=_invalid_constant)
    except (UnicodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, TacticError):
            raise
        raise TacticError("invalid_tactic_json") from None
    if isinstance(raw, dict) and raw.get("schema") == TACTIC_SCHEMA:
        return raw
    return None


def _keys(raw, allowed, code):
    if not isinstance(raw, dict) or set(raw) - set(allowed):
        raise TacticError(code)
    return raw


def _str(raw, length, code, *, required=False):
    if raw is None and not required:
        return None
    if (not isinstance(raw, str) or not raw.strip() or len(raw) > length
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in raw)):
        raise TacticError(code)
    return raw


def _key(raw, code):
    if not isinstance(raw, str) or not KEY.fullmatch(raw):
        raise TacticError(code)
    return raw


def _scalar(value):
    if type(value) is bool:
        return value
    if type(value) is int and abs(value) <= 1_000_000_000_000:
        return value
    if type(value) is float and math.isfinite(value) and abs(value) <= 1_000_000_000_000:
        return value
    if isinstance(value, str):
        return _str(value, 160, "invalid_instruction_value", required=True)
    raise TacticError("invalid_instruction_value")


def _instructions(raw):
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > 160:
        raise TacticError("invalid_instructions")
    result = []
    seen = set()
    for item in raw:
        _keys(item, ("key", "value"), "invalid_instruction")
        key = _key(item.get("key"), "invalid_instruction_key")
        if "value" not in item:
            raise TacticError("missing_instruction_value")
        if key in seen:
            raise TacticError("duplicate_instruction")
        seen.add(key)
        value = item["value"]
        if isinstance(value, list):
            if len(value) > 32:
                raise TacticError("invalid_instruction_value")
            value = [_scalar(v) for v in value]
        else:
            value = _scalar(value)
        result.append({"key": key, "value": value})
    return result


def _role(raw):
    if raw is None:
        return None
    _keys(raw, ("code", "name"), "invalid_role")
    code = _str(raw.get("code"), 96, "invalid_role_code")
    name = _str(raw.get("name"), 160, "invalid_role_name")
    if code is None and name is None:
        raise TacticError("empty_role")
    return {"code": code, "name": name}


def _coordinate(raw):
    if raw is None:
        return None
    _keys(raw, ("x", "y"), "invalid_coordinates")
    if any(type(raw.get(k)) not in (int, float) or not 0 <= raw[k] <= 1 for k in ("x", "y")):
        raise TacticError("invalid_coordinates")
    return {k: raw[k] for k in ("x", "y")}


def _slot(raw):
    _keys(raw, ("id", "position", "role", "coordinates", "instructions"), "invalid_slot")
    return {
        "id": _key(raw.get("id"), "invalid_slot_id"),
        "position": _str(raw.get("position"), 80, "invalid_position", required=True),
        "role": _role(raw.get("role")),
        "coordinates": _coordinate(raw.get("coordinates")),
        "instructions": _instructions(raw.get("instructions")),
    }


def _phase(raw):
    if raw is None:
        return None
    _keys(raw, ("formation", "complete", "slots", "team_instructions"), "invalid_phase")
    complete_flag = raw.get("complete")
    if complete_flag is not None and type(complete_flag) is not bool:
        raise TacticError("invalid_completeness_claim")
    slots = raw.get("slots")
    if slots is not None:
        if not isinstance(slots, list) or len(slots) > 11:
            raise TacticError("invalid_slots")
        slots = [_slot(s) for s in slots]
        if len({s["id"] for s in slots}) != len(slots):
            raise TacticError("duplicate_slot_id")
    if complete_flag is True and (slots is None or len(slots) != 11):
        raise TacticError("complete_phase_requires_11")
    return {
        "formation": _str(raw.get("formation"), 80, "invalid_formation"),
        "complete": complete_flag,
        "slots": slots,
        "team_instructions": _instructions(raw.get("team_instructions")),
    }


def _standard(raw):
    _keys(raw, ("id", "kind", "side", "instructions"), "invalid_standard")
    side = raw.get("side")
    if side is not None and side not in ("attacking", "defending"):
        raise TacticError("invalid_standard_side")
    return {"id": _key(raw.get("id"), "invalid_standard_id"),
            "kind": _key(raw.get("kind"), "invalid_standard_kind"),
            "side": side, "instructions": _instructions(raw.get("instructions"))}


def _standards(raw):
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > 96:
        raise TacticError("invalid_standards")
    routines = [_standard(r) for r in raw]
    if len({r["id"] for r in routines}) != len(routines):
        raise TacticError("duplicate_standard_id")
    return routines


def _availability(value):
    return "unavailable" if value is None else "provided"


def _slots_coverage(phase):
    slots = phase["slots"] if phase is not None else None
    if slots is None:
        return {key: "unavailable" for key in ("formation", "slots", "roles", "positions",
                                                 "coordinates", "player_instructions", "team_instructions")} | {
            "formation": _availability(phase["formation"] if phase else None),
            "team_instructions": _availability(phase["team_instructions"] if phase else None),
            "slot_count": None,
        }
    completed = phase["complete"] is True
    stats = {"formation": _availability(phase["formation"]),
             "team_instructions": _availability(phase["team_instructions"]),
             "slots": "complete" if completed else "partial",
             "slot_count": len(slots)}
    for dest, key in (("roles", "role"), ("positions", "position"), ("coordinates", "coordinates"),
                      ("player_instructions", "instructions")):
        n = sum(row[key] is not None for row in slots)
        stats[dest] = "unavailable" if n == 0 else "complete" if completed and n == 11 else "partial"
    return stats


def _normalize(doc):
    _keys(doc, ("schema", "provenance", "source_sha256", "tactic"), "unexpected_tactic_fields")
    provenance = _keys(doc.get("provenance"), ("producer", "export_kind"), "missing_provenance")
    provenance = {
        "producer": _str(provenance.get("producer"), 120, "missing_producer", required=True),
        "export_kind": _str(provenance.get("export_kind"), 80, "missing_export_kind", required=True),
    }
    source_sha256 = doc.get("source_sha256")
    if source_sha256 is not None and (not isinstance(source_sha256, str) or not DIGEST.fullmatch(source_sha256)):
        raise TacticError("invalid_parent_fingerprint")
    raw = _keys(doc.get("tactic"), ("name", "game", "build", "phases", "general_instructions",
                                    "transition_instructions", "standards"), "invalid_tactic")
    game = raw.get("game")
    if game is not None and (not isinstance(game, str) or game not in GAMES):
        raise TacticError("unsupported_game_label")
    phases = {} if raw.get("phases") is None else _keys(raw["phases"], PHASES, "unsupported_phase")
    tactic = {
        "name": _str(raw.get("name"), 240, "invalid_tactic_name"),
        "game": game,
        "build": _str(raw.get("build"), 80, "invalid_build"),
        "phases": {key: _phase(phases.get(key)) for key in PHASES},
        "general_instructions": _instructions(raw.get("general_instructions")),
        "transition_instructions": _instructions(raw.get("transition_instructions")),
        "standards": _standards(raw.get("standards")),
    }
    coverage = {"phases": {key: _slots_coverage(tactic["phases"][key]) for key in PHASES}}
    coverage.update({key: _availability(tactic[key]) for key in
                     ("name", "game", "build", "general_instructions", "transition_instructions", "standards")})
    return tactic, provenance, coverage, source_sha256


def _bounded(path, limit, code):
    with path.open("rb") as f:
        b = f.read(limit + 1)
    if len(b) > limit:
        raise TacticError(code)
    return b


def _assert_same(b, archive):
    if hashlib.sha256(b).hexdigest() != archive["sha256"]:
        raise TacticError("source_changed")


def _tactic_in_zip(source, archive):
    manifest = archive["manifest"]
    if manifest is None or manifest["content_type"] != "tactics":
        return None
    data = _bounded(source, FILE_MAX, "tactic_archive_too_large")
    _assert_same(data, archive)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            try:
                entry = z.getinfo("tactic.json")
            except KeyError:
                return None
            if entry.flag_bits & (0x01 | 0x40) or entry.is_dir():
                raise TacticError("unsupported_tactic_member")
            if entry.file_size > TACTIC_MAX:
                raise TacticError("tactic_document_too_large")
            with z.open(entry) as f:
                out = _json(f.read(TACTIC_MAX + 1))
            if out is None:
                raise TacticError("unknown_tactic_schema")
            return out
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, zlib.error):
        raise TacticError("invalid_tactic_archive") from None


def read_tactic(path: str | Path, *, sidecar: str | Path | None = None) -> dict:
    """Return open export data or explicit native unavailability. Never derives an active slot."""
    source = Path(path)
    if source.suffix.casefold() not in EXTENSIONS:
        raise TacticError("unsupported_tactic_extension")
    try:
        archive = inspect_archive(source)
    except ArchiveError as e:
        raise TacticError(e.code) from None
    doc = None
    origin = None
    sidecar_hash = None
    if archive["envelope"] == "json":
        b = _bounded(source, TACTIC_MAX, "tactic_document_too_large")
        _assert_same(b, archive)
        doc = _json(b)
        if doc is not None:
            origin = "plaintext_tactic"
    elif archive["envelope"] == "zip":
        doc = _tactic_in_zip(source, archive)
        if doc is not None:
            origin = "manifest_backed_zip_tactic"
    if sidecar is not None:
        if doc is not None or archive.get("manifest") is not None:
            raise TacticError("competing_tactic_declarations")
        b = _bounded(Path(sidecar), TACTIC_MAX, "tactic_document_too_large")
        sidecar_hash = hashlib.sha256(b).hexdigest()
        doc = _json(b)
        if doc is None:
            raise TacticError("unknown_tactic_schema")
        if doc.get("source_sha256") != archive["sha256"]:
            raise TacticError("sidecar_source_mismatch")
        origin = "source_bound_plaintext_sidecar"
    provenance = {"basis": origin, "producer": None, "export_kind": None,
                  "bound_source_sha256": None, "declared_parent_sha256": None,
                  "sidecar_sha256": sidecar_hash}
    if doc is None:
        reason = "native_contents_unverified" if archive["envelope"] == "opaque_native" else "no_documented_tactic_payload"
        return {"schema": TACTIC_SCHEMA, "status": "unavailable", "reason": reason, "archive": archive,
                "tactic": None, "provenance": provenance, "coverage": None}
    tactic, producer, coverage, declared_sha = _normalize(doc)
    if origin == "manifest_backed_zip_tactic":
        game = archive["manifest"]["game"]
        if tactic["game"] is not None and game is not None and game != tactic["game"]:
            raise TacticError("tactic_manifest_game_conflict")
    provenance.update(producer)
    provenance["bound_source_sha256"] = archive["sha256"] if sidecar is not None else None
    provenance["declared_parent_sha256"] = declared_sha
    return {"schema": TACTIC_SCHEMA, "status": "provided_open_tactic", "reason": None,
            "archive": archive, "tactic": tactic, "provenance": provenance, "coverage": coverage}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Read open, validated LEO tactics data.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sidecar", type=Path)
    args = parser.parse_args()
    try:
        result = read_tactic(args.archive, sidecar=args.sidecar)
    except TacticError as error:
        print(json.dumps({"status":"rejected","reason":error.code}))
        raise SystemExit(2)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
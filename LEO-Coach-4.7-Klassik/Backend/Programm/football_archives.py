"""Offline inventory for Football Manager archives; never decodes protected payloads.

Supported content is an explicit, plaintext LEO manifest, directly or as the single
root manifest.json in a standard unencrypted ZIP. A native filename, folder or
extension alone proves no formation, teams, fixture or match event.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import struct
import zipfile
import zlib
from datetime import date
from pathlib import Path


SCHEMA = "leo.football-archive.v1"
FILE_MAX = 64 * 1024 * 1024
MEMBER_MAX = 8 * 1024 * 1024
TOTAL_EXPANDED_MAX = 32 * 1024 * 1024
MANIFEST_MAX = 512 * 1024
ZIP_MEMBERS_MAX = 256
ZIP_DIRECTORY_MAX = 1024 * 1024
RATIO_MAX = 250
SUPPORTED_EXTENSIONS = {".fmf", ".pkm", ".tac", ".zip", ".json"}
CONTENT_TYPES = {
    "tactics", "training_schedule", "set_pieces", "team_export",
    "match_recording", "match_report", "shortlist", "editor_data", "skin",
}
GAMES = {"FM24", "FM26", "FM27"}
FOLDER_HINTS = {
    "tactics": "tactics", "taktiken": "tactics", "schedules": "training_schedule",
    "training schedules": "training_schedule", "set pieces": "set_pieces",
    "set piece": "set_pieces", "exported teams": "team_export", "matches": "match_recording",
    "shortlists": "shortlist", "editor data": "editor_data", "skins": "skin",
    "attribute templates": "attribute_template",
}
HASH_RE = re.compile(r"[0-9a-f]{64}")
ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
UNSAFE_WINDOWS = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?$", re.I)


class ArchiveError(ValueError):
    """Untrusted or incompatible envelope; caller may report code without paths."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def folder_hint(path: str | Path) -> str | None:
    """Only a UI hint, never a classification. Closest category wins."""
    for part in reversed(Path(path).parent.parts):
        if (hint := FOLDER_HINTS.get(part.strip().casefold())) is not None:
            return hint
    return None


def _stream_identity(stream) -> tuple[int, str]:
    stream.seek(0)
    digest = hashlib.sha256()
    size = 0
    while block := stream.read(1024 * 1024):
        size += len(block)
        if size > FILE_MAX:
            raise ArchiveError("source_too_large")
        digest.update(block)
    return size, digest.hexdigest()


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ArchiveError("duplicate_manifest_key")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ArchiveError("invalid_manifest_constant")


def _safe_text(raw, limit):
    return isinstance(raw, str) and 1 <= len(raw) <= limit and not any(
        ord(c) < 32 or ord(c) == 127 for c in raw
    )


def _read_manifest(raw: bytes) -> dict | None:
    if len(raw) > MANIFEST_MAX:
        raise ArchiveError("manifest_too_large")
    try:
        manifest = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs,
                              parse_constant=_invalid_constant)
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise ArchiveError("malformed_manifest") from None
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        return None
    allowed = {"schema", "content_type", "game", "provenance", "metadata", "source_sha256"}
    if set(manifest) - allowed:
        raise ArchiveError("unknown_manifest_field")
    content_type = manifest.get("content_type")
    game = manifest.get("game")
    if not isinstance(content_type, str) or content_type not in CONTENT_TYPES:
        raise ArchiveError("unknown_content_type")
    if game is not None and (not isinstance(game, str) or game not in GAMES):
        raise ArchiveError("unknown_game")
    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict) or set(provenance) != {"producer", "export_kind"}:
        raise ArchiveError("missing_explicit_provenance")
    if not _safe_text(provenance["producer"], 120) or not _safe_text(provenance["export_kind"], 80):
        raise ArchiveError("invalid_provenance")
    source_hash = manifest.get("source_sha256")
    if source_hash is not None and (not isinstance(source_hash, str) or not HASH_RE.fullmatch(source_hash)):
        raise ArchiveError("invalid_source_sha256")
    metadata = manifest.get("metadata", {})
    lengths = {"title": 240, "version": 80, "fixture_ref": 160, "match_date": 10}
    if not isinstance(metadata, dict) or set(metadata) - lengths.keys():
        raise ArchiveError("unknown_metadata")
    if not all(_safe_text(value, lengths[k]) for k, value in metadata.items()):
        raise ArchiveError("invalid_metadata_value")
    if "match_date" in metadata:
        try:
            if date.fromisoformat(metadata["match_date"]).isoformat() != metadata["match_date"]:
                raise ValueError
        except ValueError:
            raise ArchiveError("invalid_match_date") from None
    return {
        "schema": SCHEMA, "content_type": content_type, "game": game,
        "provenance": provenance, "source_sha256": source_hash, "metadata": metadata,
    }


def _zip_name(info: zipfile.ZipInfo) -> str:
    raw = info.orig_filename
    if not 0 < len(raw) <= 480 or "\\" in raw or ":" in raw or any(
        ord(c) < 32 or ord(c) == 127 for c in raw
    ):
        raise ArchiveError("unsafe_zip_path")
    clean = raw.removesuffix("/")
    for part in clean.split("/"):
        if (not part or part in {".", ".."} or part.rstrip(" .") != part
                or UNSAFE_WINDOWS.fullmatch(part)
                or any(c in '<>"|?*' for c in part)):
            raise ArchiveError("unsafe_zip_path")
    if stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ArchiveError("unsupported_zip_member")
    return clean.casefold()


def _zip_preflight(stream) -> int:
    """Bound ZIP central-directory work before zipfile constructs member objects."""
    stream.seek(0, 2)
    length = stream.tell()
    if length > FILE_MAX:
        raise ArchiveError("source_too_large")
    tail_length = min(length, 65535 + 22)
    stream.seek(-tail_length, 2)
    tail = stream.read(tail_length)
    end_index = tail.rfind(b"PK\x05\x06")
    if end_index < 0 or len(tail) - end_index < 22:
        raise ArchiveError("invalid_zip")
    _, disk, directory_disk, count_here, count, size, offset, comment = struct.unpack_from(
        "<4s4H2LH", tail, end_index
    )
    if end_index + 22 + comment != len(tail) or count_here != count:
        raise ArchiveError("invalid_zip")
    if disk or directory_disk or count == 0xFFFF or size == 0xFFFFFFFF or offset == 0xFFFFFFFF:
        raise ArchiveError("unsupported_zip_layout")
    if count > ZIP_MEMBERS_MAX:
        raise ArchiveError("too_many_zip_members")
    if size > ZIP_DIRECTORY_MAX or offset + size != length - tail_length + end_index:
        raise ArchiveError("unsupported_zip_layout")
    return count


def _read_zip(stream) -> tuple[dict | None, int]:
    declared_count = _zip_preflight(stream)
    stream.seek(0)
    try:
        with zipfile.ZipFile(stream, "r") as archive:
            members = archive.infolist()
            if len(members) != declared_count:
                raise ArchiveError("invalid_zip")
            names = set()
            files = set()
            total = 0
            manifest_entry = None
            for info in members:
                if info.flag_bits & (0x01 | 0x40):
                    raise ArchiveError("protected_zip")
                if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise ArchiveError("unsupported_zip_compression")
                name = _zip_name(info)
                if name in names:
                    raise ArchiveError("duplicate_zip_member")
                names.add(name)
                total += info.file_size
                if total > TOTAL_EXPANDED_MAX or info.file_size > MEMBER_MAX:
                    raise ArchiveError("expanded_zip_too_large")
                if info.file_size > max(1, info.compress_size) * RATIO_MAX:
                    raise ArchiveError("zip_ratio_too_high")
                if info.is_dir():
                    if info.file_size:
                        raise ArchiveError("invalid_zip_directory")
                    continue
                files.add(name)
                if name == "manifest.json":
                    manifest_entry = info
            for name in names:
                parts = name.split("/")
                if any("/".join(parts[:i]) in files for i in range(1, len(parts))):
                    raise ArchiveError("colliding_zip_member")
            if manifest_entry is None:
                return None, len(members)
            if manifest_entry.file_size > MANIFEST_MAX:
                raise ArchiveError("manifest_too_large")
            with archive.open(manifest_entry) as manifest:
                raw = manifest.read(MANIFEST_MAX + 1)
            return _read_manifest(raw), len(members)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, zlib.error):
        raise ArchiveError("invalid_zip") from None


def _readable_sidecar(path: Path, source_hash: str) -> dict:
    with path.open("rb") as side:
        result = _read_manifest(side.read(MANIFEST_MAX + 1))
    if result is None:
        raise ArchiveError("unknown_sidecar_schema")
    if result["source_sha256"] != source_hash:
        raise ArchiveError("sidecar_source_mismatch")
    return result


def inspect_archive(path: str | Path, *, sidecar: str | Path | None = None) -> dict:
    """Inventory a selected file, reading only standard envelopes or an explicit sidecar.

    An optional sidecar must be an unencrypted LEO manifest bound by SHA-256 to
    this exact source. The hash checks binding, not author trust or in-game validity.
    No unrequested file discovery, name-based facts, path extraction, or writes.
    """
    path = Path(path)
    ext = path.suffix.casefold()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ArchiveError("unsupported_extension")
    if not path.is_file():
        raise ArchiveError("not_a_file")
    if path.stat().st_size > FILE_MAX:
        raise ArchiveError("source_too_large")
    manifest = None
    source = None
    members = None
    envelope = "opaque_native" if ext in {".fmf", ".pkm", ".tac"} else "unknown"
    with path.open("rb") as f:
        opened = os.fstat(f.fileno())
        head = f.read(128)
        if head.startswith(ZIP_MAGIC):
            manifest, members = _read_zip(f)
            envelope = "zip"
            if manifest is not None:
                source = "embedded_manifest"
        elif ext == ".json" or head.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
            f.seek(0)
            manifest = _read_manifest(f.read(MANIFEST_MAX + 1))
            envelope = "json"
            if manifest is not None:
                source = "embedded_manifest"
        size, digest = _stream_identity(f)
        current = os.fstat(f.fileno())
        now = path.stat()
        identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        if opened.st_size != size or identity(opened) != identity(current) or identity(current) != identity(now):
            raise ArchiveError("source_changed")
    if sidecar is not None:
        if manifest is not None:
            raise ArchiveError("competing_manifest")
        manifest = _readable_sidecar(Path(sidecar), digest)
        source = "sha256_bound_sidecar"
    index=None
    if ext==".fmf" and envelope=="opaque_native" and manifest is None:
        from fmf_directory import inspect_file,DirectoryError
        try:index=inspect_file(path)
        except DirectoryError:pass
        if index is not None and index["sha256"]!=digest:
            raise ArchiveError("source_changed")
    return {
        "native_directory_index": index,
        "extension": ext, "bytes": size, "sha256": digest, "envelope": envelope,
        "status": "declared_metadata" if manifest else "directory_only" if index else "unverified_content",
        "content_type": manifest["content_type"] if manifest else None,
        "content_basis": source, "folder_hint": folder_hint(path),
        "zip_entries": members, "manifest": manifest,
        "payload_decoded": False,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Inspect one archive or a SHA-256-bound export manifest without extracting it.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sidecar", type=Path)
    args = parser.parse_args()
    try:
        result = inspect_archive(args.archive, sidecar=args.sidecar)
    except ArchiveError as error:
        print(json.dumps({"status":"rejected","reason":error.code}))
        return 2
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
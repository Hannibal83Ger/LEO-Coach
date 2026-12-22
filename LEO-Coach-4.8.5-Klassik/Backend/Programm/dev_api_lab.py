"""Career-scoped, bounded transport for the existing offline LAB."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import base64
import io
import json
from pathlib import Path
import re
import sqlite3
import threading
import time
import uuid

import leo_lab4 as lab

ROUTES = (
    ("GET", "/lab/status"), ("GET", "/lab/experiments"),
    ("POST", "/lab/experiments"), ("GET", "/lab/experiments/{id}"),
    ("POST", "/lab/experiments/{id}/repeat"),
    ("POST", "/lab/experiments/{id}/capture"),
    ("POST", "/lab/experiments/{id}/compare"),
    ("GET", "/lab/experiments/{id}/report"),
    ("GET", "/lab/experiments/{id}/evidence"),
    ("GET", "/lab/experiments/{id}/differences"),
    ("GET", "/lab/experiments/{id}/candidates"),
    ("POST", "/lab/experiments/{id}/export"), ("GET", "/jobs/{id}"),
)
ID = r"[0-9a-f]{32}"
TRIAL = re.compile(rf"/lab/experiments/({ID})(?:/(repeat|capture|compare|evidence|differences|candidates|report|export))?")
JOB = re.compile(rf"/jobs/({ID})")
ROWS = 100
RESPONSE_BYTES = 2 * 1024 * 1024
ZIP_BYTES = 1024 * 1024
MAX_JOBS = 8
JOB_TTL = 300


class LabError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code

    def payload(self):
        return {"error": {"code": self.code, "message": str(self)}}


def _missing():
    return LabError(404, "not_found", "LAB experiment, job or operation not found in this career.")


def _invalid(message="Invalid LAB request body."):
    return LabError(400, "invalid_request", message)


def _profile(body):
    if not isinstance(body, dict) or set(body) != {"profile"} or not isinstance(body["profile"], dict):
        raise _invalid("Provide a profile object.")
    p = body["profile"]
    if set(p) - {"domain", "phase", "slot", "tactic", "control", "setting", "before", "after", "position"}:
        raise _invalid("Unknown profile field.")
    if "control" in p and type(p["control"]) is not bool:
        raise _invalid("control must be a boolean.")
    for key in ("setting", "before", "after", "position"):
        value = p.get(key, "")
        if not isinstance(value, str) or len(value) > 160 or any(ord(ch) < 32 for ch in value):
            raise _invalid("LAB profile labels must be single-line text up to 160 characters.")
    try:
        return lab.require_profile(p)
    except ValueError:
        raise _invalid("Provide a supported domain and phase, slot -1 to 10 and tactic index 0 to 8.") from None


def _safe_profile(trial):
    return {key: lab.export_field(v) if isinstance(v, str) else v for key, v in trial["profile"].items()}


def _evidence(trial):
    saved = trial["measurements"]
    return {
        "source": "verified_offline_save_copies",
        "measurements": [
            {
                "stage": lab.STAGES[m["stage"]], "captured_at": m["captured"],
                "build": m["value"]["build"],
                "byte_identical_to": [
                    lab.STAGES[n["stage"]] for n in saved
                    if n is not m and n["digest"] == m["digest"]
                ],
            }
            for m in saved
        ],
    }


def _summary(trial):
    n = len(trial["measurements"])
    return {
        "id": trial["id"], "created_at": trial["created"],
        "repeated_from": trial["parent"], "profile": _safe_profile(trial),
        "captured_stages": [lab.STAGES[x["stage"]] for x in trial["measurements"]],
        "next_stage": lab.STAGES[n] if n < len(lab.STAGES) else None,
    }


def _rows(trial, rows):
    return {
        "total": len(rows), "truncated": len(rows) > ROWS,
        "rows": lab.redact_changes(trial, rows[:ROWS]),
    }


def _bounded(value):
    if len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")) > RESPONSE_BYTES:
        raise LabError(413, "result_too_large", "LAB result exceeds the API response limit.")
    return value


def _capture_error(exc):
    # Never echo saved paths, case descriptions or third-party exception strings.
    problem = str(exc).casefold()
    if "speichervorgang" in problem or "schreibt noch" in problem or "writing" in problem:
        return LabError(409, "save_not_ready", "No new stable FM save; complete the next save before capture.")
    if "ander" in problem and "karriere" in problem:
        return LabError(409, "career_changed", "Active career changed; re-open the intended career.")
    if "kein erreichbarer" in problem or isinstance(exc, FileNotFoundError):
        return LabError(409, "save_unavailable", "No accessible FM save is available for this career.")
    if "nacheinander" in problem:
        return LabError(409, "stage_order", "Capture A, B and A2 in sequence.")
    if "build" in problem or "falsche mannschaft" in problem:
        return LabError(409, "source_mismatch", "Save build or team does not match the experiment.")
    if "taktik" in problem:
        return LabError(422, "tactic_unavailable", "Selected stored tactic is not available unambiguously.")
    return LabError(422, "capture_failed", "The offline LAB reader could not capture that save.")


class LabService:
    def __init__(self, root):
        self.root = Path(root)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="leo-lab")
        self.lock = threading.Lock()
        self.jobs = {}

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)

    def _scope(self):
        try:
            return lab.scope_doc(self.root)[2]
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
            raise LabError(409, "no_active_career", "Load a readable FM save for this career first.") from None

    @contextmanager
    def _read_db(self):
        path = self.root / "LEO-Lab.sqlite"
        if not path.is_file():
            yield None
        else:
            uri = path.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
                db.execute("pragma query_only=on")
                db.execute("pragma trusted_schema=off")
                yield db

    @staticmethod
    def _trial(db, scope, ident):
        if db is None or db.execute("select 1 from trial where id=? and scope=?", (ident, scope)).fetchone() is None:
            raise _missing()
        return lab.load_trial(db, ident)

    def _purge(self):
        now = time.monotonic()
        old = [key for key, job in self.jobs.items() if job.get("expires", now + 1) <= now]
        for key in old:
            del self.jobs[key]

    def _queue(self, scope, ident, action, stage):
        with self.lock:
            self._purge()
            if any(j["state"] in ("queued", "running") and j["experiment_id"] == ident for j in self.jobs.values()):
                raise LabError(409, "experiment_busy", "This experiment already has a pending LAB job.")
            if len(self.jobs) >= MAX_JOBS:
                raise LabError(429, "lab_busy", "LAB job limit reached; retry when an older job expires.")
            key = uuid.uuid4().hex
            self.jobs[key] = {"id": key, "career": scope, "experiment_id": ident,
                              "operation": action, "state": "queued"}
            self.pool.submit(self._perform, key, scope, ident, action, stage)
        return 202, {"id": key, "state": "queued"}

    def _perform(self, key, scope, ident, action, stage):
        with self.lock:
            self.jobs[key]["state"] = "running"
        try:
            if self._scope() != scope:
                raise LabError(409, "career_changed", "Active career changed; no LAB operation was executed.")
            if action == "capture":
                with closing(lab.db_open(self.root)) as db:
                    trial = self._trial(db, scope, ident)
                    if stage != len(trial["measurements"]):
                        raise LabError(409, "stage_order", "Capture A, B and A2 in sequence.")
                    try:
                        result = _summary(lab.capture(self.root, db, ident, stage))
                    except (ValueError, OSError, RuntimeError) as exc:
                        raise _capture_error(exc) from None
            else:
                with self._read_db() as db:
                    trial = self._trial(db, scope, ident)
                    if action == "compare":
                        diff, cand = lab.comparison(trial)
                        cand = lab.status_claims(db, trial, cand) if cand else []
                        result = {"evidence": _evidence(trial), "differences": _rows(trial, diff),
                                  "candidates": _rows(trial, cand)}
                    else:
                        with io.BytesIO() as stream:
                            lab.write_archive(db, trial, stream)
                            with stream.getbuffer() as data:
                                if len(data) > ZIP_BYTES:
                                    raise LabError(413, "result_too_large", "LAB export exceeds the ZIP size limit.")
                                result = {"filename": f"LEO-LAB-{ident}.zip", "content_type": "application/zip",
                                          "encoding": "base64",
                                          "data": base64.b64encode(data).decode("ascii")}
            final = {"state": "succeeded", "result": _bounded(result)}
        except LabError as exc:
            final = {"state": "failed", "error": exc.payload()["error"]}
        except Exception:
            final = {"state": "failed", "error": {
                "code": "lab_operation_failed", "message": "LAB could not complete this operation."}}
        with self.lock:
            self.jobs[key].update(final, expires=time.monotonic() + JOB_TTL)

    def dispatch(self, method, path, body=None):
        for prefix in ("/api/v1", "/v1"):
            if path.startswith(prefix + "/"):
                path = path[len(prefix):]
                break
        if not path.startswith(("/lab/", "/jobs/")):
            return None
        try:
            result = self._dispatch(method, path, body)
            return result[0], _bounded(result[1])
        except LabError as exc:
            return exc.status, exc.payload()
        except (ValueError, OSError, sqlite3.Error):
            return 500, {"error": {"code": "lab_unavailable", "message": "Local LAB database is unavailable."}}

    def _dispatch(self, method, path, body):
        if method == "GET" and path == "/lab/status":
            try:
                self._scope()
                active = True
            except LabError:
                active = False
            return 200, {"available": True, "active_career": active, "domains": list(lab.DOMAINS),
                         "phases": list(lab.PHASES), "stages": list(lab.STAGES)}
        match = TRIAL.fullmatch(path)
        job = JOB.fullmatch(path)
        collection = path == "/lab/experiments"
        if not (match or job or collection):
            raise _missing()
        scope = self._scope()
        if job and method == "GET":
            with self.lock:
                self._purge()
                row = self.jobs.get(job[1])
                if row is None or row["career"] != scope:
                    raise _missing()
                return 200, {k: v for k, v in row.items() if k not in ("career", "expires")}
        if collection:
            if method == "GET":
                with self._read_db() as db:
                    if db is None:
                        return 200, {"items": [], "truncated": False}
                    ids = db.execute("select id from trial where scope=? order by rowid desc limit ?", (scope, ROWS + 1)).fetchall()
                    return 200, {"items": [_summary(lab.load_trial(db, ident)) for (ident,) in ids[:ROWS]],
                                 "truncated": len(ids) > ROWS}
            if method == "POST":
                profile = _profile(body)
                with closing(lab.db_open(self.root)) as db:
                    return 201, _summary(lab.load_trial(db, lab.new_trial(db, scope, profile)))
        if not match:
            raise _missing()
        ident, action = match.groups()
        with self._read_db() as db:
            trial = self._trial(db, scope, ident)
            if method == "GET":
                if action is None:
                    return 200, _summary(trial)
                if action == "evidence":
                    return 200, _evidence(trial)
                if action in ("differences", "candidates", "report"):
                    diff, cand = lab.comparison(trial)
                    if action == "differences":
                        return 200, _rows(trial, diff)
                    cand = lab.status_claims(db, trial, cand) if cand else []
                    if action == "candidates":
                        return 200, _rows(trial, cand)
                    return 200, {"report": lab.render(trial, lab.redact_changes(trial, diff),
                                                     lab.redact_changes(trial, cand))}
        if method == "POST" and action == "repeat":
            if body not in (None, {}):
                raise _invalid()
            with closing(lab.db_open(self.root)) as db:
                return 201, _summary(lab.load_trial(db, lab.new_trial(db, scope, trial["profile"], ident)))
        if method == "POST" and action == "capture":
            if not isinstance(body, dict) or set(body) != {"stage"} or body["stage"] not in lab.STAGES:
                raise _invalid("Provide one capture stage: A, B or A2.")
            stage = lab.STAGES.index(body["stage"])
            if stage != len(trial["measurements"]):
                raise LabError(409, "stage_order", "Capture A, B and A2 in sequence.")
            return self._queue(scope, ident, action, stage)
        if method == "POST" and action in ("compare", "export"):
            if body not in (None, {}):
                raise _invalid()
            expected = 2 if action == "compare" else 1
            if len(trial["measurements"]) < expected:
                raise LabError(409, "measurements_required", "Capture the required stages first.")
            return self._queue(scope, ident, action, None)
        raise _missing()
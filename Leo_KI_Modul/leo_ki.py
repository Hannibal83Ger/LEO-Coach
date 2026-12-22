"""Independent, local LEO training pilot via the 4.4 read API."""
import argparse
import datetime as dt
import http.client
import json
import re
import sys

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from leo_read44 import DeveloperAPIClient, DeveloperAPIError
from training_rules44 import fallback, model_request, request_packet, validate

from model_choices import model_select

FOCUS = {
    "balance": "Kader ausbalancieren",
    "tactics": "Taktisches Zusammenspiel",
    "development": "Spielerentwicklung",
    "load": "Belastung reduzieren",
}
ROUTES = {"/capabilities", "/snapshots/current", "/training/context", "/defensive/review", "/scouting/players", "/club/dashboard"}

class ReadOnly:
    def __init__(self, path):
        self.client = DeveloperAPIClient(path, timeout=5)

    def get(self, route, query=None):
        if route not in ROUTES:
            raise ValueError("Keine freigegebene Leseroute.")
        data = self.client.request("GET", route, query=query)
        if type(data) is not dict:
            raise ValueError("Ungueltige API-Antwort.")
        return data

def revision(api):
    row = api.get("/snapshots/current")
    ident = row.get("id")
    date = row.get("source", {}).get("game_date")
    if row.get("state") != "available" or not isinstance(ident, str) or not ident or not isinstance(date, str):
        raise ValueError("Kein bestaetigter Save-Stand.")
    dt.date.fromisoformat(date)
    return ident, date

def read_scope(api):
    caps = api.get("/capabilities")
    if caps.get("scopes") != ["READ"] or caps.get("fm_save_writes") is not False:
        raise ValueError("Separaten lokalen READ-Dienst starten.")

def api_context(api):
    read_scope(api)
    rev = revision(api)
    c = api.get("/training/context").get("context")
    if type(c) is not dict or c.get("schema") != "leo.training.context.v1" or c.get("team") != "Erste":
        raise ValueError("Trainingsdaten fuer die erste Mannschaft fehlen.")
    if c.get("date") != rev[1] or rev != revision(api):
        raise ValueError("Datenstand hat gewechselt. Bitte neu laden.")
    return rev, c

def schedule(week, days, c):
    if week.weekday() != 0:
        raise ValueError("Wochenbeginn muss ein Montag sein.")
    days = set(days)
    f = c.get("next_opponent")
    if f:
        delta = (dt.date.fromisoformat(f["date"]) - week).days
        if 0 <= delta < 7:
            days.add(delta + 1)
    return [d in days for d in range(1, 8)]

def propose(api, week, days, recovery, focus, model=None, model_call=model_request, *, marked_only=False):
    rev, c = api_context(api)
    fixtures = schedule(week, days, {} if marked_only else c)
    packet = request_packet(c, fixtures, recovery, FOCUS[focus])
    draft = validate(fallback(packet), packet, "evidence_rules")
    if model is not None:
        try:
            chosen = None if focus == "load" else model_select(packet, *model, model_call=model_call)
            if chosen is not None:
                raw, changed = chosen
                original = draft
                draft = validate(raw, packet, "local_model")
                draft["model_changed_slots"] = sorted(changed)
                for i, row in enumerate(draft["slots"]):
                    if i not in changed:
                        row["quality"] = original["slots"][i]["quality"]
            else:
                draft["model_skipped"] = "Keine sinnvolle freie Auswahl; Trainingsregeln reichen aus."
        except (ValueError, KeyError, TypeError, IndexError, OSError, RecursionError, http.client.HTTPException):
            draft["model_error"] = "Keine gueltige lokale Modellantwort. Regelentwurf angezeigt."
    if revision(api) != rev:
        raise ValueError("Datenstand hat gewechselt. Entwurf verworfen.")
    draft.update(week=week.isoformat(), source_date=rev[1], revision=rev[0])
    draft["calendar_notice"] = ("Im App-Dialog bestaetigte Spieltage." if marked_only else "Manuell markierte Spieltage plus naechster belegter Termin. Weitere Termine bitte abgleichen.")
    return draft

def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if argv and argv[0]=="analyse":
        from review_ki import main as analyse
        return analyse(argv[1:])
    if argv and argv[0]=="scout":
        from scout_ki import main as scout
        return scout(argv[1:])
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--discovery", required=True, help="Discovery-Datei einer lokalen, getrennten READ-API")
    cli.add_argument("--week", required=True, type=dt.date.fromisoformat, help="Montag im FM-Kalender, YYYY-MM-DD")
    cli.add_argument("--match", nargs="*", type=int, choices=range(1, 8), default=[], help="Manuelle Spieltage: Montag 1 bis Sonntag 7")
    cli.add_argument("--prior-sunday-match", action="store_true")
    cli.add_argument("--marked-only", action="store_true", help=argparse.SUPPRESS)
    cli.add_argument("--focus", choices=FOCUS, default="balance")
    cli.add_argument("--model-port", type=int)
    cli.add_argument("--model-name")
    cli.add_argument("--json", action="store_true")
    a = cli.parse_args(argv)
    model = None
    if a.model_port is not None or a.model_name is not None:
        if not (a.model_port and 1024 <= a.model_port <= 65535 and a.model_name and
                re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}", a.model_name)):
            cli.error("Expliziter lokaler Port und gueltiger Modellname erforderlich.")
        model = (a.model_port, a.model_name)
    try:
        draft = propose(ReadOnly(a.discovery), a.week, a.match, a.prior_sunday_match, a.focus, model, marked_only=a.marked_only)
    except DeveloperAPIError as e:
        print(str(e), file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError, AttributeError):
        print("Kein belastbarer Entwurf. READ-API, Woche und aktuellen Save-Stand pruefen.", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(draft, ensure_ascii=True, allow_nan=False))
    else:
        print(f"Trainingsentwurf {draft['week']} | Quelle: {draft['source_date']} | {draft['origin']}")
        print(draft["calendar_notice"])
        for i, day in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            print(day + ": " + " / ".join(r["unit"] for r in draft["slots"][3*i:3*i+3]))
        for line in draft["context"]["missing"]:
            print("Nicht verfuegbar:", line)
        if draft.get("model_error"):
            print(draft["model_error"])
        if draft.get("model_skipped"):
            print(draft["model_skipped"])
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

"""LEO-FM/1: compact typed scope-bound QA language (planning, NOT execution).

GBNF: https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md
Grammar restricts form only; the Python gate validates scope, identity,
entity/metric type and real evidence membership. No engine/model call, SQL,
filesystem path, arbitrary function name, mutation, or automatic recommendation.
"""
import argparse
import json
import re
from types import MappingProxyType

SCHEMA = "leo.fm-language.qa.v1"
MAX_BYTES = 160
SCOPE_RX = re.compile(r"S[1-9][0-9]{0,2}", re.ASCII)
ALIAS_RX = re.compile(r"[PTM][1-9][0-9]{0,2}", re.ASCII)
EVIDENCE_RX = re.compile(r"R[1-9][0-9]{0,2}", re.ASCII)
REV_RX = re.compile(r"[A-Za-z0-9_-]{1,128}", re.ASCII)
PREFIX = {"P": "PLAYER", "T": "TEAM", "M": "MATCH"}
METRICS = {
    "CA": ("PLAYER", "score_1_200"), "PA": ("PLAYER", "score_or_unknown"),
    **{k: ("PLAYER", "attribute_1_20") for k in ("ANT","DEC","PAC","FIN","CON","STA","PRO","VIS","TEC","COM")},
    "G90": ("PLAYER TEAM", "goals_per_90"), "A90": ("PLAYER TEAM", "assists_per_90"),
    "XG90": ("PLAYER TEAM", "expected_goals_per_90"), "XA90": ("PLAYER TEAM", "expected_assists_per_90"),
    "MIN": ("PLAYER TEAM", "minutes"), "G": ("PLAYER TEAM", "goals"),
    "XG": ("PLAYER TEAM", "expected_goals"), "RATING": ("PLAYER", "match_rating"),
    "OFF90": ("PLAYER TEAM", "offsides_per_90"), "CROSSP": ("PLAYER TEAM", "completed_crosses_percent"),
    "HOME_G": ("MATCH", "goals"), "AWAY_G": ("MATCH", "goals"),
    "HOME_XG": ("MATCH", "expected_goals"), "AWAY_XG": ("MATCH", "expected_goals"),
    "DATE": ("MATCH", "game_date"),
}
HYPOTHESES = {"ROLE", "PERK", "FORM", "FATIGUE", "CHEM", "CONTEXT", "CHANCE", "FINISH"}
PLAYER_HYP = {"ROLE", "PERK", "FORM", "FATIGUE", "FINISH"}
PERKS = {
    "TRAP": ["run_opportunities", "successful_depth_runs", "offsides", "chance_xg"],
    "BACK": ["hold_up_opportunities", "retained_balls", "successful_layoffs", "followup_chances"],
    "BIKE": ["eligible_overhead_opportunities", "attempts", "success", "alternative_shot_quality"],
    "PLACE": ["comparable_shot_quality", "placed_shots", "conversion"],
    "POWER": ["comparable_shot_quality", "power_shots", "blocks", "conversion"],
    "ONE2": ["eligible_combinations", "successful_one_twos", "space_gain"],
    "KILL": ["through_ball_opportunities", "chance_creation", "turnovers"],
    "ROUND": ["one_on_one_opportunities", "successful_rounding", "conversion"],
    "FKLONG": ["comparable_direct_free_kicks", "distance", "angle", "goals"],
    "FKPOWER": ["comparable_direct_free_kicks", "distance", "angle", "shot_type", "goals"],
    "CURL": ["comparable_shots", "shot_type", "conversion"],
    "DRIB": ["dribble_opportunities", "successful_dribbles", "turnovers"],
    "DEEP": ["drop_opportunities", "receipts", "followup_chances"],
    "EARLY": ["comparable_cross_opportunities", "cross_timing", "completion", "chance_creation"],
}
UNKNOWN = {"DATA", "SCOPE", "ALIAS", "TOOL", "CAUSE", "LIMIT", "EVIDENCE"}
SIGNS = {"+": "beneficial_hypothesis", "-": "harmful_hypothesis", "~": "mixed_hypothesis"}


class GateError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def fail(code, message):
    raise GateError(code, message)


class Binding:
    """Trusted host context; aliases never expose native IDs in this protocol.
    Evidence entries contain scope, revision, status and known subject aliases.
    The host assigns fresh scope tokens per accepted career/revision and maps
    aliases to scoped IDs. This QA prototype does not implement that adapter.
    """
    def __init__(self, scope, revision, aliases, evidence=None, demo=False):
        if not isinstance(scope, str) or not SCOPE_RX.fullmatch(scope):
            fail("E_BIND_SCOPE", "Ungültiger hostseitiger Scope-Token")
        if not isinstance(revision, str) or not REV_RX.fullmatch(revision):
            fail("E_BIND_SCOPE", "Ungültiger hostseitiger Revisionsschlüssel")
        if not isinstance(aliases, dict):
            fail("E_BIND_ALIAS", "Alias-Allowlist muss Objekt sein")
        fixed = {}
        for alias, kind in aliases.items():
            if not isinstance(alias, str) or not ALIAS_RX.fullmatch(alias) or kind != PREFIX[alias[0]]:
                fail("E_BIND_ALIAS", "Alias und Entitätstyp passen nicht zusammen")
            fixed[alias] = kind
        checked = {}
        if evidence is not None and not isinstance(evidence, dict):
            fail("E_BIND_EVIDENCE", "Ledger muss Objekt sein")
        for ref, row in (evidence or {}).items():
            if not isinstance(ref, str) or not EVIDENCE_RX.fullmatch(ref) or not isinstance(row, dict):
                fail("E_BIND_EVIDENCE", "Ungültiger Ledger-Eintrag")
            if row.get("scope") != scope or row.get("revision") != revision:
                fail("E_BIND_EVIDENCE", "Beleg gehört zu anderem Scope oder Revision")
            if row.get("status") not in ("BELEGT", "BERECHNET", "OFFEN"):
                fail("E_BIND_EVIDENCE", "Ungültiger Ledger-Status")
            subs = row.get("subjects")
            if not isinstance(subs, list) or not subs or not all(isinstance(s, str) and s in fixed for s in subs):
                fail("E_BIND_EVIDENCE", "Ledger-Bezug fehlt in gebundener Alias-Allowlist")
            checked[ref] = MappingProxyType({"scope": scope, "revision": revision,
                                             "status": row["status"], "subjects": tuple(subs)})
        self.scope, self.revision = scope, revision
        self.aliases, self.evidence = MappingProxyType(fixed), MappingProxyType(checked)
        self.demo = bool(demo)


def _alias(s, bound):
    if s not in bound.aliases:
        fail("E_ALIAS", "Unbekannter Alias in diesem Scope: " + s[:10])
    return bound.aliases[s]


def _metric(metric, kind):
    spec = METRICS.get(metric)
    if not spec:
        fail("E_METRIC", "Unbekannte Metrik: " + metric[:20])
    if kind not in spec[0].split():
        fail("E_TYPE", "Metrik für diesen Entitätstyp nicht erlaubt")
    return spec[1]


def _refs(refs, subject, bound):
    if not 1 <= len(refs) <= 3 or len(set(refs)) != len(refs):
        fail("E_EVIDENCE", "Ein bis drei verschiedene Ledger-Belege erforderlich")
    for ref in refs:
        if ref not in bound.evidence:
            fail("E_EVIDENCE", "Beleg-ID nicht im gebundenen Ledger: " + ref[:10])
        if bound.evidence[ref]["status"] == "OFFEN":
            fail("E_EVIDENCE", "Offener Eintrag ist kein Stützbeleg")
    if not any(subject in bound.evidence[x]["subjects"] for x in refs):
        fail("E_EVIDENCE", "Keiner der Belege gehört zur betroffenen Entität")
    return list(refs)


def _parse(command, bound):
    if not isinstance(command, str) or not 1 <= len(command.encode("utf-8")) <= MAX_BYTES:
        fail("E_LENGTH", "Befehl muss 1 bis 160 UTF-8-Bytes umfassen")
    # Canonical ASCII syntax, single spaces; no free text or arbitrary functions.
    if not re.fullmatch(r"@[A-Z0-9]+(?: [A-Z0-9_+?~\-]+){2,7}", command, re.ASCII):
        fail("E_SYNTAX", "Nur kanonische Einzeilenbefehle der LEO-FM-Sprache erlaubt")
    header, action, *args = command.split(" ")
    scope = header[1:]
    if not SCOPE_RX.fullmatch(scope):
        fail("E_SCOPE", "Ungültiger Scope-Token")
    if scope != bound.scope:
        fail("E_SCOPE", "Scope stimmt nicht mit aktiver Revision überein")
    if action == "F" and len(args) == 2:
        alias, metric = args
        kind = _alias(alias, bound)
        unit = _metric(metric, kind)
        return "READ_METRIC", {"alias": alias, "entity_type": kind, "metric": metric, "unit": unit,
                               "require_context": ["career", "snapshot", "scope", "time_window", "unit", "coverage"]}
    if action == "C" and len(args) == 3:
        a, b, metric = args
        ka, kb = _alias(a, bound), _alias(b, bound)
        if a == b or ka != kb:
            fail("E_TYPE", "Vergleich verlangt zwei verschiedene Aliase desselben Entitätstyps")
        unit = _metric(metric, ka)
        if metric in {"DATE", "PA"}:
            fail("E_TYPE", "Diese Metrik ist kein freigegebener numerischer Vergleich")
        return "COMPARE_METRIC", {"left": a, "right": b, "entity_type": ka, "metric": metric, "unit": unit,
                                  "require_context": ["same_scope", "same_unit", "comparable_time_window",
                                                      "same_metric_definition", "coverage", "denominator_if_rate"]}
    if action == "H" and 4 <= len(args) <= 6:
        alias, topic, sign, *refs = args
        kind = _alias(alias, bound)
        if topic not in HYPOTHESES or sign not in SIGNS:
            fail("E_HYPOTHESIS", "Unbekannter Hypothesentyp oder Richtung")
        if topic in PLAYER_HYP and kind != "PLAYER":
            fail("E_TYPE", "Hypothese verlangt einen Spieler-Alias")
        return "HYPOTHESIS_PROPOSAL", {"alias": alias, "entity_type": kind, "topic": topic,
                                       "direction": SIGNS[sign], "evidence_ids": _refs(refs, alias, bound),
                                       "review": "PENDING_HUMAN_SEMANTIC_REVIEW",
                                       "require_countercheck": True}
    if action == "P" and len(args) == 2:
        alias, perk = args
        if _alias(alias, bound) != "PLAYER":
            fail("E_TYPE", "Perk-Untersuchung verlangt einen Spieler-Alias")
        if perk not in PERKS:
            fail("E_PERK", "Unbekannter Perk-Code")
        return "PERK_INVESTIGATION_PLAN", {"alias": alias, "perk": perk,
                                            "candidate_measurements": list(PERKS[perk]),
                                            "needs_availability_check": True,
                                            "measure_behavior_success_and_value_separately": True,
                                            "effect_established": False}
    if action == "?" and len(args) == 1:
        if args[0] not in UNKNOWN:
            fail("E_UNKNOWN", "Nichtwissen-Grund nicht zugelassen")
        return "ABSTAIN", {"reason": args[0], "recommendation": None}
    fail("E_ACTION", "Unbekannter Befehl oder falsche Argumentanzahl")


def compile_plan(command, binding):
    """Pure parser and validated plan; no tool adapters are invoked."""
    common = {"schema": SCHEMA, "model_started": False, "data_read": False,
              "dispatch_executed": False, "production_writes": False,
              "adapter_connected": False, "publishable": False}
    if not isinstance(binding, Binding):
        return {**common, "ok": False, "status": "REJECTED", "code": "E_BIND_SCOPE",
                "reason": "Kein gültiger hostseitiger Scope"}
    common.update(scope=binding.scope, revision=binding.revision, demo_only=binding.demo)
    try:
        action, params = _parse(command, binding)
    except GateError as exc:
        return {**common, "ok": False, "status": "REJECTED", "code": exc.code, "reason": str(exc)}
    status = "ABSTAINED" if action == "ABSTAIN" else "VALIDATED_PLAN_NOT_EXECUTED"
    return {**common, "ok": True, "status": status, "command": command, "action": action,
            "params": params, "reason": "Syntax und gebundene Referenzen geprüft; keine echte Datenabfrage oder Modellantwort."}


def _literals(values):
    return " | ".join(json.dumps(x, ensure_ascii=True) for x in sorted(values))


def grammar_for(binding):
    """Generate GBNF from trusted binding, no model start; parser stays authoritative."""
    if not isinstance(binding, Binding):
        fail("E_BIND_SCOPE", "Kein gültiger Scope für Grammatik")
    roots = ["unknown"]
    rules = ['unknown ::= "? " (' + _literals(UNKNOWN) + ')']
    if binding.aliases:
        rules.append("alias ::= " + _literals(binding.aliases))
        rules.append("metric ::= " + _literals(METRICS))
        rules.append('fact ::= "F " alias " " metric')
        if len(binding.aliases) >= 2:
            rules.append('comparison ::= "C " alias " " alias " " metric')
            roots.append("comparison")
        roots.append("fact")
        players = [a for a, t in binding.aliases.items() if t == "PLAYER"]
        if players:
            roots.append("perk")
            rules.append("player ::= " + _literals(players))
            rules.append('perk ::= "P " player " " (' + _literals(PERKS) + ')')
        refs = [r for r, v in binding.evidence.items() if v["status"] != "OFFEN"]
        if refs:
            rules.append("ref ::= " + _literals(refs))
            rules.append('hypothesis ::= "H " alias " " (' + _literals(HYPOTHESES) +
                         ') " " ("+" | "-" | "~") " " ref (" " ref)? (" " ref)?')
            roots.append("hypothesis")
    return 'root ::= "@' + binding.scope + ' " (' + " | ".join(roots) + ')\n' + "\n".join(rules) + "\n"


def _cli_binding(ns):
    aliases = {}
    if ns.aliases:
        for part in ns.aliases.split(","):
            a, sep, k = part.partition(":")
            if not sep or a in aliases:
                fail("E_BIND_ALIAS", "Alias-Allowlist im Format P1:PLAYER,P2:PLAYER")
            aliases[a] = k
    evidence = {}
    # Explicit demo entries only, never production evidence. R1:P1 syntax.
    if ns.evidence:
        for part in ns.evidence.split(","):
            ref, sep, sub = part.partition(":")
            subs = [sub] if sep else list(aliases)
            if ref in evidence:
                fail("E_BIND_EVIDENCE", "Doppelte Demo-Beleg-ID")
            evidence[ref] = {"scope": ns.scope, "revision": ns.revision,
                             "status": "BELEGT", "subjects": subs}
    return Binding(ns.scope, ns.revision, aliases, evidence, demo=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--command")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--revision", default="DEMO")
    parser.add_argument("--aliases", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--grammar", action="store_true")
    ns = parser.parse_args()
    if ns.command is None and not ns.grammar:
        parser.error("--command oder --grammar erforderlich")
    try:
        binding = _cli_binding(ns)
        if ns.grammar:
            result = {"schema": SCHEMA, "status": "GBNF_PREVIEW_NOT_RUNTIME_TESTED",
                      "grammar": grammar_for(binding), "demo_only": True, "model_started": False,
                      "dispatch_executed": False}
        else:
            result = compile_plan(ns.command, binding)
    except GateError as exc:
        result = {"schema": SCHEMA, "ok": False, "status": "REJECTED",
                  "code": exc.code, "reason": str(exc), "demo_only": True,
                  "model_started": False, "data_read": False, "dispatch_executed": False,
                  "production_writes": False, "adapter_connected": False, "publishable": False}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

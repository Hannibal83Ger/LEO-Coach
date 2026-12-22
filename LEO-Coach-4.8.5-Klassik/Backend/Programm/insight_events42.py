"""Conservative post-match evidence projection, not a reader or capture.

All coordinates are normalized to the acting side's attacking direction.
Never infer pass height, shooting technique, possession or player identity.
"""
from collections import Counter, defaultdict
from leo_team_windows import project

SIDES = ("own", "other")
BODY = {"kopf": "Kopf", "fuss": "Fuß"}
HEIGHT = {"flach": "Flach", "hoch": "Hoch", "halbhoch": "Halbhoch"}

def confirmed(mapping, value):
    return mapping.get(value.strip().casefold()) if isinstance(value, str) else None

def integer(value, low, high):
    return value if type(value) is int and low <= value <= high else None

def raw_id(kind, row):
    return integer(row.get("event" if kind == "Schuss" else "id"), 0, 100000)

def enrich(out, source):
    out.update(event_id=raw_id(out["kind"], source),
               second=integer(source.get("second"), 0, 59),
               added=integer(source.get("added"), 0, 40),
               period_end=integer(source.get("period_end"), 45, 120),
               subtype=confirmed(BODY, source.get("body")) if out["kind"] == "Schuss" else None,
               pass_height=confirmed(HEIGHT, source.get("height")) if out["kind"] in ("Pass", "Flanke") else None)
    if type(source.get("on_target")) is bool:
        out["on_target"] = source["on_target"]
    return out

def _projection(game, side, groups):
    passes, crosses, shots, actions = (rows or [] for rows in groups)
    names = (game.get("event_players") or {}).get(side) or {}
    projected = project({"event_players": {"own": names}}, passes, crosses, shots, actions)
    return list(zip(passes + crosses + shots + actions, projected))

def enrich_existing(rows, passes, crosses, shots, actions):
    sources = passes + crosses + shots + actions
    if len(rows) == len(sources):
        return [enrich(p, r) for p, r in zip(rows, sources)]
    return rows

def sections(game, side):
    retained = game.get("retained_events") or {}
    def part(obj, s):
        data = (obj or {}).get(s)
        return data if isinstance(data, list) else None
    return (part(retained.get("passes"), side), part(game.get("retained_crosses"), side),
            part(retained.get("shots"), side), part(retained.get("actions"), side))

def _unique(values):
    counts = Counter(k for k, _ in values if k is not None)
    return {k: v for k, v in values if k is not None and counts[k] == 1}

def _clock(row):
    return integer(row.get("clock"), 0, 1000000)

def _earlier(a, b):
    x, y = _clock(a), _clock(b)
    return x is not None and y is not None and x < y

def _at(touch, first, flipped=False):
    a, b = touch.get("start"), first.get("start")
    c = _clock(touch)
    return (c is not None and c == _clock(first) and isinstance(a, (list, tuple))
            and isinstance(b, (list, tuple)) and len(a) == len(b) == 2
            and all(type(x) in (float, int) and type(y) in (float, int)
                    and (x == -y if flipped else x == y) for x, y in zip(a, b))
            and type(touch.get("id")) is int and type(first.get("id")) is int
            and touch["id"] < first["id"])

def _prelude(chain, mine, theirs):
    """Only mark an exact same-tick, same-location association; not causality.

    A recovery additionally requires the same actor. A mistaken pass alone is
    never a loss, and a won aerial duel is not asserted to be a headed touch.
    """
    if not chain or chain[0][0].get("restart") != "Offenes Spiel" or type(chain[0][0].get("actor")) is not int:
        return None, None
    first = chain[0][0]
    own = [(a, b) for a, b in mine if a.get("actor") == first.get("actor") and _at(a, first)
           and a.get("type") in ("Ballgewinn", "Luftduell gewonnen", "Tackling gewonnen")]
    losses = [b for a, b in theirs if a.get("type") == "Ballverlust" and _at(a, first, flipped=True)]
    # An opposing loss must also have a unique, explicitly retained recovery.
    return (own[0][1] if len(own) == 1 else None,
            losses[0] if len(own) == len(losses) == 1 else None)

def _make_side(group, pairs, other_pairs, expected):
    for raw, out in pairs:
        enrich(out, raw)
    # Pass/cross ID namespace is shared in the saved timeline. Reject conflicts.
    transfers = [(raw_id(out["kind"], raw), (raw, out)) for raw, out in pairs
                 if out["kind"] in ("Pass", "Flanke") and raw.get("completed") is True]
    by_transfer = _unique(transfers)
    shot_index = _unique([(raw_id("Schuss", raw), (raw, out)) for raw, out in pairs if out["kind"] == "Schuss"])
    direct = defaultdict(list)
    for raw, projected in by_transfer.values():
        native = raw.get("shot")
        if isinstance(native, dict):
            direct[raw_id("Schuss", native)].append((raw, projected))
    mine = [(raw, out) for raw, out in pairs if out["kind"] == "Aktion"]
    # Opposite rows have already been enriched by caller.
    theirs = [(raw, out) for raw, out in other_pairs if out["kind"] == "Aktion"]
    seq = []
    for sid, (raw, shot) in shot_index.items():
        ids = raw.get("supply_ids")
        chain = []
        if (isinstance(ids, list) and ids and all(type(i) is int and i in by_transfer for i in ids)
                and len(ids) == len(set(ids))):
            candidate = [by_transfer[i] for i in ids]
            chainraw = [r for r, _ in candidate] + [raw]
            if all(type(a.get("receiver")) is int and a["receiver"] == b.get("actor") and _earlier(a, b)
                   for a, b in zip(chainraw, chainraw[1:])):
                chain = candidate
        if not chain and len(direct[sid]) == 1:
            candidate = direct[sid][0]
            transfer = candidate[0]
            if type(transfer.get("receiver")) is int and transfer["receiver"] == raw.get("actor") and _earlier(transfer, raw):
                chain = [candidate]
        if not chain:
            continue
        last, receiver = chain[-1]
        assist = receiver if shot["goal"] and raw.get("reconciled_supply") is not None \
            and raw["reconciled_supply"] == last.get("actor") and last.get("key_pass") is True else None
        recovery, loss = _prelude(chain, mine, theirs)
        seq.append(dict(kind="Torfolge" if shot["goal"] else "Direkt zum Abschluss",
                        minute=shot["minute"], shot=shot, chain=[out for _, out in chain],
                        assist=assist, recovery=recovery, loss=loss))
    seq.sort(key=lambda z: (z["minute"] or 0, z["shot"]["second"] or 0))
    shots = [out for _, out in pairs if out["kind"] == "Schuss"]
    goals = [out for out in shots if out["goal"]]
    known_counts = [len(g) if g is not None else None for g in group]
    c = dict(zip(("passes", "crosses", "shots", "actions"), known_counts))
    c.update(goals=len(goals) if c["shots"] is not None else None,
             goal_total=integer(expected, 0, 250),
             located_shots=sum(out["start"] is not None for out in shots) if c["shots"] is not None else None,
             shots_xg=sum(out["xg"] is not None for out in shots) if c["shots"] is not None else None,
             known_goal_body=sum(out["subtype"] is not None for out in goals) if c["shots"] is not None else None,
             known_pass_height=sum(out["pass_height"] is not None for _, out in pairs) if group[0] is not None or group[1] is not None else None,
             goal_sequences=sum(s["shot"]["goal"] for s in seq) if c["shots"] is not None else None,
             verified_assists=sum(s["assist"] is not None for s in seq) if c["shots"] is not None else None)
    return dict(actions=[out for _, out in pairs], sequences=seq, coverage=c)

def evidence42(game):
    groups = {side: sections(game, side) for side in SIDES}
    pairs = {side: _projection(game, side, groups[side]) for side in SIDES}
    for side in SIDES:
        for raw, out in pairs[side]:
            enrich(out, raw)
    return dict(schema=1, source="FM-Spielstandarchiv", frame="side-relative",
                own=_make_side(groups["own"], pairs["own"], pairs["other"], game.get("gf")),
                other=_make_side(groups["other"], pairs["other"], pairs["own"], game.get("ga")))

"""Narrow structural compatibility for an open FM tactics record layout.

This describes one already observed grammar, not a bypass: the unmodified
fmsave checked readers still validate complete blocks and identities.
"""
from contextlib import contextmanager
from dataclasses import replace
from threading import RLock

BUILDS={"27.2.0+2531741","27.2.1+2536568"}
VERSIONS={"0.18.4","0.20.0"}
BASE=tuple(bytes.fromhex(x) for x in ("080502","090502","0a0502"))
ADDITIONAL=bytes.fromhex("0b0502")
LOCK=RLock()

@contextmanager
def install(package):
    state={"applied":False}
    if package.__version__ not in VERSIONS:
        yield state
        return
    from fmsave import _save
    with LOCK:
        original=_save.find_tactics_layout
        def choose(schema,build):
            base=original(schema,build)
            supported=(build=="27.2.0+2531741" or (build=="27.2.1+2536568" and package.__version__=="0.20.0"))
            if (supported and schema==27 and tuple(base.taker_markers)==BASE and base.taker_list_count==10):
                state["applied"]=True
                return replace(base,taker_markers=(*BASE,ADDITIONAL))
            return base
        _save.find_tactics_layout=choose
        try:
            yield state
        finally:
            _save.find_tactics_layout=original

def phase_checks(slots):
    order=list(slots)
    valid=len(order)==11 and all(type(s.number) is int for s in order) and {s.number for s in order}==set(range(11))
    if not valid:
        raise ValueError("Invalid stored formation slot numbering")
    lookup={s.number:s.out_of_possession_position_index for s in order}
    ordered=[lookup[i] for i in range(11)]
    verified=all(type(i) is int for i in ordered) and set(ordered)==set(range(11))
    return {"without_ball_slot_map":ordered if verified else None,
            "without_ball_slot_map_complete":verified,
            "with_ball_position_rows":sum(bool(s.in_possession_positions) for s in order),
            "without_ball_position_rows":sum(bool(s.out_of_possession_positions) for s in order),
            "with_ball_named_roles":sum(bool(s.in_possession_role) for s in order),
            "without_ball_named_roles":sum(bool(s.out_of_possession_role) for s in order),
            "stored_vs_active":"stored_tactic_only_active_slot_not_proven",
            "instructions":"native_raw_codes_not_named_settings"}

"""Narrow read-only layout addition for the validated FM27 27.2 tactics section."""
from dataclasses import replace
from threading import Lock

_LOCK = Lock()
_BASE = (bytes.fromhex("080502"),bytes.fromhex("090502"),bytes.fromhex("0a0502"))
_MARKER = bytes.fromhex("0b0502")
_BUILD = "27.2.0+2531741"
_SCHEMA = 27


def layout_for(find, schema, build):
    layout = find(schema, build)
    if (schema == _SCHEMA and build == _BUILD and tuple(layout.taker_markers) == _BASE
            and layout.taker_list_count == 10):
        # The following counted lists, order marker and tactic record still
        # run through all original structural and identity checks.
        return replace(layout, taker_markers=(*_BASE, _MARKER))
    return layout


def install():
    from fmsave import _save
    with _LOCK:
        existing = _save.find_tactics_layout
        if getattr(existing, "_leo_tactics_272", False):
            return
        def compatible(schema, build):
            return layout_for(existing, schema, build)
        compatible._leo_tactics_272 = True
        _save.find_tactics_layout = compatible

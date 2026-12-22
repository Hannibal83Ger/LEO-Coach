"""Shared scope and provenance for Classic, from the published 4.0 Save snapshot."""
from pathlib import Path
import sqlite3

def club_name(doc):
    team=doc["team"]
    names={r["club_name"] for r in doc["stored_selection"]["starters"]
           if r.get("club_uid")==team.get("club_uid") and r.get("team_id")==team.get("team_id") and r.get("club_name")}
    return next(iter(names)) if len(names)==1 else None

def context(d,*,allow_unindexed=False):
    from source_plan341 import accepted
    from shadow_save4 import original
    try:
        doc=accepted(d.root)
        file=Path(doc["source"]["file"]).resolve(strict=True)
        track=getattr(d,"track",None)
        if track and Path(track).resolve()!=file:
            return None
        if not track and not allow_unindexed:
            return None
        # original() accepts only managed shadows in 4.4 or its explicit read-only ancestry.
        anchor=Path(original(file))
        if anchor==file:
            return None
        return doc,file,anchor,club_name(doc)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
        return None

def training_scope(d,team=None):
    from training_center import scope
    ctx=context(d)
    anchor=ctx[2] if ctx else getattr(d,"career_anchor",None)
    return scope(anchor,team)

def standards_scope(d):
    from training_center import scope
    ctx=context(d)
    return scope(ctx[2],ctx[3]) if ctx and ctx[3] else scope(None)

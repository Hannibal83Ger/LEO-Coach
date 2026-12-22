"""Build-specific, read-only role labels from verified LEO LAB observations."""
from functools import lru_cache
import json
from pathlib import Path

BUILD = "27.2.1+2536568"

@lru_cache(maxsize=1)
def _load():
    try:
        here=Path(__file__).parent
        raw=json.loads((here/"Rollen-LAB-FM27.json").read_bytes())
        cat=json.loads((here/"Rollen-DE.json").read_bytes())
        if raw["schema"]!="leo.fm27.role-evidence.v1" or raw["build"]!=BUILD:
            return {}
        index={}
        for row in raw["rows"]:
            role=cat[row["id"]]
            if role["phase"]!=row["phase"] or not row["evidence"]:
                return {}
            key=(row["phase"],row["mask"],int(row["role_key"],16))
            if key in index:
                return {}
            method="A/B/A2" if any(e["kind"]=="A/B/A2" for e in row["evidence"]) else "FM-Anzeige und Save"
            index[key]=dict(id=row["id"],de=role["de"],en=role["en"],build=BUILD,method=method)
        return index
    except (OSError,ValueError,TypeError,KeyError):
        return {}

def lookup(build,phase,mask,key):
    if build!=BUILD or phase not in ("mb","ob"):
        return None
    try:
        m=int(mask,16) if isinstance(mask,str) else mask
        k=int(key,16) if isinstance(key,str) else key
        v=_load().get((phase,m,k))
        return dict(v) if v else None
    except (TypeError,ValueError):
        return None

"""ASTRA 0.3: team setting hypotheses, never confirmed values."""
import functools
import json
from pathlib import Path

BUILD="27.2.1+2536568"
HERE=Path(__file__).resolve().parent

@functools.lru_cache(maxsize=1)
def catalogue():
    return json.loads((HERE/"astra03-team-candidates.json").read_bytes())["groups"]

def team_bytes(t):
    fields=t["display"]["team_instruction_values_by_offset"]
    nums={x["offset"]:x["value"] for x in fields}
    if len(fields)!=19 or set(nums)!=set(range(19)) or any(type(v) is not int or not 0<=v<=255 for v in nums.values()):
        raise ValueError("Keine bestätigte Länge des Taktik-Rohblocks.")
    return bytes(nums[n] for n in range(19))

def hypotheses(t, build):
    if build!=BUILD:return []
    flag=int.from_bytes(team_bytes(t)[6:17],"little")
    out=[]
    for group in catalogue():
        candidates=[(bit,title) for bit,title in group["choices"] if flag & (1<<bit)]
        out.append({"phase":group["phase"], "group":group["id"], "title":group["title"],
                    "confirmed_value":None, "bits":[c[0] for c in candidates],
                    "candidate":candidates[0][1] if len(candidates)==1 else None,
                    "candidates":[title for _, title in candidates],
                    "experimental":True, "badge":"Testzuordnung", "source":"Astra 0.3 / FMMatchLens",
                    "status":"hypothesis" if len(candidates)==1 else ("ambiguous" if candidates else "unknown")})
    return out

def display_label(entry):
    value=" / ".join(entry["candidates"])
    if entry["status"]=="ambiguous": value+=" (mehrere Bits gesetzt)"
    return value

"""Read-only tactics catalog and optional FMMatchLens match-state adapter.

The catalogue/lookup model is derived from FMMatchLens's MIT-published definitions.
This never installs or operates a game plugin and never sends an FM command.
"""
import base64
from functools import lru_cache
import http.client
import json
from pathlib import Path
import re

ROLE_KEY_MASK=0xfffffffbf91fffff
MAX=1_500_000

@lru_cache(maxsize=1)
def catalog():
    return json.loads(Path(__file__).with_name("data").joinpath("anweisungen-fm27.json").read_text(encoding="utf-8"))

def groups(family,phase):
    return [g for g in catalog()["groups"] if g["family"]==family and g["phase"]==phase]

def require_hex(s):
    if not isinstance(s,str) or not re.fullmatch(r"[a-fA-F0-9]{1,16}",s):
        raise ValueError("Keine eindeutige Rollenmaske")
    return int(s,16)

def raw_bits(data):
    if isinstance(data,str):
        return base64.b64decode(data,validate=True)
    if isinstance(data,list) and len(data)<=128 and all(type(v) is int and 0<=v<=255 for v in data):
        return bytes(data)
    raise ValueError("Keine bekannte Bytefolge")

def player_policy(phase,mask,duty,choice):
    if type(choice) is not int or not 1<=choice<=42:
        return None
    data=catalog()["policy"]
    try:
        index=data["positions"].index(mask)
        table=data["inPossession" if phase=="ip" else "outOfPossession"]
        row=data["rows"][table[f"{require_hex(duty):X}"]]
        return int(data["states"][row[index]][choice-1])
    except (ValueError,TypeError,KeyError,IndexError):
        return None

def team_state(configuration):
    """Distinguish a unique non-bit default from unavailable/ambiguous settings."""
    data=raw_bits(configuration["teamInstructions"])
    if not 10<=len(data)<=32:raise ValueError("Unerwartete Größe der Teamoptionen")
    flags=int.from_bytes(data,"little")
    applied={}
    for phase in ("ip","oop"):
        for g in groups("team",phase):
            active=[c for c in g["choices"] if c["bit"] is not None and flags & (1<<c["bit"])]
            defaults=[c for c in g["choices"] if c["bit"] is None]
            key=g["group"]
            if len(active)==1:
                applied[key]={"label":active[0]["title"],"id":active[0]["id"],"state":"Aktiv im Match"}
            elif len(active)>1:
                applied[key]={"label":" / ".join(c["title"] for c in active),"state":"Mehrere aktive Optionen"}
            elif len(defaults)==1:
                applied[key]={"label":defaults[0]["title"],"id":defaults[0]["id"],"state":"Standard ohne gesetztes Bit"}
    return applied

def slot_state(slot,phase):
    """Explicit and role-forced position instructions; never resolves personal UID aliases."""
    duty=require_hex(slot["roleDuty"])
    matching=[]
    explicit_source=slot.get("instructions")
    if explicit_source is not None:
        if not isinstance(explicit_source,list) or len(explicit_source)>80:raise ValueError("Unbekannte Slot-Daten")
        matching=[r for r in explicit_source if require_hex(r["roleKey"])==(duty&ROLE_KEY_MASK)]
    flags=require_hex(matching[0]["bits"]) if len(matching)==1 else None
    out={}
    for g in groups("player",phase):
        forced=[];applied=[];statuses={}
        for c in g["choices"]:
            i=c["id"]
            policy=player_policy(phase,slot["positionMask"],slot["roleDuty"],i)
            if i and policy is not None:statuses[str(i)]=policy
            if policy==3:forced.append(c)
            if i and flags is not None and flags & (1 << i):applied.append(c)
        chosen=applied or forced
        if chosen:
            out[g["group"]]={"status": "Explizit gesetzt" if applied else "Durch Rollenregel vorgegeben",
                               "labels":[c["title"] for c in chosen],"policy":statuses}
        elif statuses:
            out[g["group"]]={"status":"Nicht explizit bestätigt","labels":[],"policy":statuses}
    return out

def decoded_match(meta,frame,club,current_date=None):
    if type(club) is not int or club<=0 or not meta or not frame:
        raise ValueError("Kein auswertbarer Match-Schnappschuss.")
    if not isinstance(meta.get("matchId"),str) or meta["matchId"]!=frame.get("matchId"):
        raise ValueError("FM ist gerade zwischen zwei Partien.")
    match_date=meta.get("matchDate")
    if current_date and match_date and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",match_date) and match_date!=current_date:
        raise ValueError("Der Match-Schnappschuss ist vom falschen Spieltag.")
    sides=[side for side in ("home","away") if (meta.get(side) or {}).get("clubUid")==club and
           ((meta.get(side) or {}).get("manager") or {}).get("isHumanControlled") is True]
    if len(sides)!=1:
        raise ValueError("Matchdaten gehören nicht eindeutig zu deinem Verein.")
    match_side=(frame.get("tactics") or {}).get(sides[0]) or {}
    config=match_side.get("processing")
    if not config:
        raise ValueError("FMMatchLens hat noch keine aktive Match-Taktik erfasst.")
    result={"source":"FMMatchLens · Match-Iststand","tick":frame.get("tick"),
            "captured_ms":(frame.get("tactics") or {}).get("capturedUnixMilliseconds"),
            "date":match_date,"team":team_state(config),"slots":{},"personal":{}}
    for phase,key in (("ip","inPossession"),("oop","outOfPossession")):
        values=config.get(key)
        if not isinstance(values,list) or len(values)!=11:
            continue
        def read(row):
            try:return {"mask":row["positionMask"],"groups":slot_state(row,phase)}
            except (ValueError,KeyError,TypeError):return None
        result["slots"][phase]=[read(row) for row in values]
        # Personal overrides contain native person keys without a proven name/UID join.
        result["personal"][phase]=len(config.get(key+"Overrides") or [])
    return result

def capture(club,current_date=None):
    conn=http.client.HTTPConnection("127.0.0.1",16726,timeout=2.5)
    def grab(route):
        conn.request("GET",route,headers={"Accept":"application/json","Connection":"close"})
        ans=conn.getresponse()
        if ans.status!=200:raise ValueError("Die lokale Match-Quelle ist nicht erreichbar.")
        raw=ans.read(MAX+1)
        if len(raw)>MAX:raise ValueError("Der lokale Match-Schnappschuss ist größer als erwartet.")
        return json.loads(raw)
    try:
        meta=grab("/api/match/meta")
        frame=grab("/api/match/current")
        return decoded_match(meta,frame,club,current_date)
    except (OSError,http.client.HTTPException):
        raise ValueError("Kein FMMatchLens-Matchfeed. Der normale Live-Leser liefert weiterhin Formation und Rollen.")
    except (KeyError,IndexError,TypeError,AttributeError,json.JSONDecodeError):
        raise ValueError("Die Matchquelle liefert kein kompatibles Taktikformat.")
    finally:
        conn.close()

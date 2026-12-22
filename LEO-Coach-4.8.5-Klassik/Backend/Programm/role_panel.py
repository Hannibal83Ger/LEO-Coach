"""FM27 phase roles. Scores compare available attributes, not the FM engine rating."""
import json,re
from pathlib import Path
from functools import lru_cache
from astra_roles.rollenhilfe import translate

ALL_POS="Alle Positionen"
NO_ROLE="Keine Rolle gewählt"
POSITIONS={
 "gk":"TW · Torwart","sw":"SW · Libero (Position)",
 "dl":"LV · Linksverteidiger","dc":"IV · Innenverteidiger","dr":"RV · Rechtsverteidiger",
 "wbl":"LWB · Linker Schienenspieler","wbr":"RWB · Rechter Schienenspieler",
 "dm":"DM · Defensives Mittelfeld","ml":"LM · Linkes Mittelfeld","mc":"ZM · Zentrales Mittelfeld","mr":"RM · Rechtes Mittelfeld",
 "aml":"LA · Linksaußen","amc":"OM · Offensives Mittelfeld","amr":"RA · Rechtsaußen",
 "stc":"ST · Sturm",
}
CODES={**{p:p for p in POSITIONS},"tw":"gk","lv":"dl","iv":"dc","rv":"dr","wb l":"wbl","lwb":"wbl","rwb":"wbr",
       "lm":"ml","zm":"mc","cm":"mc","rm":"mr","la":"aml","om":"amc","ra":"amr","st":"stc","cf":"stc"}
@lru_cache(maxsize=1)
def catalog():
    rows=json.loads(Path(__file__).with_name("data").joinpath("fm27-rollen.json").read_text(encoding="utf-8"))["roles"]
    return {(r["phase"],r["key"]):r for r in rows}

def label(r):return translate(r["phase"],r["name"]) or r.get("name_de") or "Rolle nicht übersetzt"

def localized(phase,raw):
    if not raw:return None
    formatted=raw.casefold()
    return next((label(r) for (p,k),r in catalog().items() if p==phase and
                 formatted in (r["name"].casefold(),label(r).casefold(),(r.get("name_de") or "").casefold(),k.casefold())),
                "Rolle nicht zugeordnet")

def choices(phase,pos):
    return {label(r):k for (pitch,k),r in sorted(catalog().items(),key=lambda it:label(it[1]).casefold())
            if phase==pitch and (not pos or pos in r["positions"])}

@lru_cache(maxsize=512)
def natural(v):
    found=set()
    # Folder reader writes single normalized codes, separated by slashes. Also accept
    # compact exports such as D (LC), M (C) and AM (RL).
    for t in re.split(r"[/,;|]+",(v or "").casefold()):
        t=t.strip()
        if t in CODES:found.add(CODES[t]);continue
        m=re.fullmatch(r"(wb|dm|am|d|m|st)\s*\(([lrc]{1,3})\)",t)
        if m:
            prefix,sides=m.groups()
            for side in sides:
                p=prefix+side if prefix not in ("dm","st") else "dm" if prefix=="dm" else "stc"
                if p in POSITIONS:found.add(p)
    return frozenset(found)

def key(s):return re.sub(r"[^a-z0-9]","",str(s).casefold())

def attributes(raw):
    try:
        vals=json.loads(raw)
        out={}
        for k,x in vals:
            q=int(x) if type(x)==int or (isinstance(x,str) and x.isdigit()) else None
            if q is not None and 1<=q<=20:out[key(k)]=q
        return out
    except (ValueError,TypeError):return {}

@lru_cache(maxsize=100)
def weights(phase,k):
    r=catalog().get((phase,k))
    if not r:return (),{}
    from role_priority472 import weights as priority
    core=priority(phase,k)
    support={key(a):1 for a in r["preferred_attributes"]}|{key(a):2 for a in r["key_attributes"]}
    support={a:w for a,w in support.items() if a not in core}
    total=sum(core.values())
    w={a:65*v/total for a,v in core.items()}
    w.update({a:35*v/sum(support.values()) for a,v in support.items()} if support else {})
    return tuple(core),w

def fit(attrs,phase,k):
    keys,w=weights(phase,k)
    n=sum(x in attrs for x in keys)
    found={a:v for a,v in w.items() if a in attrs}
    if not keys or n!=len(keys) or not found:return None
    return sum(attrs[a]*v for a,v in found.items())/sum(found.values())

def eligible(p,phase,k,pos):
    r=catalog().get((phase,k))
    if not r:return False
    return (pos in r["positions"] and pos in p) if pos else bool(p.intersection(r["positions"]))

def score(raw,positions,pos,ip,oop):
    seen=natural(positions)
    if pos and pos not in seen:return None
    picked=[(p,k) for p,k in (("ip",ip),("oop",oop)) if k]
    if not picked:return 0.0
    if not all(eligible(seen,p,k,pos) for p,k in picked):return None
    a=attributes(raw)
    vals=[fit(a,p,k) for p,k in picked]
    if None in vals:return None
    return round(sum(vals)/len(vals),3)

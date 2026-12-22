"""Decode typed *rendered* Data Hub values, not match ticks or event records.

Schema compatible with sample exports from CallumVass/fm-moneyball. This is a
reader; it does not install a producer, click game screens, or fetch network data.
"""
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

MAX_BYTES=2_000_000
TABS = {
    "Goals":"goals","Tore":"goals","Assists":"assists","Vorlagen":"assists","Positions":"positions",
    "Spielpositionen":"positions","GeneralPerformance":"general","TeamAttacking":"attack",
    "TeamDefending":"defence","KeyFindings":"findings","Schlüsselerkenntnisse":"findings",
}
SIDES={"Scoring":"own","Abschluss":"own","Conceding":"other","Gegentore":"other"}
COUNTS={"Goal Types":"goal_types","Torarten":"goal_types","Assist Types":"assist_types","Vorlagenart":"assist_types"}
END={"Summary","Zusammenfassung","Goal Times","Torverteilung"}
CONTROLS={"navigation-tab-title-text","RangeText","LabelText","ValueText"}


def numeric(text,locale):
    s=text.strip().replace("\u00a0"," ").replace("−","-").removesuffix("%").strip()
    if locale not in ("de","en"):raise ValueError("Keine bestätigte FM-Anzeigesprache.")
    if not re.fullmatch(r"[+-]?[0-9]+(?:[.,][0-9]+)?",s):return None
    sep="," if locale=="de" else "."
    if ("." if sep=="," else ",") in s:return None
    return float(s.replace(sep,".")) if sep in s else int(s)


def view(blob,language="de"):
    if not isinstance(blob,dict):raise ValueError("Kein Data-Hub-Panel.")
    label=TABS.get(blob.get("label"))
    items=blob.get("items")
    if label is None or not isinstance(items,list) or len(items)>6000:
        raise ValueError("Kein bekanntes Data-Hub-Panel.")
    if language not in ("en","de"):raise ValueError("Keine bestätigte FM-Anzeigesprache.")
    try:exported=datetime.fromisoformat(blob["exportedAt"]).isoformat()
    except (ValueError,TypeError,KeyError):raise ValueError("Zeitpunkt des Panel-Lesens fehlt.") from None
    rows=[]
    for item in items:
        if not isinstance(item,dict):raise ValueError("Ungültige Data-Hub-Zeile.")
        k=item.get("name","");s=item.get("text","")
        if not isinstance(k,str) or not isinstance(s,str):raise ValueError("Ungültiges Data-Hub-Textfeld.")
        rows.append((k,s.strip()))
    out={"source":"rendered-game-ui","captured":exported,"part":label,
         "scope_kind":"displayed_report","match_id":None,"teams":{},"stats":[],"note":[]}
    sides=defaultdict(list);side=None
    for k,s in rows:
        if s in SIDES and k not in CONTROLS:
            side=SIDES[s]
        elif side is not None:
            sides[side].append((k,s))
    # Stable element names for comparisons. Do not mix values from two cards.
    if label in ("general","attack","defence"):
        for i in range(len(rows)-2):
            (a,x),(b,y),(c,tag)=rows[i:i+3]
            if (a,b,c)!=("subject_Value","comparison_Value","Label") or not tag:continue
            val,mean=numeric(x,language),numeric(y,language)
            if val is not None or mean is not None:
                out["stats"].append({"name":tag,"value":val,"league_average":mean,"display":[x,y]})
    for key,vals in sides.items():
        dest=out["teams"].setdefault(key,{})
        for i,(k,s) in enumerate(vals):
            if k=="RangeText" and i and label=="goals":
                n=numeric(vals[i-1][1],language)
                if type(n) is int and n>=0:dest.setdefault("goal_time_bins",{})[s]=n
            if k=="LabelText" and i+1<len(vals) and vals[i+1][0]=="ValueText" and label=="positions":
                n=numeric(vals[i+1][1],language)
                if type(n) is int and n>=0:dest.setdefault("scoring_positions",{})[s]=n
            field=COUNTS.get(s)
            if field is None or (label,field) not in (("goals","goal_types"),("assists","assist_types")):continue
            group={}
            for j in range(i+1,len(vals)-1,2):
                typ=vals[j][1];raw=vals[j+1][1]
                if not typ or typ in END or vals[j][0] in CONTROLS:break
                n=numeric(raw,language)
                if type(n) is not int or n<0 or typ in group:break
                group[typ]=n
            if group:dest[field]=group
        # Preserve on-screen summary and filters, without pretending to have the underlying event ID.
        notes=[t for _,t in vals if re.search(r"games|partien|spielen|matches",t,re.I) and len(t)>18]
        if notes:dest["scope_text"]=notes[:12]
    if label=="findings":
        out["note"]=[s for k,s in rows if k=="PerformanceSummary" and s][:4]
    out["identification"]="Rendered totals only; no claim of individual goal, assist, team identity or historical fixture."
    return out


def load(path,language):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Data-Hub-Panel ist zu groß.")
    return view(json.loads(raw),language)

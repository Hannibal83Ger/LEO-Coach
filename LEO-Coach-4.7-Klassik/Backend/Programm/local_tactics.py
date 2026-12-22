"""Contract between the no-write Windows companion and LEO's offline tactics model."""
import json
from datetime import date
from pathlib import Path
import subprocess
import sys
import time
import role_panel as roles

POSITION = {"gk":0,"dr":2,"dl":3,"dc":4,"wbl":101,"wbr":102,"sw":103,
            "dm":7,"mr":8,"ml":9,"mc":10,"amr":11,"aml":12,"amc":13,"stc":14,"st":14}
ROLE_ALIASES = {("ip","FN"):"F9",("ip","MP"):"MPM",("oop","WM"):"WMF",
                ("oop","WCCM"):"WCM-OOP",("oop","SOCF"):"SCF",("oop","PRWB"):"PWB-OOP",
                ("oop","SWCB"):"SWD",("oop","CWCB"):"CWD"}
GUIDE = {
    "FM_BUILD_UNSUPPORTED":"Dieser FM-Build ist dem Live-Leser noch nicht bekannt.",
    "FM_CLUB_MISMATCH":"In FM ist nicht derselbe Verein wie in diesem Save geöffnet.",
    "FM_CLUB_MISSING":"Der Live-Leser konnte den Verein im Spiel nicht eindeutig verknüpfen.",
    "FM_DATE_MISSING":"Das aktuelle FM-Datum war nicht lesbar.",
    "FM_STATE_CHANGED":"FM hat während des Lesens den Stand geändert. Bitte nochmals versuchen.",
}

def role_name(phase, raw):
    if not isinstance(raw,str):
        return None
    key=ROLE_ALIASES.get((phase,raw.upper()),raw.upper())
    rec=roles.catalog().get((phase,key)) or roles.catalog().get((phase,key+"-"+phase.upper()))
    return rec["name"] if rec else None

def collect(team):
    if sys.platform!="win32":
        raise ValueError("Der Live-Leser läuft nur auf Windows.")
    exe=Path(__file__).with_name("leo-live.exe")
    if not exe.is_file():
        raise ValueError("Der Live-Leser fehlt in dieser Installation.")
    gid=team.get("game_id")
    if type(gid) is not int or not 1<=gid<2**32:
        raise ValueError("Die Vereins-ID fehlt im Save. Live-Daten werden nicht vermischt.")
    try:
        job=subprocess.run([str(exe),str(gid)],stdin=subprocess.DEVNULL,capture_output=True,timeout=45,
                           creationflags=0x08000000,check=False)
    except subprocess.TimeoutExpired as e:
        raise ValueError("FM hat nicht rechtzeitig geantwortet. Warte, bis der Spielstand vollständig geladen ist.") from e
    if job.returncode:
        err=job.stderr[:8000].decode("utf-8","replace")
        for code,message in GUIDE.items():
            if code in err:
                raise ValueError(message)
        raise ValueError("Keine lesbare Live-Taktik. Öffne in FM den geladenen Spielstand und die Taktikansicht.")
    if len(job.stdout)>256_000:
        raise ValueError("Der Live-Leser lieferte unerwartet viele Daten.")
    try:
        return snapshot(team,json.loads(job.stdout))
    except (ValueError,TypeError,KeyError,AttributeError) as e:
        raise ValueError("Der Live-Leser hat keine eindeutig zuordenbare Formation geliefert.") from e

def snapshot(team,payload):
    """Never infer roles or assignments; link a live player only on exact UID and name."""
    if payload["schema"]!=1 or payload["clubUid"]!=team["game_id"]:
        raise ValueError("Identität")
    stamp=date.fromisoformat(payload["date"]).isoformat()
    plans=[]
    for row in payload["tactics"][:6]:
        slots=row["slots"]
        if len(slots)!=11 or {q["index"] for q in slots}!=set(range(11)):
            continue
        if not all(q.get("ip") in POSITION and q.get("oop") in POSITION for q in slots):
            continue
        nodes=[];picks=[]
        for q in sorted(slots,key=lambda item:item["index"]):
            i=q["index"]
            # The companion returns the defending position already aligned to the same player.
            info={"number":i,"defend":i}
            for phase in ("ip","oop"):
                info[phase]={"codes":[POSITION[q[phase]]],"mask":0,"role":role_name(phase,q.get(phase+"Role"))}
            nodes.append(info)
            name=q.get("name")
            uid=q.get("uid")
            if type(uid) is int and isinstance(name,str) and 1<=len(name)<=180:
                hit=team["live_players"].get(str(uid))
                rowid=hit[0] if hit and hit[1]==name else None
                picks.append({"slot":i,"bench":False,"name":name,"n":rowid})
        plans.append({"index":len(plans),"name":f"Live-Formation {len(plans)+1}","style":None,
                      "mentality":None,"slots":nodes,"live_picks":picks})
    if not plans:
        raise ValueError("Keine vollständige Formation")
    fitness={}
    repeated=set()
    payload_health=payload.get("fitness")
    if isinstance(payload_health,list):
        for row in payload_health[:300]:
            if not isinstance(row,dict) or type(row.get("uid")) is not int:
                continue
            hit=team["live_players"].get(str(row["uid"]))
            if not hit or hit[1]!=row.get("name"):
                continue
            k=hit[0]
            if k in fitness:repeated.add(k)
            bounds={"condition":(0,10000),"sharpness":(0,10000),"jadedness":(-1000,20000),
                    "injuries":(0,50),"bans":(0,30)}
            fitness[k]={}
            for field,(lo,hi) in bounds.items():
                value=row.get(field)
                if type(value) is int and lo<=value<=hi:fitness[k][field]=value
        for k in repeated:fitness.pop(k,None)
    return {"date":stamp,"plans":plans,"at_epoch":time.time(),"fitness":fitness}

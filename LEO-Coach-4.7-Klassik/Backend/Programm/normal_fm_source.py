"""Explicit import of observations from regular FM menus, never 3D/replay/save internals."""
import hashlib
import json
import math
SCHEMA="leo.fm.normal-menu.v1"
SCREENS=frozenset(("Aufstellung","Taktik: Mit Ball","Taktik: Ohne Ball","Taktik: Teamanweisungen","Taktik: Spieleranweisungen","Taktik: Standards","Data Center","Scouting","Training","Mannschaft","Verein"))
PHASES={"Taktik: Mit Ball":"Mit Ball","Taktik: Ohne Ball":"Ohne Ball"}
MAX=256*1024
def strings(x,n):
    if not isinstance(x,str) or not x.strip() or len(x)>n or any(ord(c)<32 for c in x):raise ValueError("Ungültiges Textfeld.")
    return x.strip()
def finite(x):
    return (type(x) is int and abs(x)<=10**15) or (type(x) is float and math.isfinite(x))
def scalar(x):
    if x is None or type(x) is bool or finite(x):return x
    return strings(x,240)
def score_fields(v,n):
    if not isinstance(v,dict) or len(v)>n:raise ValueError("Erwartet: Schlüssel und abgelesene Werte.")
    return {strings(k,100):scalar(x) for k,x in v.items()}
def player(v):
    if not isinstance(v,dict) or set(v)-{"slot","name","position","role","number","x","y","notes"}:raise ValueError("Spielerzeile enthält unbekannte Felder.")
    if type(v.get("slot")) is not int or not 1<=v["slot"]<=30:raise ValueError("Slot 1–30 erforderlich.")
    out={"slot":v["slot"]}
    for k in ("name","position","role","notes"):
        if k in v and v[k] is not None:out[k]=strings(v[k],130)
    if "number" in v and v["number"] is not None:
        if type(v["number"]) is not int or not 1<=v["number"]<=99:raise ValueError("Trikotnummer 1–99.")
        out["number"]=v["number"]
    if "x" in v or "y" in v:
        if not all(finite(v.get(k)) and 0<=v[k]<=1 for k in ("x","y")):raise ValueError("Für einen sichtbaren Spielfeldpunkt x und y zwischen 0 und 1 angeben.")
        out.update(x=v["x"],y=v["y"])
    if len(out)==1:raise ValueError("Ein Slot allein ist keine Beobachtung.")
    return out
def players(rows,n):
    if not isinstance(rows,list) or len(rows)>n:raise ValueError("Zu viele Spielerzeilen.")
    out=[player(v) for v in rows]
    if len({v["slot"] for v in out})!=len(out):raise ValueError("Doppelter Slot auf demselben Bildschirm.")
    return sorted(out,key=lambda x:x["slot"])
def packet(raw):
    if isinstance(raw,bytes):raw=raw.decode("utf-8-sig")
    if len(raw.encode("utf8"))>MAX:raise ValueError("Die Notiz ist zu groß.")
    def pairs(xs):
        a={}
        for k,v in xs:
            if k in a:raise ValueError("Doppelter JSON-Schlüssel.")
            a[k]=v
        return a
    x=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda k:(_ for _ in ()).throw(ValueError("Keine NaN- oder Infinity-Werte.")))
    if not isinstance(x,dict) or set(x)-{"schema","source","mode","club","game_date","observations"} or x.get("schema")!=SCHEMA or x.get("source")!="visible_fm_menu" or x.get("mode")!="outside_3d":
        raise ValueError("Nur bestätigte Beobachtungen aus dem normalen FM-Menü zulässig. Keine Save-, Live-, 3D- oder Replay-Exporte.")
    club=strings(x.get("club"),130);date=x.get("game_date")
    if date:
        from datetime import date as dt
        if not isinstance(date,str) or dt.fromisoformat(date).isoformat()!=date:raise ValueError("Datum muss JJJJ-MM-TT sein.")
    obs=x.get("observations")
    if not isinstance(obs,list) or not 1<=len(obs)<=len(SCREENS):raise ValueError("Bildschirmbeobachtungen fehlen.")
    found={}
    for o in obs:
        if not isinstance(o,dict) or set(o)-{"screen","heading","values","starters","bench","slots"}:raise ValueError("Unzulässiges Beobachtungsfeld.")
        s=o.get("screen")
        if not isinstance(s,str) or s not in SCREENS or s in found:raise ValueError("Unbekannter oder doppelt erfasster Menübildschirm.")
        one={"screen":s}
        if o.get("heading") is not None:one["heading"]=strings(o["heading"],130)
        if "values" in o and o["values"]:one["values"]=score_fields(o["values"],80)
        for k,n in (("starters",11),("bench",20),("slots",11)):
            if k not in o:continue
            if (k=="slots" and s not in PHASES) or (k!="slots" and s!="Aufstellung"):raise ValueError("Spielerbeobachtung passt nicht zum Menü.")
            if o[k]:one[k]=players(o[k],n)
        if len(one)==1:raise ValueError("Leere Menübeobachtung.")
        found[s]=one
    return {"schema":SCHEMA,"source":"visible_fm_menu","mode":"outside_3d","club":club,"game_date":date,"observations":found}
def install(d,raw):d.normal_fm_packet=packet(raw);d.normal_fm_revision=getattr(d,"normal_fm_revision",0)+1;return d.normal_fm_packet
def get(d):return getattr(d,"normal_fm_packet",None)
def clear(d):d.normal_fm_packet=None;d.normal_fm_revision=getattr(d,"normal_fm_revision",0)+1
def entries(d,screens):
    snapshot=get(d)
    if snapshot is None:return []
    return [v for k,v in snapshot["observations"].items() if k in screens]
def tactics(d):
    return entries(d,SCREENS-{"Aufstellung","Scouting","Data Center","Training","Verein","Mannschaft"})
def squad(d):return entries(d,{"Aufstellung"})
def coach(d):
    f=get(d);scope=f"fm-menu:{getattr(d,'normal_fm_revision',0)}"
    if not f:return {"_scope":scope,"Quelle":"Normales FM-Menü · außerhalb 3D","status":"Keine bestätigte Menü-Beobachtung. Keine Spielerdaten oder Zahlen behaupten."}
    return {"_scope":scope,"Quelle":"Normaler FM-Menübildschirm; manuell bestätigter Stand, keine automatische Aktualisierung.",
        "Verein":f["club"],"Datum":f["game_date"],"FM-Menübeobachtungen":list(f["observations"].values()),
        "Datenregel":"Nur vorliegende Beobachtungen zitieren; unbekannte Werte, Rollen, Formationen oder Einstellungen nie ergänzen."}
def endpoint(d,name):
    f=get(d)
    if f is None:return 503,{"error":"normal_fm_menu_source_unavailable"}
    parts=squad(d) if name=="squad" else tactics(d)
    if not parts:return 503,{"error":"normal_fm_menu_screen_unavailable","source":f["source"]}
    return 200,{"source":f["source"],"mode":f["mode"],"club":f["club"],"date":f["game_date"],"observations":parts}


"""Read the verified historical Fortuna export without feeding the live menu API."""
from datetime import date
import ctypes
import functools
import json
from pathlib import Path
import xml.etree.ElementTree as ET

EXPORT=Path(__file__).with_name("local-tactic-reference.json")
MANIFEST=Path.home()/"Football Manager 27"/"appxmanifest.xml"
EXPECTED=None # Local reference must be explicitly configured and verified.
LAYOUT={
    "GOALKEEPER":(.50,.90),"DEFENDER_RIGHT":(.82,.73),"DEFENDER_LEFT":(.18,.73),
    "DEFENDER_CENTRAL":(.50,.73),"SWEEPER":(.50,.81),"DEFENSIVE_MIDFIELDER":(.50,.59),
    "MIDFIELDER_RIGHT":(.85,.46),"MIDFIELDER_LEFT":(.15,.46),"MIDFIELDER_CENTRAL":(.50,.46),
    "ATTACKING_MIDFIELDER_RIGHT":(.84,.30),"ATTACKING_MIDFIELDER_LEFT":(.16,.30),
    "ATTACKING_MIDFIELDER_CENTRAL":(.50,.30),"STRIKER":(.50,.16)
}
def installed():
    try:
        version=ET.parse(MANIFEST).getroot().find("{*}Identity").get("Version")
    except (OSError,ValueError,AttributeError,ET.ParseError):version=None
    try:running=bool(ctypes.windll.user32.FindWindowW(None,"Football Manager 27"))
    except (AttributeError,OSError):running=False
    return running,version
def selected_club(d):
    try:
        row=d.db.execute("select stats from sources where id=?",(d.src,)).fetchone()
        return json.loads(row[0]).get("club") if row else None
    except Exception:return None
def club_ok(name):
    return False # Historic private fallback disabled in public preview.
@functools.lru_cache(maxsize=3)
def _load(path, signature):
    raise ValueError("Historical private catalogue not distributed.")
def load(club,path=None):
    raise ValueError("Historical private catalogue not distributed.")
def team_rows(doc):
    pick=doc["stored_selection"]
    def players(group):
        return [{"slot":r["slot"]+1,"name":r["player_name"]} for r in pick[group] if r.get("player_name")]
    return {"Aufstellung":{"heading":"Gespeicherte Startelf und Bank","starters":players("starters"),"bench":players("substitutes"),
                          "values":{"Zuordnung zur Taktik":"Nicht belegt","Fitness / Verfügbarkeit":"Nicht enthalten"}}}
def tactics_rows(t):
    title=t["identity"]["native_name"]; d=t["display"]; out={}
    for phase,short in (("Taktik: Mit Ball","mb"),("Taktik: Ohne Ball","ob")):
        results=[];mapped={}
        for r in d["slots_by_mb_identity"]:
            detail=r[short]
            positions=detail.get("positions") or []
            known=[p for p in positions if p.get("status")=="mapped_known_position" and p.get("de")]
            label=" / ".join(y["de"] for y in known) or "Unbekannt"
            row={"slot":r[short+"_slot"]+1,"position":label}
            if detail.get("role_upstream_name"):row["role"]=detail["role_upstream_name"]
            results.append(row)
            if len(known)==1:
                upstream=known[0].get("upstream_label")
                raw=upstream.get("label") if isinstance(upstream,dict) else {
                    0:"GOALKEEPER",2:"DEFENDER_RIGHT",3:"DEFENDER_LEFT",4:"DEFENDER_CENTRAL",
                    7:"DEFENSIVE_MIDFIELDER",8:"MIDFIELDER_RIGHT",9:"MIDFIELDER_LEFT",10:"MIDFIELDER_CENTRAL",
                    11:"ATTACKING_MIDFIELDER_RIGHT",12:"ATTACKING_MIDFIELDER_LEFT",
                    13:"ATTACKING_MIDFIELDER_CENTRAL",14:"STRIKER",
                }.get(known[0]["code"])
                if raw in LAYOUT:mapped.setdefault(raw,[]).append(row)
        for tag,group in mapped.items():
            xx, yy=LAYOUT[tag]
            for i,row in enumerate(group):
                row.update(x=xx+(i-(len(group)-1)/2)*.13,y=yy)
        out[phase]={"heading":title,"slots":results,"values":{"Spielfeld":"Schematische Positionen, keine gemessenen Koordinaten",
                  "Aktive Taktik":"Nicht belegt","Startelf in dieser Taktik":"Nicht belegt"}}
    out["Taktik: Teamanweisungen"]={"heading":title,"values":{"Mentalität":d.get("mentality_de") or "Nicht belegt",
            "Weitere Mannschaftsanweisungen":"Nur Rohwerte, nicht verifiziert übersetzt"}}
    out["Taktik: Spieleranweisungen"]={"heading":title,"values":{"Individuelle Einstellungen":"Rohdaten vorhanden, Inhalt nicht hinreichend belegt"}}
    return out

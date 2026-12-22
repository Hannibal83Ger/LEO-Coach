"""Source-tagged FM27 standards controls. No native save decoding or FM writes."""
from copy import deepcopy
import standard_lab as base

SOURCE_SCREEN="https://allthings.how/fm27-set-piece-tactics/"
SOURCE_HYBRID="https://www.patreon.com/DeliciousStory/posts/fm27-set-pieces-176815618"
SOURCE_SHORT="https://steamcommunity.com/app/4530370/discussions/0/569302217694356600/"
SOURCE_BTN="https://www.patreon.com/bustthenet/posts/my-fm27-set-with-177910931"
TYPES=("Ecke","Freistoß","Einwurf","Elfmeter")
SCENARIOS={"Ecke":("Eckball",),"Freistoß":("Schussdistanz","Seitlich","Tief"),
           "Einwurf":("Eigenes Drittel","Mitteldrittel","Angriffsdrittel"),"Elfmeter":("Schützenliste",)}
ATTACK=("Kopfballspezialisten","Strafraumspezialisten","Kreativspieler","Absichernde Verteidiger")
DEFEND=("Kopfballverteidiger","Mitlaufende Verteidiger","Konterspieler")
AIMS=("Kurzer Pfosten","Langer Pfosten","Mitte","Kurz","Strafraumkante","Gemischt")
DELIVERY=("Zum Tor hin","Vom Tor weg")
FREQ=("Normal","Häufiger","Seltener")
OPTIONS={
 "frequency":("Häufigkeit",FREQ),
 "delivery":("Hereingabe",DELIVERY),"aim":("Ziel",AIMS),
 "transition":("Absicherung",("Ausgewogen","Gegenstoß absichern","Hoch bleiben")),
 "marking":("Deckung",("Raumdeckung","Mischdeckung","Manndeckung")),
 "posts":("Pfosten",("Keiner","Kurzer","Beide")),
 "counter":("Spieler vorne",("Ausgewogen","Strafraum verteidigen","Kontern")),
 "throw":("Einwurf",("Ball halten","Linie verschieben","In den Strafraum kombinieren","Langer Einwurf")),
 "line":("Defensivlinie",("Nicht festgelegt","Tiefer","Normal","Höher")),
 "pen_two":("Spieler mit zwei Toren zulassen",("Nein","Ja")),
 "pen_taken":("Nach ausgeführtem Elfmeter wechseln",("Nein","Ja")),
 "pen_missed":("Nach vergebenem Elfmeter wechseln",("Nein","Ja"))}
TESTS={
 "Hybrid 4+4":("FMDelicious",SOURCE_HYBRID,"27.1.0","Vier Raum-, vier Mannaufgaben, Kante und ein Konterspieler."),
 "Kurzer Pfosten":("BusttheNet",SOURCE_BTN,"FM27, Build nicht genannt","Kurzen Pfosten gegen die Fortuna-Standardvariante testen."),
 "Kurz und flach":("Steam-Forum + BusttheNet",SOURCE_SHORT,"FM27, Build nicht genannt","Kurzen Empfänger mit Ballannahme, Dribbling und Flanken testen."),
 "Langer Einwurf":("BusttheNet",SOURCE_BTN,"FM27, Build nicht genannt","Nur mit einem geeigneten Einwerfer gegen die Kurzvariante testen.")
}
LEGACY={("Freistoß","Schussdistanz"):"Direkter Freistoß",("Freistoß","Seitlich"):"Indirekter Freistoß",
        ("Freistoß","Tief"):"Indirekter Freistoß"}
def storage_kind(kind,scenario):return LEGACY.get((kind,scenario),kind)
def variants(kind,scenario,mode):
 if kind=="Einwurf" and mode=="Angriff" and scenario!="Angriffsdrittel":
  return ["Ball halten","Linie verschieben"]
 if kind=="Ecke" and mode=="Angriff":
  return ["Kurzer Pfosten","Langer Pfosten","Mitte","Kurz und flach"]
 return base.templates(storage_kind(kind,scenario),mode)

def controls(kind,scenario,mode,values=None):
 if kind=="Elfmeter":
  keys=("pen_two","pen_taken","pen_missed") if mode=="Angriff" else ()
 elif kind=="Einwurf":
  keys=("throw",) if mode=="Angriff" else ()
 elif mode=="Angriff":
  keys=("frequency","delivery","aim","transition") if kind=="Ecke" else ("frequency","transition")
  if kind=="Freistoß" and scenario!="Schussdistanz":
   keys+=("delivery","aim")
 else:
  keys=("frequency","marking","counter")
  if kind=="Ecke":keys+=("posts",)
  if kind=="Freistoß" and scenario=="Seitlich":keys+=("line",)
 result={}
 for key in keys:
  label,options=OPTIONS[key]
  if key=="throw": options=options[2:] if scenario=="Angriffsdrittel" else options[:2]
  result[key]=(label,options)
 return result

def editable_tasks(kind,scenario,mode,settings):
 return mode=="Angriff" and kind!="Elfmeter" and (kind!="Einwurf" or settings.get("throw")=="Langer Einwurf") or (
      mode=="Abwehr" and kind in ("Freistoß","Ecke"))

def draft(kind,scenario,mode,side,name,players=()):
 assert scenario in SCENARIOS[kind] and name in variants(kind,scenario,mode)
 key=storage_kind(kind,scenario)
 variant={"Mitte":"Kurzer Pfosten","Ball halten":"Sicher ins Spiel","Linie verschieben":"Sicher ins Spiel"}.get(name,name)
 plan=base.routine(key,mode,side,variant,players)
 if name=="Mitte":
  plan["goal"]="Hereingabe auf den zentralen Zielspieler; zwei Spieler sichern ab."
  plan["positions"][1]["role"]="Lauf zum kurzen Pfosten"
 if kind=="Freistoß":
  # Location, not legal direct/indirect status, determines the FM editor page.
  plan["rules"]="Direkt oder indirekt legt die Entscheidung des Schiedsrichters fest, nicht diese Ortsauswahl."
  if mode=="Angriff" and scenario=="Tief":
   plan["goal"]="Aus tiefem Bereich kontrolliert eröffnen; lange Hereingabe nur mit geeigneten Zielen."
 if kind=="Einwurf" and name=="Linie verschieben":plan["goal"]="Einwurf entlang der Linie in eine sichere nächste Zone."
 if kind=="Einwurf" and name=="Ball halten":plan["goal"]="Kurze Anspiele sichern den Ball in diesem Drittel."
 cfg={k:o[0] for k,(_,o) in controls(kind,scenario,mode).items()}
 if kind=="Ecke" and mode=="Angriff":cfg["aim"]={"Kurz und flach":"Kurz"}.get(name,name)
 if name=="Hybrid 4+4":cfg["marking"]="Mischdeckung"
 if kind=="Einwurf" and mode=="Angriff":
  cfg["throw"]=name if name in OPTIONS["throw"][1] else "In den Strafraum kombinieren"
 plan.update(name=name,scenario=scenario,kind_ui=kind,settings=cfg,
   priority=list(ATTACK if mode=="Angriff" else DEFEND+(("Mauer",) if kind=="Freistoß" and scenario=="Schussdistanz" else ())),
   screen_status=("leo_sketch_only" if mode=="Abwehr" and kind in ("Einwurf","Elfmeter") else "local_fm27_draft"))
 if name in TESTS:
  author,url,build,note=TESTS[name]
  plan["trial"]={"status":"test","author":author,"url":url,"build":build,"idea":note}
 return plan

def merge_saved(fresh,old):
 # Old saved coordinates and assignments survive; new controls get defaults.
 if old.get("kind_ui") is None:
  if fresh["scenario"] in ("Tief","Eigenes Drittel","Mitteldrittel"):return fresh
  old={k:v for k,v in old.items() if k not in ("rules",) or fresh["kind_ui"]!="Freistoß"}
 p={**fresh,**deepcopy(old)}
 p["settings"]={**fresh["settings"],**{k:v for k,v in (old.get("settings") or {}).items()
                  if k in fresh["settings"] and v in controls(fresh["kind_ui"],fresh["scenario"],fresh["mode"])[k][1]}}
 return p

def save_catalog(doc):
 team=doc.get("team") or {}
 rows=[r for r in doc.get("standards",[]) if r.get("team_id")==team.get("team_id") and r.get("club_uid")==team.get("club_uid")]
 return len(rows),[(r.get("slot"),r["name"].lstrip("# ")) for r in rows if r.get("name")]

# UI terms translated for LEO; not native FM tokens.
def task_options(plan,pos):
 kind,sc,mode=plan["kind_ui"],plan["scenario"],plan["mode"]
 if not editable_tasks(kind,sc,mode,plan["settings"]):return ()
 profile=pos["profile"]
 if mode=="Angriff":
  if profile in ("delivery","free","throw"):return ()
  if profile=="cover":return ("Hinten bleiben","Bei Bedarf hinten bleiben","An der Strafraumkante warten")
  if profile=="second":return ("Kurz anbieten","Rückraum Mitte","Rückraum ballnah","Rückraum ballfern")
  common=("Nach vorne gehen","Kurzen Pfosten angreifen","Langen Pfosten angreifen","Von der Strafraumkante einlaufen","Am kurzen Pfosten lauern","Am langen Pfosten lauern","Torwart binden")
  return common if kind=="Ecke" or kind=="Einwurf" else ("Nach vorne gehen",)
 if profile=="keeper":return ()
 if kind=="Freistoß" and sc=="Schussdistanz" and pos["role"].startswith("Mauer"):
  return ("Mauer bilden","Bei Bedarf Mauer bilden")
 if profile=="outlet":return ("Vorne bleiben Mitte","Vorne bleiben ballnah")
 basic=("Gegenspieler decken","Zurückgehen","Strafraumkante")
 if kind!="Ecke":return basic
 return basic+("Raum kurzer Pfosten","Raum lange Seite","Raum nahe Mitte","Raum Mitte","Raum ferne Mitte","Kurzen Pfosten decken","Langen Pfosten decken")

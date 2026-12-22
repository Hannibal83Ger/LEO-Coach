"""Read-only CPU scouting tools and trainer case retrieval."""
from pathlib import Path
import subprocess,json
from coach import spec,I,S
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
PG=BASE/"LEO-Coach-4.7-Klassik"/"Backend"/"Programm"
STAGE=PG # Public preview has no private frozen stage.
def enum(*values):return {"type":"string","enum":list(values)}
TOOLS=[
 spec("gem_kader_aktuell","Aktueller Classic-Klubkader im datierten Save, getrennt vom historischen KI-Archiv; eigene Stürmer und Positionen prüfen (STC oder Stürmer, DC oder IV, DM, MC, AMC, DR/RV, DL/LV, AML, AMR, GK/TW oder leer).",{"position":S,"name":S}),
 spec("gem_suche_aktuell","GEM- und Transfersuche: bis 26 Kandidaten, max. 8 pro Seite. CPU filtert und berechnet; Modell entscheidet. Wähle selbst Fokus, Position (STC oder Stürmer, DC oder IV, DM, MC, AMC, DR/RV, DL/LV, AML, AMR, GK/TW oder leer), Alter, Fähigkeiten, Preis, Land, Partner oder Transferziel. Nur aktueller Classic-Save; niemals mit älteren API-UIDs mischen. Jugend bis einschließlich 20: GEM_AGE_TEST ist das Perzentil gleicher Altersjahrgang, Position und belegter Wettbewerbskategorie; 90 = etwa oberste 10 Prozent. GEM_TEST bleibt klassischer Absolut-/Preiswert. Kernattribute, Mentalbasis, CA/PA, tatsächliche Leistung und Budget separat beurteilen. Keine Entwicklungsgarantie, unbekannte Gruppen nicht bewerten.",{"position":S,"max_age":I,"min_ca":I,"min_pa":I,"max_market":I,"max_wage":I,"region":enum("Alle","Deutschland","EU-Nationalität","EU-intern"),"dual":enum("Ja","Nein"),"focus":enum("praxis","jugend","knipser","verbinder"),"partner_uid":I,"offset":I,"limit":I,"target_league_uid":I,"transferziel":S,"min_delta":I}),
 spec("gem_profil_aktuell","Spieler aus aktueller GEM-Suche oder aktuellem Kader: Attribute, Vertragsdaten, Saisonwerte und U21-Altersvergleich mit Vergleichsgruppengröße. uid ist Save-lokale UID; revision explizit aus demselben Werkzeug übernehmen.",{"uid":I,"revision":S},("uid","revision")),
 spec("gem_lernfaelle","Liest frühere vom Trainer bestätigte Scoutingentscheidungen und Hypothesen dieser Karriere. Keine bestätigten Spielerfolge; nur Erfahrungsdaten. Bei Abnahme ohne Antworten ausdrücklich gesperrt.",{"case_id":S})
]
BLIND_TOOLS=TOOLS[:3]
NAMES={x["function"]["name"] for x in TOOLS}
LINKS={
 "M30":["gem_profil_aktuell"],"M31":["gem_profil_aktuell","gem_suche_aktuell"],
 "M32":["gem_profil_aktuell","gem_suche_aktuell"],"M33":["gem_profil_aktuell","gem_lernfaelle"],
 "M36":["gem_suche_aktuell","gem_profil_aktuell"],"M37":["gem_kader_aktuell","gem_suche_aktuell"],
 "M38":["gem_suche_aktuell","gem_kader_aktuell","gem_lernfaelle"],
 "M50":["gem_suche_aktuell","gem_profil_aktuell","gem_lernfaelle"],"M51":["gem_suche_aktuell","gem_profil_aktuell","gem_lernfaelle"],
 "M52":["gem_kader_aktuell","gem_suche_aktuell","gem_lernfaelle"],"M53":["gem_suche_aktuell","gem_profil_aktuell"],
 "M54":["gem_profil_aktuell"],"M56":["gem_profil_aktuell","gem_suche_aktuell"],
 "M57":["gem_kader_aktuell","gem_suche_aktuell","gem_lernfaelle"],"M58":["gem_lernfaelle"]
}
def execute(name,args,*,blind=False,stage=False):
 if name not in NAMES or blind and name=="gem_lernfaelle":raise ValueError("Werkzeug nicht im freigegebenen Testumfang")
 selected=STAGE if stage else PG
 script=selected/"gem_llm_bridge474.py";exe=BASE/"System"/"Runtime"/"Python-FM27"/"python.exe"
 if not script.is_file():raise RuntimeError("GEM-Schnittstelle noch nicht freigegeben")
 result=subprocess.run([str(exe),"-B","-u","-X","utf8",str(script)],input=json.dumps({"tool":name,"args":args},ensure_ascii=False),encoding="utf-8",capture_output=True,timeout=80,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
 data=json.loads(result.stdout)
 if not isinstance(data,dict):raise ValueError("GEM-Toolresultat ungültig")
 return data

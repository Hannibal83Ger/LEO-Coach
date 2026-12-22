"""German attribute groups: game-equivalent names, never substitute missing data."""
from role_panel import key
GROUPS={
 "Technik":[("finishing","Abschluss"),("first_touch","Ballannahme"),("long_shots","Distanzschüsse"),
  ("dribbling","Dribbling"),("corners","Ecken"),("penalty_taking","Elfmeter"),("crossing","Flanken"),
  ("free_kick_taking","Freistöße"),("heading","Kopfball"),("marking","Manndeckung"),("passing","Passen"),
  ("technique","Technik"),("long_throws","Weite Einwürfe"),("tackling","Zweikampf")],
 "Mental":[("aggression","Aggressivität"),("anticipation","Antizipation"),("decisions","Entscheidungen"),
  ("determination","Entschlossenheit"),("leadership","Führungsqualität"),("concentration","Konzentration"),
  ("flair","Kreativität"),("work_rate","Laufbereitschaft"),("bravery","Mut"),("composure","Nervenstärke"),
  ("off_the_ball","Ohne Ball"),("positioning","Stellungsspiel"),("teamwork","Teamwork"),("vision","Übersicht")],
 "Physis":[("acceleration","Antritt"),("stamina","Ausdauer"),("balance","Balance"),("agility","Beweglichkeit"),
  ("natural_fitness","Grundfitness"),("strength","Kraft"),("pace","Schnelligkeit"),("jumping_reach","Sprungkraft")],
 "Torwart":[("kicking","Abschlag"),("throwing","Abwurf"),("one_on_ones","Eins gegen eins"),
  ("eccentricity","Exzentrik"),("handling","Fangsicherheit"),("punching","Fausten (Neigung)"),
  ("rushing_out","Herauslaufen (Neigung)"),("communication","Kommunikation"),("aerial_reach","Lufthoheit"),
  ("reflexes","Reflexe"),("command_of_area","Strafraumbeherrschung")],
 "Versteckt":[("adaptability","Anpassungsfähigkeit"),("ambition","Ehrgeiz"),("important_matches","Wichtige Spiele"),
  ("consistency","Konstanz"),("controversy","Kontroversität"),("loyalty","Loyalität"),("pressure","Druck"),
  ("professionalism","Professionalität"),("dirtiness","Unfairness"),("sportsmanship","Sportsgeist"),
  ("temperament","Temperament"),("injury_proneness","Verletzungsanfälligkeit"),("versatility","Vielseitigkeit")],
}
EXTRA={
  "spielerid":"Spieler-ID","heightcm":"Größe (cm)","leftfoot":"Linker Fuß","rightfoot":"Rechter Fuß",
  "birthdate":"Geburtsdatum","preferredfoot":"Starker Fuß","weight":"Gewicht","height":"Größe",
  "nationalities":"Nationalitäten","contracttype":"Vertragsart","role":"Vertragsrolle",
  "vertragend":"Vertrag bis","vertragstart":"Vertrag seit","vertragwage":"Wochengehalt (Save-Währung)",
  "vertragtype":"Vertragsart","vertragstatus":"Vertragsstatus","vertragpromisedsquadstatus":"Vereinbarte Kaderrolle",
  "vertragsquadstatus":"Kaderstatus","vertragteamid":"Team-ID","vertragclubuid":"Vereins-ID",
}
def extra_cells(raw):
    import json
    a=json.loads(raw)
    return [(EXTRA[key(k)],v) for k,v in a if key(k) in EXTRA]

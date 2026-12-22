"""Small audited detectors feed the Football-Leo review, not the other way round."""
import analysis_derived as derived

def case(title,evidence,hypothesis,check,limit,sample):
    return {"Befund":title,"Beleg":evidence,"Hypothese":hypothesis,"Gegenprobe":check,"Grenze":limit,"Stichprobe":sample}
def percent(v):return f"{100*v:.0f} %"
def decimal(v,prec=2):return f"{v:.{prec}f}".replace(".",",")

def inspect_match(g):
    a=g.get("own") or {};b=g.get("other") or {};cases=[]
    x,n,on=[a.get(k) for k in ("expected_goals","shots","shots_on_target")]
    if x is not None and n is not None and n>=10 and 0<=x/n<.06:
        text=f"{n} Versuche ergeben {decimal(x,2)} xG ({decimal(x/n,3)} je Schuss)."
        if on is not None and on<=n:text+=f" {on} gingen aufs Tor ({percent(on/n)})."
        outside=a.get("shots_outside_box")
        if outside is not None and 0<=outside<=n:text+=f" {outside} Abschlüsse kamen von außerhalb."
        cases.append(case("Viel Abschlussmenge, geringe Chancenqualität",text,
            "Das Problem kann vor dem Abschluss liegen. Zielgenauigkeit allein erklärt die Qualität nicht.",
            "Schussorte und letzte Pässe prüfen; gegen ähnlich tiefe Gegner xG je Schuss vergleichen.",
            "Ein Einzelspiel; ohne Ereignis- oder Schusskarte ist der Grund nicht belegt.",1))
    rival_x=b.get("expected_goals")
    if x is not None and rival_x is not None and g.get("gf") is not None and g.get("ga") is not None:
        swing=g["gf"]-g["ga"]-(x-rival_x)
        if abs(swing)>=1 and (g["gf"]-g["ga"])*(x-rival_x)<0:
            cases.append(case("Ergebnis und Chancenbilanz laufen auseinander",
                f'Tore {g["gf"]}:{g["ga"]}; xG {decimal(x)}:{decimal(rival_x)}.',
                "Vom Ergebnis allein würde ich die Taktik nicht neu bewerten.",
                "Nicht-Elfmeter-xG, Platzverweise und Spielstand zum Zeitpunkt der Chancen prüfen.",
                "Einzelspiel. xG beschreibt Chancen, nicht warum ein Schuss verwandelt wurde.",1))
    return cases

def inspect_series(games):
    rows=derived.each(games[:12]);out=[]
    by={p["title"]:p for p in rows}
    move=by["Progressive Pässe je 100 Passversuche"];quality=by["xG je Schuss"]
    # Recompute comparisons on a common intersection across different ratios.
    paired=[]
    for g in games[:12]:
        ss=(g.get("own") or {},g.get("other") or {})
        if all(all(r.get(k) is not None for k in ("progressive_passes","passes_attempted","shots","expected_goals"))
               and r["passes_attempted"]>0 and r["shots"]>0 for r in ss):paired.append(g)
    if len(paired)>=3:
        joined={r["title"]:r for r in derived.each(paired)}
        move=joined["Progressive Pässe je 100 Passversuche"];quality=joined["xG je Schuss"]
        a,b=(move[t]["value"] for t in ("home","away"))
        qa,qb=(quality[t]["value"] for t in ("home","away"))
        if a>=b+2 and qa<=qb-.025:
            out.append(case("Mehr Vorwärtsaktionen, schlechtere Abschlüsse",
                f"{len(paired)} gleiche Spiele: {decimal(a,1)}:{decimal(b,1)} progressive Pässe je 100 Passversuche, aber {decimal(qa,3)}:{decimal(qb,3)} xG je Schuss.",
                "Der Übergang ins letzte Drittel kann funktionieren, der letzte Anschluss danach aber nicht.",
                "Letzte Pässe und Strafraumbesetzung prüfen; jeweils gleiche Spielstandphasen vergleichen.",
                "Team-Summen verbinden keine einzelnen Passketten; der Zusammenhang ist eine Diagnoseidee.",len(paired)))
    evidence=[]
    for g in games[:12]:
        a=g.get("own") or {}
        k=a.get("shots");x=a.get("expected_goals");gf=g.get("gf")
        if k and x is not None and gf is not None:evidence.append((k,x,gf))
    if len(evidence)>=4:
        shots=sum(k for k,_,_ in evidence);xg=sum(x for _,x,_ in evidence);goals=sum(g for _,_,g in evidence)
        if xg>=6 and xg/shots>=.09 and xg-goals>=3:
            out.append(case("Gute Chance pro Versuch, aber Abschlussbilanz darunter",
                f"{len(evidence)} Spiele: {goals} Treffer bei {decimal(xg,1)} xG und {decimal(xg/shots,3)} xG je Schuss.",
                "Kein automatischer Grund für einen anderen Aufbau. Verwertung, Torwartleistung und Abschlussverteilung prüfen.",
                "Nicht-Elfmeter-Werte und dieselben Schützen bei vergleichbaren Chancen kontrollieren.",
                "Abweichung ist kein dauerhafter Spielerfehler; gegnerische Torhüter und Streuung bleiben möglich.",len(evidence)))
    return out

def inspect_recording(record,connections):
    notes=derived.pair_notes(record,connections,record["own"])
    if not notes:return []
    q=notes[0]
    if q["basis_team"]<45 or q["basis_empfänger"]<8 or q["angekommen"]<8 or q["anteil_beim_empfänger"]<.60:return []
    return [case("Empfänger hängt stark an einer Verbindung",
         f'{q["von"]} → {q["an"]}: {q["angekommen"]} von {q["basis_empfänger"]} gelesenen Zuspielen an diesen Spieler.',
         "Diese Verbindung trägt den Aufbau. Sie kann eine geplante Stärke oder ein leicht zu blockierender Engpass sein.",
         "In der Passkarte Freilaufwege und alternative Abnehmer prüfen. Gegen andere Pressingblöcke vergleichen.",
         "Nur angekommene offene Pässe mit identifiziertem Empfänger. Eine Aufnahme belegt keine allgemeine Rollenchemie.",
         q["basis_team"])]

def review_contract():
    """Only for this analysis workspace, not a rewrite of the shared Leo persona."""
    return ("Formuliere pro Empfehlung: Feststellung; Datenbasis mit Umfang und Vergleich; "
            "wahrscheinliche Erklärung und mindestens eine plausible Alternative; konkrete nächste Maßnahme; "
            "erwartete Wirkung und möglicher Nachteil; Sicherheit gering/mittel/hoch mit Begründung; "
            "Prüfkriterium nach Umsetzung. Bei fehlender Evidenz gib eine Gegenprobe statt einer Änderung. "
            "Nenne nie eine Taktikanweisung als exakten FM27-Wert, wenn sie nicht im aktuellen Katalog belegt ist. "
            "Keine Einzelspieler-Schuld ohne geprüften Kontext, kein nicht kalibriertes xPass und keine Kausalbehauptung aus Korrelation.")

def baseline_compare(selected,previous):
    if len(selected)<3 or len(previous)!=len(selected):return []
    first={p["title"]:p for p in derived.each(selected)}
    old={p["title"]:p for p in derived.each(previous)}
    out=[]
    for title,threshold in (("xG je Schuss",.025),("Progressive Pässe je 100 Passversuche",3.0)):
        a,b=first[title],old[title]
        if min(a["paired"],b["paired"])<3:continue
        x,y=a["home"]["value"],b["home"]["value"]
        if x is None or y is None or abs(x-y)<threshold:continue
        out.append(case(title+" hat sich verändert",
             f'{decimal(y,3)} → {decimal(x,3)}; früher {b["paired"]}/{b["possible"]}, aktuell {a["paired"]}/{a["possible"]} belegte Spielpaare.',
             "Die Mannschaft erzeugt im gewählten Abschnitt andere Ergebnisse als im unmittelbar früheren Fenster.",
             "Gegnerqualität, Heim/Auswärts, Spielstand und tatsächliche Rollen vor einer taktischen Zuschreibung prüfen.",
             "Vergleich nur aus denselben Wettbewerben. Gegnerstärke und Formation sind nicht kontrolliert.",
             min(a["paired"],b["paired"])))
    return out

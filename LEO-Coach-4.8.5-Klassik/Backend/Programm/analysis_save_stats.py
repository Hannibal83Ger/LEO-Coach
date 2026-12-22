"""Deterministic derived statistics for retained team reports and player league lines."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Metric:
    name: str
    unit: str
    formula: str
    meaning: str
    keys: tuple
    rule: str = "rate"
    factor: int = 100
    bounded: bool = True
    fixture: bool = False

    def basis(self, row, goals=None):
        values = tuple(goals if k == "$score" else row.get(k) for k in self.keys)
        if any(not valid(v) for v in values):
            return None
        if self.rule == "per-game":
            return values[0], 1
        a, b = values
        if self.rule == "delta":
            return a-b, 1
        if self.rule == "miss":
            if b > a:
                return None
            a, b = a-b, a
        if b <= 0 or (self.bounded and a > b):
            return None
        return a, b

    def value(self, basis):
        if not basis:
            return None
        n, d = basis
        return n*self.factor/d


def valid(v):
    return type(v) in (float, int) and isfinite(v) and v >= 0


TEAM = {
    "Abschluss": (
        Metric("xG je Schuss", "xG", "xG ÷ Schüsse", "Chancenqualität vor dem Abschluss; kein Maß für die Schussplatzierung.",
               ("expected_goals","shots"), factor=1, bounded=False),
        Metric("Schüsse aufs Tor", "%", "Schüsse aufs Tor ÷ Schüsse × 100", "Zielgenauigkeit, unabhängig von der Chancenqualität.",
               ("shots_on_target","shots")),
        Metric("Distanzschussanteil", "%", "Distanzschüsse ÷ Schüsse × 100", "Anteil außerhalb des Strafraums; keine belegten Einzelorte.",
               ("shots_outside_box","shots")),
        Metric("Tore minus xG pro Spiel", "Tore−xG", "Σ (Tore − xG) ÷ belegte Spiele",
               "Abweichung im Ergebnis, kein Beweis für gutes oder schlechtes Finishing: z. B. Eigentore und Torwartleistung prüfen.",
               ("$score","expected_goals"),"delta",1,False,True),
    ),
    "Aufbau & Flanken": (
        Metric("Progressive Pässe je 100 Versuche","je 100","Progressive Pässe ÷ Passversuche × 100",
               "Vorwärtsfortschritt relativ zur Passmenge. Belegt nicht, dass die Pässe angekommen sind.",
               ("progressive_passes","passes_attempted")),
        Metric("Pässe ins letzte Drittel je 100 Versuche","je 100","Pässe ins letzte Drittel ÷ Passversuche × 100",
               "Wie oft das letzte Drittel relativ zum Passvolumen erreicht wird. Keine Passkette.",
               ("final_third_passes","passes_attempted")),
        Metric("Fehlpässe je 100 Versuche","je 100","(Passversuche − angekommene Pässe) ÷ Passversuche × 100",
               "Zeigt fehlgeschlagene Zuspiele, nicht alle Ballverluste. Ort, Gegnerdruck, Passweg und Schuld bleiben offen.",
               ("passes_attempted","passes_completed"),"miss"),
        Metric("Angekommene Flanken","%","Angekommene Flanken ÷ versuchte Flanken × 100",
               "Wie oft Hereingaben ankommen, nicht wie gefährlich die Folgeaktion ist.",
               ("crosses_completed","crosses_attempted")),
    ),
    "Verteidigung": (
        Metric("Gegner-xG je zugelassenem Schuss","xG","Gegner-xG ÷ Gegner-Schüsse",
               "Wie gefährlich die zugelassenen Abschlüsse im Schnitt waren. Keine Ursache ohne Matchkontext.",
               ("expected_goals","shots"),factor=1,bounded=False),
        Metric("Tacklingerfolg","%","Gewonnene Tacklings ÷ Tacklingversuche × 100",
               "Erfolg bei Tacklings, nicht gesamte Verteidigungsleistung.",
               ("tackles_completed","tackles_attempted")),
        Metric("Luftduellerfolg","%","Gewonnene Luftduelle ÷ Luftduellversuche × 100",
               "Kopfballduell-Erfolg. Wenige Duelle lassen den Wert stark schwanken.",
               ("headers_won","aerial_challenges_attempted")),
        Metric("Gegentore minus Gegner-xG pro Spiel","Tore−xG","Σ (Gegentore − Gegner-xG) ÷ belegte Spiele",
               "Abweichung gegenüber der Qualität der Gegnerschüsse. Kein isolierter Torwartwert.",
               ("$score","expected_goals"),"delta",1,False,True),
    ),
}
SWAPPED = {"Gegner-xG je zugelassenem Schuss","Gegentore minus Gegner-xG pro Spiel"}

def per90(name, key, meaning):
    return Metric(name,"pro 90 Min.",name.split(" pro 90")[0]+" ÷ Minuten × 90", meaning,
                  (key,"minutes"),factor=90,bounded=False)


PLAYER = (
    per90("Tore pro 90","goals","Offensive Ausbeute; mit Minuten und Chancenqualität lesen."),
    per90("xG pro 90","expected_goals","Chancenmenge pro 90 Minuten, nicht Verwertung."),
    TEAM["Abschluss"][0],
    per90("xA pro 90","expected_assists","Vorlagenqualität nach gespeichertem FM-xA, nicht tatsächliche Vorlagen."),
    per90("Schlüsselpässe pro 90","key_passes","Kreation relativ zur Einsatzzeit."),
    per90("Progressive Pässe pro 90","progressive_passes","Vorwärtsaktionen relativ zur Einsatzzeit; Rollen miteinander vergleichen."),
    per90("Ballverluste pro 90","possession_lost","FM-Saisonzähler. Keine Info über Zone, Passweg oder Ursache."),
    per90("Ballgewinne pro 90","possession_won","FM-Saisonzähler. Nicht jeder Gewinn ist durch Pressing erzwungen."),
    per90("Druckaktionen pro 90","pressures_attempted","Aktivität gegen den Ball; keine PPDA und keine Wirkung ohne Erfolgskontext."),
    Metric("Erfolgreiche Druckaktionen","%","Gewonnene Druckaktionen ÷ versuchte Druckaktionen × 100",
           "Anteil im vorhandenen FM-Feld. Kein Beweis für die Wirksamkeit des Teampressings.",
           ("pressures_completed","pressures_attempted")),
    per90("Paraden gehalten pro 90","saves_held","Nur direkt festgehaltene Bälle, keine gesamte Fangquote."),
)


def match_basis(g, m):
    sides = (("own","gf"),("other","ga"))
    if m.name in SWAPPED:
        sides = sides[::-1]
    return tuple(m.basis(g.get(k) or {}, g.get(score)) if not m.fixture or g.get(score) is not None
                 else None for k,score in sides)


def report(games, m):
    per = [(g, *match_basis(g,m)) for g in games]
    paired = sum(a is not None and b is not None for _,a,b in per)
    sides = []
    for i in (1,2):
        all_rows = [p[i] for p in per if p[i] is not None]
        matched = [p[i] for p in per if p[1] is not None and p[2] is not None]
        def totals(rows):
            basis = (sum(r[0] for r in rows), sum(r[1] for r in rows)) if rows else None
            return {"wert":m.value(basis),"zähler":basis[0] if basis else None,
                    "nenner":basis[1] if basis else None,"spiele":len(rows)}
        sides.append({"alle verfügbare":totals(all_rows), "gemeinsame":totals(matched)})
    return {"kennzahl":m.name,"einheit":m.unit,"formel":m.formula,"lesart":m.meaning,
            "gepaart":paired,"ausgewählt":len(games),"eigene":sides[0],"gegner":sides[1],
            "einzelspiele":per}


def player_result(row,m):
    basis = m.basis(row)
    return {"wert":m.value(basis),"basis":basis,"minuten":row.get("minutes"),"formel":m.formula,
            "einheit":m.unit,"lesart":m.meaning}


def connection_profile(edges):
    """Only shares of the completed passes already reconciled by the native reader."""
    from collections import Counter
    total=sum(edge[4] for edge in edges)
    into=Counter()
    for _, dst, _, _, n in edges:
        into[dst]+=n
    return [{"von":x,"an":y,"pässe":n,"ankünfte":into[b],"anteil_empfänger":100*n/into[b],
             "netz_basis":total,"anteil_netz":100*n/total} for _,b,x,y,n in edges]

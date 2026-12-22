"""Small explainable coaching layer. Output is a testable draft, never a simulation."""
from dataclasses import dataclass

GOALS=("Chancenqualität verbessern","Besser aus Druck aufbauen","Konter besser absichern",
       "Ball früher zurückholen","Breite gegen tiefen Block")
@dataclass(frozen=True)
class Advice:
    title:str
    evidence:str
    change:str
    risk:str
    measure:str

def suggest(goal,players,notes=(),stats=None):
    """Inputs contain declared phase/role tasks, and optionally matched game reports."""
    stats=stats or {}
    advice=[]
    phase=lambda ph,tag:[r for r in players if r["phase"]==ph and tag in r.get("tasks",())]
    n=lambda ph,tag:len(phase(ph,tag))
    switches=dict(notes)
    if goal==GOALS[0]:
        nshots=stats.get("shots")
        rate=stats.get("rate")
        evidence=(f'{nshots} Schüsse, {rate:.3f} xG je Schuss in {stats["n"]} lesbaren Spielen.'
                  if nshots and rate is not None else "Keine belastbare Schussstichprobe. Das ist eine Variante zum Testen.")
        if rate is not None and rate<.07:
            advice.append(Advice("Bessere Abschlüsse statt mehr Schüsse",evidence,
                "Mit Ball → Distanzschüsse zurücknehmen. Am auffälligen Schützen zuerst nur diese eine Anweisung ändern.",
                "Gegen einen tiefen Block können späte Abschlüsse aus zweiter Reihe trotzdem sinnvoll sein.",
                "xG je Schuss und Abschlüsse im Strafraum vergleichen."))
        if n("ip","tiefe")<2:
            advice.append(Advice("Einen zweiten Läufer hinter die Abwehr bringen",
                f'{n("ip","tiefe")} Rollen haben im Entwurf eine klare Tiefenaufgabe.',
                "Einen offensiven Außenspieler aus einem besetzten Halbraum zum Tiefenläufer machen; den kreativen Partner lassen.",
                "Wenn der Flügelspieler bisher die ganze Breite hält, fehlt außen anschließend ein Anspielpunkt.",
                "Steckpässe, Ballkontakte im Strafraum und Chancenqualität prüfen."))
    elif goal==GOALS[1]:
        count=n("ip","aufbau")
        advice.append(Advice("Eine Rückpass- und eine diagonale Option schaffen",
            f'{count} Rollen sind im Entwurf ausdrücklich dem Aufbau zugeordnet.',
            "Nur einen Außenverteidiger als inversen Flügelverteidiger testen. Den anderen breit lassen und vor der Kette eine Rückpassoption behalten.",
            "Wenn auf der inversen Seite auch der Flügel einrückt, kann die Seitenlinie frei bleiben.",
            "Ballverluste im Aufbaudrittel und progressive Pässe gegen vergleichbares Pressing ansehen."))
    elif goal==GOALS[2]:
        push=n("ip","vorruecken");cover=n("oop","absichern")
        advice.append(Advice("Asymmetrische Absicherung statt beide Seiten gleichzeitig",
            f'{push} aufrückende Aufgaben mit Ball; {cover} ausdrückliche Absicherer ohne Ball.',
            "Den ballfernen Außenverteidiger zunächst halten lassen. Dazu einen Sechser wählen, der vor den Innenverteidigern bleibt.",
            "Auf der gehaltenen Seite kommt der zweite Läufer später. Breite dort durch den Flügel geben.",
            "Nach eigenen Ballverlusten gefährliche Gegenzüge und xGA vergleichen."))
    elif goal==GOALS[3]:
        press=n("oop","pressen")
        advice.append(Advice("Pressingfalle auf einer Seite testen",
            f'{press} Rollen haben im Entwurf einen klaren Pressingauftrag. Laufwege im Match sind damit nicht belegt.',
            "Früher anlaufen und zunächst nur auf einer Seite den Pass nach außen zulassen. Einen Sechser hinter der ersten Linie absichern lassen.",
            "Wird der erste Anlauf überspielt, kann zentral ein großes Loch entstehen.",
            "Hohe Ballgewinne, überspielte erste Linie und xGA aus schnellen Angriffen vergleichen."))
    elif goal==GOALS[4]:
        wide=n("ip","breite");half=n("ip","halbraum")
        advice.append(Advice("Eine Seite breit halten, auf der anderen in den Halbraum",
            f'{wide} Breitengeber plus {half} Halbraumrollen sind im Entwurf hinterlegt.',
            "Auf einer Seite Flügelbreite halten und dahinter erst dann hinterlaufen lassen, wenn der Vorderleute nach innen zieht. Gegenüber einen Läufer für den zweiten Pfosten vorsehen.",
            "Breite allein produziert keine guten Chancen. Nutze nicht automatisch hohe Flanken gegen kopfballstarke Innenverteidiger.",
            "Verlagerungen, Rückpässe von der Grundlinie und xG pro Schuss beobachten."))
    if n("ip","vorruecken")>=2 and not n("oop","absichern"):
        advice.append(Advice("Absicherung bei der nächsten Probe bewusst festlegen",
            "Mehrere Rollen rücken mit Ball auf, ohne ausdrückliche Absicherungsrolle ohne Ball.",
            "Eine Rolle als Rückraum-Absicherung definieren und nur diese zweite Variable nach dem ersten A/B-Test verändern.",
            "Ein tieferer Spieler kann den Anschluss an die zweite Angriffswelle kosten.",
            "Ballverluste mit offenem Zentrum und die erste gegnerische Anschlussaktion prüfen."))
    return advice[:3]


# LEO 4.6 development: separate research evidence; classic decisions remain unchanged.
def suggest_with_research(goal,players,notes=(),stats=None,*,series="V5-1067",objective="balanced",limit=5):
    from research_classic_bridge46 import tactical_shortlist
    return {"classic_advice":suggest(goal,players,notes,stats),"research":tactical_shortlist(series,objective,limit)}


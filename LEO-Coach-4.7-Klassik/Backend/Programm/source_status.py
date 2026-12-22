"""Explain game-date provenance without mixing Save and lineup sources."""
from datetime import date

def date_label(value):
    try:return date.fromisoformat(value).strftime("%d.%m.%Y")
    except (TypeError,ValueError):return "Datum offen"

def labels(save,live=None):
    saved=date_label(save)
    lineup=date_label(live) if live else None
    if not lineup:return (f"Save · {saved}",None,False)
    try:diff=(date.fromisoformat(live)-date.fromisoformat(save)).days
    except (TypeError,ValueError):diff=None
    note=f"FM-Aufstellung · {lineup}    |    Save für Kader & Scouting · {saved}"
    if diff is None:return (note,"Zeitabgleich nicht möglich: Ein Datum fehlt.",True)
    if diff==0:return (note,"Gleicher Spieltag, aber unterschiedliche Quellen.",False)
    if diff>0:
        msg=f"Der Save liegt einen Tag im Spiel zurück." if diff==1 else f"Der Save liegt {diff} Tage im Spiel zurück."
        return (note,msg+" Für neue Spielerwerte in FM speichern oder den neueren Save auswählen.",True)
    return (note,"Der Aufstellungs-Schnappschuss ist älter als der Save. Bei Bedarf erneut lesen.",True)

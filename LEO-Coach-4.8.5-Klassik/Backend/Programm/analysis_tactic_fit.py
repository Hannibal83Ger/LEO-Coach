"""Testable football hypotheses from static, explicitly scoped evidence."""
from dataclasses import dataclass
import analysis_save_stats as stats
from tactic_coach import GOALS


@dataclass(frozen=True)
class Goal:
    metric: stats.Metric
    higher: bool
    floor: float
    change: str
    risk: str
    limit: str


OBJECTIVES={
    GOALS[0]:Goal(stats.TEAM["Abschluss"][0],True,.02,
        "Mit Ball: Bei einem auffälligen Schützen Distanzabschlüsse seltener wählen. Sonst nichts ändern.",
        "Gegen tiefe Blöcke können sinnvolle Abschlüsse aus zweiter Reihe wegfallen.",
        "Zielgenauigkeit erklärt weder Schussqualität noch die Ursache schlechter Chancen."),
    GOALS[1]:Goal(stats.TEAM["Aufbau & Flanken"][2],False,2,
        "Mit Ball: Eine zusätzliche kurze, diagonale Anspielstation vor der ersten Pressinglinie testen. Nur die Aufgabe eines Spielers ändern.",
        "Zusätzliche Nähe kann Tiefe kosten. Progressive Pässe getrennt prüfen.",
        "Fehlpässe sind keine Ballverluste im Aufbaudrittel; der Ort und der Druck sind aus den Summen nicht belegbar."),
    GOALS[2]:Goal(stats.TEAM["Verteidigung"][0],False,.02,
        "Mit Ball: Den ballfernen Außenverteidiger zunächst tiefer halten. Den Rest der Formation unverändert lassen.",
        "Auf der gehaltenen Seite kann ein später Läufer fehlen.",
        "Gegner-xG je Schuss misst zugelassene Chancenqualität, nicht speziell Konter. Verlust und Gegenschuss müssen in der Szene zusammenhängen."),
    GOALS[3]:Goal(stats.Metric("Gegner-xG pro Partie","xG","Σ Gegner-xG ÷ belegte Partien",
        "Risiko gegen den Ball; keine Pressingquote.",("expected_goals",),"per-game",factor=1,bounded=False),False,.2,
        "Ohne Ball: Nur den ersten Anlauf einer Pressinglinie früher auslösen; Linienhöhe und Absicherung unverändert lassen.",
        "Ein überspielter erster Anlauf öffnet Räume hinter der Linie.",
        "Gegner-xG allein zeigt nicht, ob oder wo der Ball früher zurückgewonnen wurde. Das ist nur eine Kontrollgröße."),
    GOALS[4]:Goal(stats.TEAM["Aufbau & Flanken"][1],True,2,
        "Mit Ball: Nur einen Flügelspieler breiter halten lassen, der gegenüberliegende Flügel bleibt unverändert.",
        "Mehr Breite kann eine Anspielstation im Zentrum kosten.",
        "Pässe ins letzte Drittel messen weder Breite noch den Gegnerblock. Die Karte muss die Verlagerung der Anspielpunkte stützen."),
    "Tormuster erneut erzeugen":Goal(stats.TEAM["Abschluss"][0],True,.02,
        "Eine wiederkehrende Aktion aus bestätigten Torszenen nachspielen; erst dann genau eine Rolle oder Anweisung dafür testen.",
        "Ein Abschlussmuster von einem Gegner muss gegen einen anderen Block nicht funktionieren.",
        "Das Passnetz bündelt das ganze Spiel; es zeigt nicht, welche Pässe zu einem Tor führten. Ohne bestätigte Szenen bleibt das Tormuster offen."),
}

def basis(game,m):
    if m.name=="Gegner-xG pro Partie":
        return m.basis(game.get("other") or {})
    return stats.match_basis(game,m)[0]

def rate(games,m):
    rows=[b for g in games if (b:=basis(g,m)) is not None]
    a=sum(x for x,_ in rows);b=sum(x for _,x in rows)
    return {"Wert":m.value((a,b)) if rows else None,"Zähler":a if rows else None,
            "Nenner":b if rows else None,"Belegt":len(rows),"Partien":len(games)}

def reference(selected,universe,m):
    """Match earlier own reports by competition and home/away, never the same game."""
    if not selected:return [],[]
    strata=lambda g:(g.get("key",(None,))[0],g.get("own_side"))
    earliest=min(g["date"] for g in selected)
    older=[g for g in universe if g["date"]<earliest and basis(g,m) is not None]
    old=sorted(older,key=lambda g:(g["date"],str(g["key"])),reverse=True)
    by={}
    for g in old:
        if all(strata(g)) and not any(i["key"]==g["key"] for i in by.setdefault(strata(g),[])):
            by[strata(g)].append(g)
    a=[];b=[];used=set()
    for g in selected:
        possible=by.get(strata(g))
        if tuple(g["key"]) not in used and possible and basis(g,m) is not None:
            a.append(g);b.append(possible.pop(0));used.add(tuple(g["key"]))
    return a,b

RELEVANT={
    GOALS[0]:{"ShotsFromDistance","6","15"},
    GOALS[1]:{"PassingDirectness","Tempo","7","8"},
    GOALS[2]:{"DefensiveTransition","3","TriggerPress"},
    GOALS[3]:{"TriggerPress","PressingTrap","11"},
    GOALS[4]:{"AttackingWidth","0","10"},
    "Tormuster erneut erzeugen":{"AttackingWidth","ShotsFromDistance","AttackingTransition","9","10","15"},
}

def assess(goal,games,universe,target=None,plan=None):
    spec=OBJECTIVES[goal];m=spec.metric
    current=rate(games,m);x=current["Wert"]
    match,old=reference(games,universe,m)
    compared=rate(match,m);before=rate(old,m)
    support=current["Belegt"]
    status="Nicht messbar" if not support else "Beobachtung, noch kein Wirkungsnachweis"
    target_result=None
    if target is not None and x is not None and x!=target:
        target_result=(x>target)==spec.higher
    elif target is not None and x is not None:target_result=True
    change=None;observation=None
    if target_result is not None:
        status=("Zielwert in den belegten Spielen erreicht" if target_result else "Zielwert in den belegten Spielen verfehlt")
        if support<4:status+=" · kleine Stichprobe"
    if len(match)>=4:
        move=(compared["Wert"]-before["Wert"])*(1 if spec.higher else -1)
        if abs(move)>=spec.floor:
            observation="Günstiger als der frühere Vergleich" if move>0 else "Ungünstiger als der frühere Vergleich"
    if goal==GOALS[0]:
        shots=[(g["own"]["shots"],g["own"].get("shots_outside_box")) for g in games if basis(g,m) is not None]
        valid=[(n,o) for n,o in shots if stats.valid(o) and o<=n]
        # Requires repeated poor xG/shot and verified shot distribution before a specific shooting tweak.
        strong=len(shots)>=3 and current["Nenner"]>=30 and x<.07 and len(valid)>=3
        if strong and sum(o for _,o in valid)/sum(n for n,_ in valid) >= .5 and (target_result is not True):
            change=spec.change
    elif goal in (GOALS[1],GOALS[2]) and support>=4 and target_result is not True:
        if target_result is False or observation=="Ungünstiger als der frühere Vergleich":
            change=spec.change
    relevant=[r for r in (plan or []) if r.get("Gruppe") in RELEVANT[goal]]
    already_planned=False
    if goal==GOALS[0] and change:
        mode=next((r["Auswahl"] for r in relevant if r["Gruppe"]=="ShotsFromDistance"),None)
        if mode=="Bei Gelegenheit sofort schießen":
            change="Mit Ball → Distanzschüsse: als einzige Änderung die geduldigere Variante testen."
        elif mode=="Geduldig bleiben" or any(r["Auswahl"]=="Seltener schießen" for r in relevant):
            already_planned=True
            change=None
    check=("Vergleiche danach denselben Messwert bei ähnlichen Gegnern und Spielständen. Nur eine Einstellung ändern."
           if change else "Erst die passenden Spielszenen prüfen oder weitere vergleichbare Partien sammeln. Kein blindes Umstellen.")
    if already_planned:
        check+=" Im Entwurf ist weniger Schussrisiko bereits vorgesehen. Erst prüfen, wer tatsächlich aus der Distanz schoss und welche Vorgabe in dieser Partie aktiv war."
    if goal in (GOALS[3],GOALS[4],"Tormuster erneut erzeugen"):
        check+=" "+spec.change
    return {"Ziel":goal,"Messwert":m.name,"Einheit":m.unit,"Formel":m.formula,"Zielwert":target,
            "Status":status,"Auswahl":current,"Vergleichspaare":len(match),"Vergleich aktuell":compared,
            "Vergleich früher":before,"Trendhinweis":observation,"Einzeländerung zum Test":change,
            "Risiko":spec.risk,"Gegenprobe":check,"Grenze":spec.limit,"Relevanter lokaler Soll-Entwurf":relevant,
            "Vergleichsmethode":"Frühere Spiele desselben Wettbewerbs und Spielorts; Gegnerstärke und Spielstand sind nicht kontrolliert."}

def map_notes(packet,team):
    import fm_retained_maps as maps
    if not packet:return None
    row=packet["reports"].get((team,None))
    if not row:return None
    e=maps.edges(row)
    if not e and maps.heat(row) is None:return None
    directions,_=maps.direction_groups(row,e)
    return {"Abgeglichene Zuspiele":sum(k[-1] for k in e),"Top-Verbindungen":[[a,b,n] for _,_,a,b,n in e[:3]],
            "Kartenrichtungen":{k:v for k,v in directions.items() if v},"Heatmap belegt":maps.heat(row) is not None,
            "Grenze":"Ganze ausgewählte Partie. Keine Zuordnung zu Toren, Pressingphasen oder einzelnen Passwegen."}

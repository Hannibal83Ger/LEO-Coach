"""Football-Leo's practical expectations. These are not a match-engine simulation."""
MENTAL=("Steuert das allgemeine Risikoniveau der Mannschaft in beiden Ballphasen.",
        "Passt, wenn du mehr oder weniger Initiative willst, ohne die Formation umzubauen.",
        "Mit höherem Risiko können Ballverluste und Konter zunehmen. Prüfe Chancen und gegnerische Umschaltangriffe.")
TEAM={
"GoalkeeperDistributionSpeed":("Tempo der Torwartverteilung nach der Ballaufnahme.","Schnell, wenn der Gegner noch ungeordnet ist; ruhig, wenn die Abnehmer Zeit brauchen.","Schnell kann zu freien Bällen führen. Prüfe eroberte zweite Bälle."),
"DefensiveLine":("Legt fest, wie hoch die letzte Linie grundsätzlich verteidigt.","Hoch für kurze Abstände zum Pressing; tiefer, wenn Gegner wiederholt hinter die Kette starten.","Hoch kostet Raum im Rücken. Prüfe gegnerische Durchbrüche hinter der Kette."),
"Tempo":("Verändert, wie zügig der Ball und die Entscheidungen weiterlaufen sollen.","Höher gegen einen verschobenen Gegner; niedriger, wenn dein Aufbau überhastet wirkt.","Mehr Tempo ist nicht mehr Qualität. Prüfe Ballverluste und xG je Schuss."),
"PressingTrap":("Lenkt den gegnerischen Aufbau nach innen oder außen.","Nach außen mit starker Seitensicherung, nach innen bei Überzahl im Zentrum.","Die Falle öffnet andere Wege. Prüfe, wie oft der Gegner die erste Linie überspielt."),
"Tackling":("Steuert das Risiko im Zweikampf gegen den Ball.","Auf den Beinen bleiben, wenn frühe Grätschen Spieler aus der Aktion nehmen.","Härter kann früher Zugriff bringen, aber Fouls und Karten kosten."),
"CrossEngagement":("Steuert, ob die Defensive Flanken aktiv unterbindet oder eher zulässt.","Unterbinden gegen gute Flankengeber; eher zulassen, wenn dein Zentrum in der Luft stark ist.","Aggressiv rauszurücken kann den Halbraum öffnen. Prüfe Flanken und Rückpässe."),
"AttackingWidth":("Verändert, wie weit deine Angriffspositionen auseinanderliegen sollen.","Breite kann eine enge Abwehr auseinanderziehen; engere Abstände helfen kurzen Kombinationen.","Mehr Breite kann Passwege und Absicherung verlängern. Prüfe den ersten Pass nach Verlust."),
"Crossing":("Gibt die bevorzugte Art der Hereingabe vor.","Flach bei dynamischen Läufern; hoch, wenn deine Abnehmer klare Vorteile in der Luft haben.","Viele Flanken sind kein Qualitätsbeweis. Prüfe erreichte Abnehmer und xG."),
"AttackingTransition":("Bestimmt, wie schnell die Mannschaft nach dem Ballgewinn nach vorn umschaltet.","Kontern mit freien Laufwegen; erst ordnen, wenn Unterstützung und Staffelung fehlen.","Ein früher Vertikalpass ohne Abnehmer verschenkt den Ball."),
"PassReception":("Lenkt Pässe eher in den Fuß oder in den freien Lauf.","In den Raum mit Tiefenläufen; in den Fuß bei engen Verbindungen und hohem Gegnerdruck.","Raumpässe ohne Startbewegung führen zu Verlusten. Prüfe erreichte Läufer."),
"Patience":("Gewichtet frühe Hereingaben gegenüber ausgespielten Angriffen.","Früh flanken bei freiem Abnehmer; kombinieren, wenn die Verteidigung schon gesetzt ist.","Zu viel Geduld kann das Zeitfenster schließen. Prüfe Schusspositionen."),
"TriggerPress":("Verändert, wie häufig Spieler zum Ballführenden herausrücken.","Häufiger, wenn die nächste Linie Passwege gleichzeitig schließt.","Einzelnes Herausrücken öffnet Lücken. Prüfe Ballgewinne und überspielte Pressingaktionen."),
"BuildUpStrategy":("Steuert, ob der Aufbau das gegnerische Pressing durchspielt oder überspielt.","Durchspielen mit sauberen kurzen Anschlüssen; überspielen bei einem erreichbaren Ziel vorne.","Überspielen verlagert die Entscheidung auf zweite Bälle."),
"SupportingRunsSecondary":("Fordert unterstützende Läufe außen am Ballführenden vorbei.","Gut, wenn ein Flügelspieler einrückt und außen Platz für den Überlauf bleibt.","Doppelt besetzte Außenbahn und freie Räume im Rücken sind möglich."),
"GoalkeeperDistributionTarget":("Legt die bevorzugte erste Anspielstation für den Torwart fest.","Wähle einen freien und unter Druck sicheren Abnehmer, nicht nur den besten Passwert.","Erzwinge keinen Zug über eine zugestellte Seite. Prüfe die zweite Aktion."),
"ShotsFromDistance":("Gewichtet frühe Schüsse aus der Distanz gegenüber dem nächsten Pass.","Geduld, wenn Abschlüsse aus schlechten Zonen die Schusszahl aufblasen.","Ein freier guter Fernschütze kann trotzdem eine Option sein. Prüfe xG je Schuss."),
"LineOfEngagement":("Bestimmt, wie hoch die vorderste Linie den gegnerischen Aufbau anlaufen soll.","Hohes Pressing bei abgestimmten Laufwegen; mittlerer Block, wenn du Räume schützen willst.","Eine große Lücke zur Abwehr lädt zu Pässen zwischen die Linien ein."),
"TimeWasting":("Steuert Verzögerungen, wenn deine Mannschaft den Ball kontrolliert oder fortsetzt.","Eher bei knappem Vorsprung und wenig Restzeit.","Bei Rückstand verlierst du eigene Angriffszeit."),
"PlayForSetPieces":("Begünstigt Angriffsentscheidungen, die Standards bringen sollen.","Sinnvoll, wenn Standards gegen diesen Gegner eine echte Stärke sind.","Nicht jeden laufenden Angriff dafür opfern. Prüfe Chancen aus Standards."),
"DefensiveLineBehaviour":("Beeinflusst, ob die letzte Linie ihre Position hält oder bei Gefahr zurückweicht.","Fallen lassen, wenn Gegenspieler wiederholt mit Tempo hinter die Abwehr kommen.","Frühes Zurückweichen kann Gegnern Platz vor dem Strafraum geben."),
"PassingDirectness":("Beeinflusst bevorzugte Länge und Direktheit der Pässe.","Kürzer bei freien Anspielstationen; direkter bei klaren Lauf- oder Zielwegen.","Lange Pässe ohne zweite-Ball-Staffelung machen Ballbesitz instabil."),
"PreventShortGKDistribution":("Lässt die vorderen Spieler kurze Anspielziele des gegnerischen Torwarts stärker zustellen.","Bei Druck auf Aufbauverteidiger und guter Sicherung gegen lange Bälle.","Der Gegner kann die erste Linie direkt überspielen."),
"DefensiveTransition":("Bestimmt die erste Reaktion nach Ballverlust.","Gegenpressen bei kurzen Abständen und Absicherung; neu formieren, wenn die Mannschaft auseinandergezogen ist.","Gegenpressen ohne Rückendeckung lässt Konterräume offen."),
"CreativeFreedom":("Verändert, wie viel Freiheit Spieler von den vorgesehenen Abläufen bekommen.","Mehr Freiheit, wenn deine Spieler Entscheidungen und freie Räume gut erkennen.","Freiheit kann Lösungen bringen, aber geplante Anschlusspositionen ausdünnen."),
"GoalKicks":("Gibt die bevorzugte Länge der Abstöße vor.","Kurz für kontrollierten Aufbau; lang mit Zielspieler und besetztem Abprallerraum.","Prüfe, ob ihr nach dem zweiten Ball tatsächlich Kontrolle gewinnt."),
"Dribbling":("Steuert, wie oft Spieler Gegner mit Ball attackieren statt abzuspielen.","Mehr bei klaren Eins-gegen-eins-Vorteilen; weniger bei gefährlichen Verlusten im Aufbau.","Ballverluste am falschen Ort können gefährlicher sein als ein verpasstes Dribbling."),
"ProgressThrough":("Lenkt die bevorzugte Seite oder Zone des Spielaufbaus.","Dorthin, wo Verbindungen und Überzahl vorhanden sind.","Einseitigkeit kann berechenbar werden. Prüfe Ballfortschritt auf beiden Seiten."),
"SupportingRuns":("Fordert unterstützende Läufe innen am Ballführenden vorbei.","Wenn außen die Breite schon besetzt und der Halbraum frei ist.","Bei gleichzeitig einrückenden Rollen kann derselbe Raum doppelt besetzt sein."),
}
PLAYER={
"0":("Steuert die Breite, die der Spieler mit Ballbesitz der Mannschaft anbietet.","Breit halten, wenn innen schon mehrere Spieler stehen.","Prüfe, wer bei Annahme der nächste kurze Anschluss ist."),
"1":("Lenkt, wohin der Spieler mit Ball in ein Dribbling zieht.","Nach innen bei freiem Halbraum; außen, wenn dort ein Eins-gegen-eins liegt.","Fuß und Anschlussrolle mitprüfen. Ein eingerückter Lauf braucht außen oft Ersatzbreite."),
"2":("Steuert die Häufigkeit von Dribblings.","Mehr, wenn dieser Spieler Gegner tatsächlich bindet oder überwindet.","Vergleiche erfolgreiche Dribblings und gefährliche Ballverluste."),
"3":("Gewichtet Vorwärtsbewegung gegenüber Positionshalten.","Aufrücken, wenn jemand den Raum hinter dem Spieler absichert.","Die Position im Aufbau kann als Pass- oder Sicherungsoption fehlen."),
"4":("Erlaubt dem Spieler, sich häufiger von seiner Grundposition zu lösen.","Wenn er freie Räume gut erkennt und eine andere Rolle seine Ausgangszone auffüllt.","Nicht mit einer festen Laufroute verwechseln. Prüfe Anschlusspositionen."),
"5":("Der Spieler soll den Ball eher behaupten und Unterstützung abwarten.","Gut für einen robusten Abnehmer, hinter dem Läufer nachrücken.","Kann Kontertempo kosten. Prüfe, wer nach seiner Ablage abschließt."),
"6":("Verändert, wie häufig der Spieler eine Schussgelegenheit nutzt.","Weniger bei vielen schlechten Distanzversuchen; mehr bei gutem Zugang zu Abschlussräumen.","Die Anweisung erzeugt keinen zusätzlichen Laufweg. Prüfe Schussorte und xG je Schuss."),
"7":("Steuert, wie direkt dieser Spieler seine Pässe anlegt.","Kürzer im Aufbau unter guter Staffelung; direkter mit klarem Ziel in der Tiefe.","Direkter ist nicht dasselbe wie riskanter. Prüfe erreichte Abnehmer."),
"8":("Verändert die Bereitschaft, schwierige Pässe zu versuchen.","Mehr für den passenden Kreativspieler; weniger als Absicherung im Aufbau.","Prüfe nicht nur die Quote, sondern auch Chancen und Ort der Verluste."),
"9":("Gibt das bevorzugte Ziel von Hereingaben dieses Spielers vor.","Richte es am tatsächlichen Laufweg und Vorteil deines Abnehmers aus.","Prüfe, wer dort ankommt, nicht bloß wer laut Aufstellung dort stehen soll."),
"10":("Gibt vor, ob der Spieler eher aus der Tiefe oder von der Grundlinie flankt.","Früh bei freiem Abnehmer; bis zur Linie, wenn Rückpässe offen werden.","Der längere Weg kann Zeit kosten und Konterraum hinterlassen."),
"11":("Verändert, wie oft dieser Spieler ohne Ball aktiv anläuft.","Mehr für einen Pressingspieler mit Deckung im Rücken.","Sein ursprünglicher Raum kann offen sein, wenn er überspielt wird."),
"12":("Der Spieler soll sich näher am Gegenspieler orientieren.","Gut gegen einen gefährlichen Abnehmer, wenn die Reststaffelung hält.","Kann den eigenen Spieler aus seiner Zone ziehen."),
"13":("Verändert, wie aggressiv der Spieler in Zweikämpfe geht.","Auf den Beinen bleiben bei frühem Timing- oder Kartenproblem.","Bewerte gewonnene Bälle zusammen mit Fouls und Verwarnungen."),
"14":("Gibt einen bestimmten Spieler oder eine gegnerische Position als Deckungsziel vor.","Sinnvoll, wenn ein klarer Verbindungsspieler ausgeschaltet werden soll.","Kann die Raumdeckung schwächen. Konkrete Zuordnung in FM prüfen."),
"15":("Gibt einen bevorzugten Zielraum für Läufe in den Strafraum vor.","Ergänze die anderen Läufer statt denselben Pfosten dreifach anzulaufen.","Ein Zielraum ist keine garantierte Position. Prüfe die Besetzung bei Hereingaben."),
"16":("Gewichtet vordere oder hintere Bereiche im Angriff.","Wähle den Bereich, der im Moment der Hereingabe nicht schon besetzt ist.","Prüfe, ob der Spieler rechtzeitig ankommt und wer absichert."),
}
def explain(family,group):
    return (TEAM if family=="team" else PLAYER).get(str(group))

# These are navigation categories. They do not say an instruction is zone-exclusive.
TEAM_SECTIONS={
"GoalkeeperDistributionSpeed":"Torwart & Spielaufbau","GoalkeeperDistributionTarget":"Torwart & Spielaufbau",
"BuildUpStrategy":"Torwart & Spielaufbau","GoalKicks":"Torwart & Spielaufbau","ProgressThrough":"Torwart & Spielaufbau",
"PassingDirectness":"Ballzirkulation","Tempo":"Ballzirkulation","PassReception":"Ballzirkulation",
"CreativeFreedom":"Ballzirkulation","Dribbling":"Ballzirkulation",
"AttackingWidth":"Breite & Laufwege","SupportingRuns":"Breite & Laufwege","SupportingRunsSecondary":"Breite & Laufwege",
"Crossing":"Letztes Drittel","Patience":"Letztes Drittel","ShotsFromDistance":"Letztes Drittel","PlayForSetPieces":"Letztes Drittel",
"AttackingTransition":"Umschalten","TimeWasting":"Umschalten","DefensiveTransition":"Umschalten",
"DefensiveLine":"Abwehrblock","DefensiveLineBehaviour":"Abwehrblock","CrossEngagement":"Abwehrblock","Tackling":"Abwehrblock",
"LineOfEngagement":"Gegner anlaufen","TriggerPress":"Gegner anlaufen","PressingTrap":"Gegner anlaufen",
"PreventShortGKDistribution":"Gegner anlaufen",
}
PLAYER_SECTIONS={
"0":"Raum & Bewegung","1":"Raum & Bewegung","2":"Ballaktionen","3":"Raum & Bewegung","4":"Raum & Bewegung",
"5":"Ballaktionen","6":"Letztes Drittel","7":"Ballaktionen","8":"Ballaktionen","9":"Letztes Drittel",
"10":"Letztes Drittel","11":"Pressing & Zweikämpfe","12":"Deckung","13":"Pressing & Zweikämpfe",
"14":"Deckung","15":"Letztes Drittel","16":"Letztes Drittel",
}

def section(family,group):
    return (TEAM_SECTIONS if family=="team" else PLAYER_SECTIONS).get(str(group),"Weitere Anweisungen")

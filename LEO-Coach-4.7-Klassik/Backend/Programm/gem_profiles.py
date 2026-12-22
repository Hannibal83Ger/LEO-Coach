"""Editable LEO scouting profiles; these are not FM role names or engine ratings."""
def model(spec):
    return dict((key,int(weight)) for key,weight in (item.split(":") for item in spec.split()))

GROUPS={k:model(s) for k,s in {
 "Spielintelligenz":"vision:3 decisions:3 anticipation:2",
 "Technische Umsetzung":"passing:3 technique:2 firsttouch:2",
 "Kreative Lösungen":"flair:3 vision:3 decisions:2 technique:2",
 "Kombinationsspiel":"teamwork:3 passing:3 firsttouch:2 offtheball:2 decisions:2",
 "Pressingresistenz":"composure:3 decisions:3 firsttouch:3 balance:2 agility:2",
 "Physis":"acceleration:3 pace:2 stamina:3 agility:2 balance:1 strength:1",
 "Belastbarkeit":"stamina:3 naturalfitness:3 healthy:3",
 "Zuverlässigkeit":"consistency:4 importantmatches:2 pressure:2 temperament:1",
 "Entwicklung":"professionalism:4 ambition:3 determination:2 adaptability:1",
 "Chancenerschließung":"offtheball:25 anticipation:20 acceleration:15 decisions:12 pace:10 agility:8 balance:5 concentration:5",
 "Verwertung":"finishing:30 composure:22 decisions:15 technique:10 firsttouch:10 anticipation:8 balance:5",
 "Eigene Chancenerzeugung":"dribbling:20 acceleration:15 technique:15 agility:12 firsttouch:10 balance:10 flair:8 strength:5 decisions:5",
 "Kopfballgefahr":"jumpingreach:30 heading:25 anticipation:15 strength:10 bravery:10 offtheball:10",
 "Defensive Intelligenz":"positioning:4 anticipation:4 concentration:3 decisions:3",
 "Zweikampf":"tackling:4 marking:3 strength:2 bravery:1 balance:1",
 "Lufthoheit":"jumpingreach:4 heading:3 strength:2 bravery:1",
 "Mobilität":"acceleration:4 pace:4 agility:2",
 "Aufbau":"passing:4 vision:3 firsttouch:3 composure:2 decisions:2 technique:1",
 "Absicherung":"positioning:4 anticipation:4 concentration:3 teamwork:2 tackling:2",
 "Flanken":"crossing:4 technique:2 decisions:2 vision:1 dribbling:1",
 "Pressing":"workrate:4 stamina:3 anticipation:2 acceleration:2 teamwork:2",
 "Progression":"passing:3 vision:2 decisions:2 firsttouch:2 dribbling:2 technique:2",
 "Breite":"acceleration:10 pace:10 stamina:12 workrate:12 crossing:12 offtheball:10 dribbling:8 decisions:8 technique:6 firsttouch:5 teamwork:4 vision:3",
 "Standards":"corners:3 freekicktaking:3 penaltytaking:2 technique:2 composure:2",
 "Beidfüßigkeit":"weakerfoot:1",
 "Positionswechsel":"versatility:3 adaptability:2 decisions:3 stamina:2 teamwork:2"
}.items()}

ASSIST={k:model(s) for k,s in {
 "Klassischer Spielmacher":"vision:20 passing:20 decisions:15 technique:12 firsttouch:10 flair:8 anticipation:5 teamwork:5 composure:5",
 "Kreativer Vorlagengeber":"vision:20 flair:18 passing:17 technique:15 decisions:10 firsttouch:8 dribbling:5 agility:4 anticipation:3",
 "Zentraler Chancenproduzent":"vision:18 passing:18 decisions:15 offtheball:10 technique:10 firsttouch:10 flair:8 anticipation:6 composure:5",
 "Tiefer Spielgestalter":"passing:22 vision:20 decisions:18 firsttouch:10 technique:10 positioning:7 teamwork:5 concentration:4 composure:4",
 "Flankenspezialist":"crossing:24 technique:12 decisions:12 acceleration:10 pace:10 dribbling:10 vision:8 offtheball:6 firsttouch:4 stamina:4",
 "Inverser Vorlagengeber":"vision:16 passing:15 dribbling:14 technique:12 decisions:12 flair:10 acceleration:8 agility:6 firsttouch:4 offtheball:3",
 "Vorbereitender Stürmer":"passing:15 vision:15 firsttouch:15 decisions:12 teamwork:10 offtheball:10 technique:8 anticipation:5 strength:5 balance:5",
 "Halbraumspielmacher":"vision:17 passing:15 offtheball:13 decisions:12 technique:12 firsttouch:10 flair:8 agility:6 acceleration:4 anticipation:3",
 "Umschaltspielmacher":"decisions:18 vision:17 passing:15 anticipation:12 firsttouch:10 technique:8 acceleration:8 pace:5 composure:4 teamwork:3",
 "Standardspezialist · Ecken":"corners:35 technique:20 crossing:15 vision:10 decisions:10 composure:10",
 "Standardspezialist · Freistöße":"freekicktaking:35 technique:20 crossing:15 vision:10 decisions:10 composure:10",
}.items()}
ASSIST_CORE={
 "Kreativer Vorlagengeber":{"flair":12,"technique":11},
 "Tiefer Spielgestalter":{"passing":12,"vision":12,"decisions":12},
 "Flankenspezialist":{"crossing":12,"acceleration":11},
 "Inverser Vorlagengeber":{"dribbling":11,"decisions":11},
 "Standardspezialist · Ecken":{"corners":13},
 "Standardspezialist · Freistöße":{"freekicktaking":13},
}

# The tuple describes dimensions, not additional direct attributes. Use sparse, explicit
# combinations so that a single extreme trait does not turn every profile into a match.
GOAL={
 "Eiskalter Vollstrecker":{"Verwertung":75,"Chancenerschließung":25},
 "Strafraumkiller":{"Verwertung":54,"Chancenerschließung":33,"Kopfballgefahr":13},
 "Abstauber":{"Chancenerschließung":60,"Verwertung":40},
 "Tiefenläufer":{"Chancenerschließung":65,"Mobilität":25,"Verwertung":10},
 "Konterstürmer":{"Mobilität":34,"Chancenerschließung":33,"Eigene Chancenerzeugung":19,"Verwertung":14},
 "Kopfballmonster":{"Kopfballgefahr":77,"Verwertung":13,"Chancenerschließung":10},
 "Physischer Mittelstürmer":{"Kopfballgefahr":40,"Verwertung":22,"Belastbarkeit":12,"Chancenerschließung":12,"Kombinationsspiel":14},
 "Pressingstürmer":{"Pressing":53,"Chancenerschließung":25,"Verwertung":22},
 "Technischer Stürmer":{"Eigene Chancenerzeugung":53,"Verwertung":29,"Pressingresistenz":18},
 "Mitspielender Stürmer":{"Kombinationsspiel":44,"Technische Umsetzung":19,"Chancenerschließung":14,"Verwertung":23},
 "Kompletter Torjäger":{"Verwertung":35,"Chancenerschließung":26,"Eigene Chancenerzeugung":23,"Kopfballgefahr":16},
 "Nachstoßender offensiver Mittelfeldspieler":{"Chancenerschließung":51,"Eigene Chancenerzeugung":30,"Verwertung":19},
 "Inverser Flügeltorjäger":{"Eigene Chancenerzeugung":46,"Chancenerschließung":33,"Verwertung":21},
 "Beidfüßiger Vollstrecker":{"Beidfüßigkeit":34,"Verwertung":43,"Chancenerschließung":23},
 "Distanzschussspezialist":{"Distanzschuss":66,"Eigene Chancenerzeugung":16,"Verwertung":18},
 "Versteckter Torjäger":{"Chancenerschließung":38,"Verwertung":39,"Eigene Chancenerzeugung":23},
 "Project 100":{"Verwertung":30,"Chancenerschließung":25,"Physis":12,"Zuverlässigkeit":12,
                 "Eigene Chancenerzeugung":8,"Beidfüßigkeit":5,"Belastbarkeit":5,"Standards":3},
}
GROUPS["Distanzschuss"]=model("longshots:5 technique:2 decisions:2 composure:2")
GOAL_CORE={
 "Eiskalter Vollstrecker":{"finishing":14,"composure":13,"decisions":12},
 "Strafraumkiller":{"finishing":14,"offtheball":13},"Abstauber":{"finishing":13,"anticipation":13},
 "Kopfballmonster":{"jumpingreach":14,"heading":13},"Physischer Mittelstürmer":{"strength":14,"finishing":12},
 "Beidfüßiger Vollstrecker":{"weakerfoot":15,"finishing":13},"Distanzschussspezialist":{"longshots":14},
 "Project 100":{"finishing":14,"offtheball":13,"composure":12},
}

IV={
 "Klassischer Innenverteidiger":{"Defensive Intelligenz":48,"Zweikampf":30,"Lufthoheit":22},
 "Kompromissloser Verteidiger":{"Zweikampf":52,"Absicherung":30,"Lufthoheit":18},
 "Kopfballmonster":{"Lufthoheit":60,"Defensive Intelligenz":24,"Zweikampf":16},
 "Zweikampfmonster":{"Zweikampf":62,"Defensive Intelligenz":24,"Mobilität":14},
 "Schneller Absicherer":{"Mobilität":53,"Absicherung":32,"Zweikampf":15},
 "Ballspielender Innenverteidiger":{"Aufbau":42,"Pressingresistenz":21,"Defensive Intelligenz":22,"Zweikampf":15},
 "Spielaufbauender Innenverteidiger":{"Aufbau":46,"Progression":24,"Zweikampf":12,"Defensive Intelligenz":18},
 "Breiter Innenverteidiger":{"Mobilität":33,"Zweikampf":24,"Progression":25,"Absicherung":18},
 "Herausrückender Innenverteidiger":{"Zweikampf":35,"Defensive Intelligenz":34,"Mobilität":20,"Pressing":11},
 "IV für hohe Defensivlinie":{"Defensive Intelligenz":25,"Mobilität":25,"Zweikampf":18,"Aufbau":12,"Lufthoheit":10,"Zuverlässigkeit":10},
 "IV für tiefe Defensivlinie":{"Defensive Intelligenz":34,"Lufthoheit":32,"Zweikampf":26,"Zuverlässigkeit":8},
 "Pressingresistenter Innenverteidiger":{"Pressingresistenz":50,"Aufbau":22,"Defensive Intelligenz":18,"Zweikampf":10},
 "Linksfüßiger Innenverteidiger":{"Defensive Intelligenz":32,"Zweikampf":20,"Aufbau":24,"Linker Fuß":24},
 "Rechtsfüßiger Innenverteidiger":{"Defensive Intelligenz":32,"Zweikampf":20,"Aufbau":24,"Rechter Fuß":24},
 "Hybrid IV / DM":{"Zweikampf":30,"Aufbau":25,"Pressingresistenz":15,"Positionswechsel":15,"Mobilität":10,"Zuverlässigkeit":5},
 "Hybrid DM / IV":{"Defensive Intelligenz":30,"Technische Umsetzung":25,"Pressingresistenz":15,"Positionswechsel":15,"Mobilität":10,"Zuverlässigkeit":5},
 "Restverteidigungsspezialist":{"Absicherung":52,"Mobilität":25,"Zweikampf":23},
 "Kompletter Innenverteidiger":{"Defensive Intelligenz":25,"Zweikampf":22,"Lufthoheit":18,"Mobilität":16,"Aufbau":19},
}
GROUPS["Linker Fuß"]={"leftfoot":1}
GROUPS["Rechter Fuß"]={"rightfoot":1}

AV={
 "Klassischer Außenverteidiger":{"Absicherung":33,"Zweikampf":23,"Breite":28,"Belastbarkeit":16},
 "Defensiver Außenverteidiger":{"Absicherung":45,"Zweikampf":34,"Mobilität":21},
 "Offensiver Außenverteidiger":{"Breite":65,"Progression":18,"Absicherung":17},
 "Flügelverteidiger":{"Breite":55,"Belastbarkeit":25,"Absicherung":20},
 "Flankenspezialist":{"Flanken":54,"Breite":31,"Chancenerschließung":15},
 "Inverser Außenverteidiger":{"Aufbau":25,"Zweikampf":20,"Spielintelligenz":20,"Pressingresistenz":15,"Physis":15,"Beidfüßigkeit":5},
 "Inverser Flügelverteidiger":{"Aufbau":24,"Eigene Chancenerzeugung":23,"Spielintelligenz":16,"Pressingresistenz":15,"Absicherung":22},
 "Spielmachender Außenverteidiger":{"Aufbau":37,"Spielintelligenz":22,"Technische Umsetzung":18,"Absicherung":23},
 "Einrückender Mittelfeldspieler":{"Technische Umsetzung":30,"Pressingresistenz":25,"Absicherung":25,"Positionswechsel":20},
 "Hybrid AV / DM":{"Zweikampf":26,"Aufbau":25,"Positionswechsel":20,"Absicherung":29},
 "Hybrid AV / ZM":{"Aufbau":26,"Kombinationsspiel":26,"Positionswechsel":20,"Absicherung":28},
 "Hybrid AV / IV":{"Absicherung":28,"Zweikampf":26,"Lufthoheit":20,"Positionswechsel":16,"Aufbau":10},
 "Halbraumspieler":{"Pressingresistenz":28,"Progression":29,"Kombinationsspiel":24,"Absicherung":19},
 "Hinterlaufender Außenverteidiger":{"Breite":45,"Chancenerschließung":26,"Belastbarkeit":19,"Absicherung":10},
 "Vorderlaufender Außenverteidiger":{"Chancenerschließung":35,"Progression":25,"Kombinationsspiel":21,"Absicherung":19},
 "Pressingspezialist":{"Pressing":53,"Zweikampf":23,"Mobilität":24},
 "Kontersicherung":{"Absicherung":46,"Mobilität":35,"Zweikampf":19},
 "Kompletter Außenverteidiger":{"Breite":24,"Absicherung":24,"Zweikampf":14,"Progression":22,"Belastbarkeit":16},
 "Beidseitig einsetzbarer Außenverteidiger":{"Beidfüßigkeit":30,"Breite":24,"Absicherung":28,"Positionswechsel":18},
 "Versteckter Außenverteidiger":{"Breite":34,"Aufbau":14,"Mobilität":21,"Absicherung":31},
}

# Relative to the selected league standard. Every penalty is continuous.
LIMITS={
 "assist":{"passing":12,"vision":12,"decisions":11,"technique":10,"firsttouch":11},
 "goal":{"finishing":12,"composure":11,"offtheball":12},
 "iv":{"tackling":11,"positioning":12,"anticipation":11,"concentration":11},
 "av":{"positioning":10,"stamina":11,"acceleration":11,"decisions":10},
}
SYSTEMS={
 "Neutral":{},
 "Hohe Linie / Gegenpressing":{"Mobilität":36,"Pressing":28,"Absicherung":24,"Belastbarkeit":12},
 "Tiefer Block":{"Absicherung":35,"Zweikampf":25,"Lufthoheit":20,"Mobilität":20},
 "Ballbesitz":{"Aufbau":35,"Pressingresistenz":25,"Spielintelligenz":25,"Absicherung":15},
 "Konter":{"Mobilität":35,"Chancenerschließung":24,"Progression":26,"Zuverlässigkeit":15},
}

"""Deterministic FM27 set-piece proposals. No game writes, no undisclosed engine assumptions."""
from functools import lru_cache
import json
from hashlib import sha256
from datetime import datetime,timezone
TYPES=("Ecke","Direkter Freistoß","Indirekter Freistoß","Einwurf","Elfmeter")
SIDES=("Links","Rechts")
MODES=("Angriff","Abwehr")
GROUPS=("Besetzung","Zweite Bälle","Absicherung")
ATTR={
 "delivery":{"corners":4,"crossing":2,"technique":1,"decisions":1},
 "free":{"freekicktaking":4,"technique":2,"composure":1,"decisions":1},
 "throw":{"longthrows":4,"technique":1,"decisions":1},
 "score":{"penaltytaking":4,"composure":3,"finishing":1},
 "aerial":{"jumpingreach":4,"heading":3,"bravery":1,"strength":1,"anticipation":1},
 "runner":{"offtheball":4,"anticipation":3,"acceleration":1,"finishing":1},
 "second":{"anticipation":3,"decisions":2,"firsttouch":2,"passing":1},
 "cover":{"positioning":3,"anticipation":2,"pace":2,"tackling":1,"concentration":1},
 "mark":{"marking":4,"jumpingreach":2,"positioning":2,"concentration":1,"strength":1},
 "outlet":{"pace":3,"acceleration":2,"firsttouch":2,"offtheball":1},
 "keeper":{"reflexes":3,"handling":2,"oneonones":2,"anticipation":1}
}
RULES={
 "Ecke":"Direkt aus einer Ecke kein Abseits. Beim nächsten Zuspiel gilt wieder die normale Abseitsregel.",
 "Direkter Freistoß":"Ein direkter Freistoß darf direkt ins gegnerische Tor gehen; Abseits gilt regulär.",
 "Indirekter Freistoß":"Vor einem Tor muss ein weiterer Spieler den Ball berühren. Abseits gilt regulär.",
 "Einwurf":"Kein direktes Tor aus einem Einwurf; direkt aus dem Einwurf kein Abseits. Beim nächsten Zuspiel gilt die normale Regel.",
 "Elfmeter":"Beim Strafstoß die vorgesehene Schützenreihenfolge beachten. Die übrigen Spieler bleiben bis zur Ausführung außerhalb der vorgeschriebenen Bereiche."
}
RULE_LINKS={
 "Ecke":"https://www.theifab.com/laws/latest/the-corner-kick/",
 "Direkter Freistoß":"https://www.theifab.com/laws/latest/free-kicks/",
 "Indirekter Freistoß":"https://www.theifab.com/laws/latest/free-kicks/",
 "Einwurf":"https://www.theifab.com/laws/latest/the-throw-in/",
 "Elfmeter":"https://www.theifab.com/laws/latest/the-penalty-kick/"
}
def role(name,p,x,y):return {"role":name,"profile":p,"x":x,"y":y}
BACK=[role("Absicherung innen","cover",.42,.84),role("Absicherung ballfern","cover",.67,.82)]
SECOND=role("Zweiter Ball","second",.51,.64)
PAT={}
def add(t,m,n,goal,criteria,units):PAT[t,m,n]=(goal,criteria,tuple(units))
add("Ecke","Angriff","Kurzer Pfosten","Frühe Hereingabe auf den ersten Kopfball; zweiten Ball aufnehmen.",
    "Erste Kontakte und Abschlüsse je 10 Ecken vergleichen. Zwei Spieler bleiben zur Absicherung.",
    [role("Ausführung","delivery",.03,.06),role("Kurzer Pfosten","aerial",.36,.22),role("Zentraler Zielspieler","aerial",.52,.38),role("Langer Pfosten","runner",.72,.24),SECOND,*BACK])
add("Ecke","Angriff","Langer Pfosten","Ballfern einen Luftzweikampf erzwingen; zentral für eine Ablage bereitstehen.",
    "Gegen eine kurzpfostenstarke Abwehr testen. Weite Hereingaben können mehr Zeit zur Abwehr lassen.",
    [role("Ausführung","delivery",.03,.06),role("Ballfernes Ziel","aerial",.70,.22),role("Ablage aufnehmen","runner",.55,.37),role("Kurze Ablenkung","aerial",.34,.22),SECOND,*BACK])
add("Ecke","Angriff","Kurz und flach","Zwei Anspieloptionen zum Herausziehen eines Verteidigers; keine erzwungene hohe Flanke.",
    "Sicherung halten; nur dann erneut nach innen spielen, wenn der Passweg frei ist.",
    [role("Ausführung","delivery",.03,.06),role("Kurze Option","second",.14,.24),role("Rücklage","second",.31,.48),role("Boxlauf","runner",.58,.33),SECOND,*BACK])
add("Ecke","Abwehr","Hybrid 4+4","Vier Raumaufgaben und vier Gegenspieler-Zuordnungen, Strafraumkante plus Auslass.",
    "Community-Test 27.1.0; auf Fortuna und aktuellem Build neu prüfen. Kein garantierter Vorteil.",
    [role(f"Raum {i+1}","cover",x,.24) for i,x in enumerate((.30,.43,.57,.70))]+
    [role(f"Duell {i+1}","mark",x,.44) for i,x in enumerate((.28,.43,.57,.72))]+[SECOND,role("Auslass","outlet",.56,.86)])
add("Ecke","Abwehr","Tiefe Raumdeckung","Kurzen Pfosten, Fünfmeterraum, langen Pfosten und Strafraumkante abdecken.",
    "Bei unterlegener Luftpräsenz kurze Ablagen und zweite Bälle separat zählen.",
    [role("Kurzer Raum","cover",.30,.25),role("Luftduell zentral","aerial",.48,.29),role("Langer Raum","cover",.70,.25),
     role("Stärksten Gegner decken","mark",.57,.43),SECOND,role("Auslass","outlet",.58,.81)])
add("Direkter Freistoß","Angriff","Direkt aufs Tor","Den besten belegten Schützen setzen, Abpraller und Gegenstoß absichern.",
    "Direkte Freistoßtreffer getrennt von folgenden Aktionen zählen.",
    [role("Freistoßschütze","free",.36,.57),role("Abpraller links","runner",.41,.33),role("Abpraller rechts","runner",.63,.32),SECOND,*BACK])
add("Direkter Freistoß","Abwehr","Mauer und Nachsetzen","Mauer als FM-Aufgabe, dahinter Schusslinie und Abpraller sichern.",
    "Mauergröße und Torwartposition nach Freistoßort im Spiel wählen; Grafik ist nur eine Skizze.",
    [role("Mauer links","cover",.42,.37),role("Mauer Mitte","cover",.49,.37),role("Mauer rechts","cover",.56,.37),
     role("Abpraller","second",.69,.33),role("Torwart","keeper",.53,.08),role("Tiefe sichern","mark",.35,.20)])
add("Indirekter Freistoß","Angriff","Hereingabe und zweite Welle","Gezielte Hereingabe mit mindestens einer Berührung vor dem Abschluss.",
    "Direktschuss nicht einplanen; Ballseite und neue Abseitslinie berücksichtigen.",
    [role("Lieferant","free",.15,.59),role("Hauptziel","aerial",.49,.32),role("Ballferner Lauf","runner",.68,.29),SECOND,*BACK])
add("Indirekter Freistoß","Abwehr","Raum vor dem Tor","Zielspieler decken, zweite Bälle schützen, nicht alle zum Ball ziehen.",
    "Linie passend zum Freistoßort halten. Nach dem ersten Kontakt Neuordnung überprüfen.",
    [role("Naher Raum","cover",.33,.27),role("Luftziel decken","mark",.50,.34),role("Ballferner Raum","cover",.70,.27),
     role("Kante innen","cover",.48,.59),SECOND,role("Auslass","outlet",.57,.81)])
add("Einwurf","Angriff","Sicher ins Spiel","Dreieck aus kurzer Option, Rückspiel und weiterem Mitspieler.",
    "Unter Druck lieber sichern; erst beim nächsten Pass wieder auf Abseits achten.",
    [role("Einwerfer","second",.03,.42),role("Kurze Option","second",.16,.41),role("Rückspiel","cover",.30,.60),
     role("Lauf in die Tiefe","runner",.34,.27),SECOND,*BACK])
add("Einwurf","Angriff","Langer Einwurf","Luftziel und zweite Bälle; nur mit belegtem Einwerfer sinnvoll.",
    "Alternative zur Kurzvariante, keine versprochene Strafraumreichweite.",
    [role("Langer Einwerfer","throw",.03,.41),role("Erster Kontakt","aerial",.38,.29),role("Ablage aufnehmen","runner",.57,.33),SECOND,*BACK])
add("Einwurf","Abwehr","Ballseite schließen","Kurze Rückpassoption zustellen, Zielspieler decken und ballfern absichern.",
    "Nicht auf eine Abseitsfalle direkt aus dem Einwurf verlassen.",
    [role("Kurzen Empfänger decken","mark",.17,.43),role("Einwurfziel decken","aerial",.36,.27),
     role("Rückraum abdecken","cover",.35,.63),role("Ballferne Deckung","cover",.67,.40),SECOND])
add("Elfmeter","Angriff","Schützenreihenfolge","Belegte Elfmeterfähigkeit und Nervenstärke priorisieren.",
    "Drei unterschiedliche Schützen. Andere Positionen sind keine vorgeschlagenen Laufwege.",
    [role("Schütze 1","score",.50,.24),role("Schütze 2","score",.34,.63),role("Schütze 3","score",.66,.63)])
add("Elfmeter","Abwehr","Torwart und Nachschuss","Torwart gesetzt; die Feldspieler bleiben bis zur Ausführung in den zulässigen Bereichen.",
    "Keine vom Spiel nicht erlaubte Torwartposition festlegen. Schussausgang bleibt offen.",
    [role("Torwart","keeper",.5,.075),role("Nachschusszone links","runner",.30,.66),role("Nachschusszone rechts","runner",.70,.66)])
def templates(tactic,mode):
    return [n for typ,m,n in PAT if (typ,m)==(tactic,mode)]
def rating(player,profile):
    weights=ATTR[profile]
    vals=[(k,w,player.get("attributes",{}).get(k)) for k,w in weights.items()]
    hits=[(k,w,v) for k,w,v in vals if type(v) in (int,float) and 1<=v<=20]
    coverage=sum(w for _,w,_ in hits)/sum(weights.values())
    if coverage<.62 or len(hits)<2:return None
    if profile=="throw" and not any(k=="longthrows" for k,_,_ in hits):return None
    return (sum(w*v for _,w,v in hits)/sum(w for _,w,_ in hits),[f"{k} {v:g}" for k,_,v in hits])
def assign(positions,players):
    roster=[p for p in players if isinstance(p.get("name"),str) and type(p.get("uid")) is int][:11]
    if len({p["uid"] for p in roster})!=len(roster):raise ValueError("Spieler-ID doppelt.")
    rating_grid=[]
    for r in positions:
        rating_grid.append([rating(p,r["profile"]) if (r["profile"]=="keeper")==bool(p.get("keeper")) else None for p in roster])
    @lru_cache(maxsize=None)
    def pick(i,used):
        if i==len(positions):return (0,0.,())
        f,q,left=pick(i+1,used);best=(f,q,(None,)+left)
        for j,value in enumerate(rating_grid[i]):
            if value is None or used&(1<<j):continue
            f,q,rest=pick(i+1,used|(1<<j));candidate=(f+1,q+value[0],(j,)+rest)
            if candidate[:2]>best[:2]:best=candidate
        return best
    ids=pick(0,0)[2]
    return [r|({"player":roster[j]["name"],"player_uid":roster[j]["uid"],"evidence":rating_grid[i][j][1]} if j is not None else
               {"player":None,"player_uid":None,"evidence":[]}) for i,(r,j) in enumerate(zip(positions,ids))]
def routine(tactic,mode,side,name,players=()):
    if side not in SIDES:raise ValueError("Unbekannte Seite")
    goal,criteria,base=PAT[tactic,mode,name]
    coords=[r|{"x":round(1-r["x"],4)} if side=="Rechts" else dict(r) for r in base]
    return {"schema":"leo.fm27.set-piece-draft.v1","type":tactic,"mode":mode,"side":side,"name":name,
            "goal":goal,"criteria":criteria,"rules":RULES[tactic],"positions":assign(coords,players)}
def dumps(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False)
def schema(db):
    db.execute("""create table if not exists leo_set_piece_v1(scope text,kind text,mode text,side text,name text,digest text,
        saved text,payload text, primary key(scope,kind,mode,side,name,digest)) without rowid""")
def save(db,scope,plan):
    text=dumps(plan);id=sha256(text.encode()).hexdigest()
    with db:
        schema(db)
        db.execute("insert or ignore into leo_set_piece_v1 values (?,?,?,?,?,?,?,?)",(scope,plan["type"],plan["mode"],plan["side"],plan["name"],id,datetime.now(timezone.utc).isoformat(),text))
    return id
def load(db,scope,tactic,mode,side):
    schema(db)
    return [json.loads(v[0]) for v in db.execute("select payload from leo_set_piece_v1 where scope=? and kind=? and mode=? and side=? order by saved desc limit 25",(scope,tactic,mode,side))]


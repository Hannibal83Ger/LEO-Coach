"""LEO RAG-Light: small, explainable, offline retrieval with abstention.

Only knowledge cards; never match/season facts, raw game files or future holdouts.
Metadata is checked before candidate ranking. FTS5 ranking is deliberately not
treated as calibrated confidence. Curated concepts act as coverage gates.
"""
import json,re,sqlite3,unicodedata,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CARD_PATH=ROOT/"Fussball-Akademie-v0.1.json"
DOMAIN={
 "defensive":("gegentor","verteid","abwehr","restverteidig","absicher","pressing","press","gegenpress","ballverlust","kopfball","deckung","konter","umschalt"),
 "offensive":("chancen","abschluss","xg","torjubel","toresch","schuss","angriff","offensiv","flank","strafraum","abschlussqualit"),
 "mittelfeld":("progressiv","ballbesitz","mittelfeld","spielaufbau","verlager","passspiel","passfortschritt","zwischenlinie","halbraum"),
 "taktik":("taktik","formation","rolle","rollenpass","mentalita","mit ball","ohne ball","mb","ob","in possession","out of possession"),
 "training":("training","trainier","belastung","regeneration","erholung","fitness","taktische effektiv"),
 "scouting":("transfer","scout","gem","kaderplanung","vertrag","pa","potential","marktwert","rolleneign"),
 "aufstellung":("aufstellung","startelf","positionspass","positionvertraut","rolle"),
 "analyse":("analyse","stichprobe","beleg","hypothese","auswertung","vergleich"),
}
# Terms identify what the library actually contains. No generic fallback to random cards.
CONCEPTS={
"K01":("xg","expected goal","chancequalit","abschlussqualit","abschl","chancenverwert","schussqualit"),
"K02":("zwischenlinie","pressing","press","abwehrblock","tiefsteh","hohe linie","abstand","kompakt"),
"K03":("restverteidig","absicher","außenverteid","aussenverteid","aufrück","aufrueck","umschalt","konter"),
"K04":("rollenpass","rolle","positionspass","vertraut","mit ball","ohne ball","mb","ob","in possession","out of possession","systempass"),
"K05":("taktische effektiv","komplex","eingewöh","eingewoeh","taktisch verständ","buy-in","akzeptanz","gegnerinformation","vertraut"),
"K06":("tactical tweak","taktische anpass","situativ","spielverlauf","taktikwechsel","historische taktik","änderung während","aenderung waehrend","matchplan"),
"K07":("ballverlust","schuld","verschuld","verursach","gegento","passkette","torfolge","positionierung","individuell","torwartfehler"),
"K08":("ballbesitz","progressiv","spielaufbau","letzte drittel","linienbruch","linien uberspiel","linien überspiel","passfortschritt"),
"K09":("erhol","regener","belast","training","fitness","spielplan","matchday"),
"K10":("transfer","gem","scout","kaderplanung","potential","pa","preis","systempass","starspieler","intern"),
"K11":("komplex","intensit","pressing","einfach","widersprüch","widerspruech"),
"K12":("stichprobe","vergleich","kleine anzahl","muster","duo","mehrere spiel","statistik","hypothese","gegenprobe","zufall"),
}
CATEGORY={"K01":"Fussballakademie","K02":"Fussballakademie","K03":"Fussballakademie","K04":"FM-Wissen","K05":"FM-Wissen","K06":"FM-Wissen",
 "K07":"Fussballakademie","K08":"Fussballakademie","K09":"Trainerprofil","K10":"Trainerprofil","K11":"Community","K12":"Fussballakademie"}
APPLICATION={
"K01":("Abschluss / Chancenentwicklung","Vergleichbare xG/Schuss- und Torabdeckung sowie Stichprobe","Abschlussquote oder Chancenqualität unterscheiden","Abschlussorte und Chancenqualität prüfen","Mehr Abschlüsse allein können Qualität verschlechtern","xG pro Schuss und Abschlüsse in vergleichbaren Spielen"),
"K02":("Ohne Ball / Pressing","Beobachtete Höhe der Pressing- und Abwehrlinie sowie Abstände","Zwischenlinienraum ist zu groß","Linienabstand mit einer einzelnen Anpassung testen","Höhere Linie kann Raum in deren Rücken öffnen","Gegnerische Anspiele zwischen Linien und Abschlüsse vergleichen"),
"K03":("Umschalten nach Ballverlust","Belegte gegnerische Umschaltsituation und nach Möglichkeit tatsächliche Spielerpositionen","Zentrale Absicherung fehlt","Positionsorientierten Sechser als absichernden Spieler testen","Weniger offensive Unterstützung","Gegnerische Konterabschlüsse und Restverteidigungsabstände vergleichen"),
"K04":("Mit und ohne Ball","Belegte Rollen, Positionsvertrautheit und Attribute beider Phasen","Spieler passt nur in eine der zwei Aufgaben","Rollenpaar oder Spieler auf konkrete Stärken abstimmen","Ein Rollenwechsel kann andere Mitspieleraufgaben verändern","Beide Rollen und beobachtete Leistung getrennt prüfen"),
"K05":("Training / Taktikverständnis","Aktueller taktischer Effektivitätswert oder belegte qualitative Einschätzung, aktuelle Rollen/Trainingsbedarf","Geringes Verständnis oder hohe Komplexität behindert Ausführung","Eine unnötige Anweisung entfernen oder einen Schwerpunkt gezielt trainieren","Weniger taktische Varianten","Verständnis, Belastung und Leistung über mehrere Spiele beobachten"),
"K06":("Situatives Spiel","Bestätigter Matchplan oder protokollierte taktische Änderungen","Tatsächlich gespielte Taktik unterscheidet sich vom aktuellen Save","Änderungszeitpunkt protokollieren","Zusätzlicher Dokumentationsaufwand","Nur gleiche Spielphasen mit belegter Taktik vergleichen"),
"K07":("Ballverlust / Gegentor","Eindeutige Ereignisfolge, Seite, Zeit und Akteur soweit vorhanden","Ein Ereignis könnte an einer kritischen Phase beteiligt sein","Pass-/Ballbesitzfolge im spezifischen Spiel überprüfen","Einzelnen Spieler aufgrund kleiner Stichprobe unfair bewerten","Wiederholte belegte Ereignisfolgen und alternative Ursachen"),
"K08":("Mit Ball / Mittelfeld","Ballbesitz, progressive Pässe und Abschlussdaten aus derselben Stichprobe","Ballzirkulation bringt zu wenig gefährlichen Raumgewinn","Passoptionen zwischen Linien oder Schlüsselpässe gezielt prüfen","Riskantere Pässe können Ballverluste erhöhen","Chancequalität, Schlüsselpässe und progressive Pässe getrennt vergleichen"),
"K09":("Regeneration","Matchtermine; Fitness- und Verletzungsdaten, soweit vorhanden","Belastung übersteigt Erholung","Zwei Erholungseinheiten nach einem Spiel einplanen; übrige Intensität anpassen","Weniger Trainingszeit für andere Inhalte","Fitness, Belastung, Verletzungsrisiko und taktisches Verständnis"),
"K10":("Scouting und Transfers","Rollenanforderung, Leistung, Vertrags- und Kostenbelege","Ein teurer Kandidat ist nicht zwingend der beste Systemspieler","Interne Alternativen und kombinierte Rollenprofile prüfen","Günstigere Alternative kann andere Schwächen haben","Leistung in der Zielrolle und tatsächliche Transferkosten"),
"K11":("Ohne Ball / Komplexität","Aktueller FM-Build, tatsächliche Anweisungen und Belastung; Community-Aussage nicht bestätigt","Einfachere Anweisungen können Komplexität reduzieren","Eine Änderung im Training oder Matchplan testen","Weniger Anpassungsmöglichkeiten","Taktische Effektivität und Resultate unter vergleichbaren Bedingungen"),
"K12":("Alle Phasen / Testdesign","Stichprobe, Gegnerstärke, Heim/Auswärts und Datenabdeckung bekannt","Muster kann auch Zufall oder Kontext sein","Gegenprobe mit nur einer geänderten Einstellung","Mehr Zeit für aussagekräftige Stichprobe","Vergleichbare Spielphasen, Effektgröße und Ausnahmen")
}


PHASES={"K02":["ob"],"K03":["mb","ob"],"K08":["mb"]}
PATCH_QUERY=re.compile(r"\b(?:patch|build|glitch|exploit|bug|broken|op\b|meta\b|27\.\d)",re.I)
STOP={"der","die","das","und","oder","wir","sich","ist","den","dem","ein","eine","einem","einen","wie","was","warum","wann","welche","welcher","welches","nicht","nach","noch","für","fur","bei","kann","können","soll","sollen","unser","unsere","mein","meine","mit","ohne","gegen","dass","sagt","fm27","fm26","fm","leo","the","for","with","from","and","what","how"}
def norm(s):
    s=unicodedata.normalize("NFKC",s).casefold().replace("ß","ss")
    return "".join(c for c in unicodedata.normalize("NFKD",s) if not unicodedata.combining(c))
def has(q,term):
    t=norm(term)
    if len(t)<=3:return bool(re.search(r"\b"+re.escape(t)+r"\b",q))
    return t in q
def domains(q):
    return [k for k,terms in DOMAIN.items() if any(has(q,t) for t in terms)]
def phase_of(q):
    if any(has(q,t) for t in ("mit ball","in possession","mb")) and not any(has(q,t) for t in ("ohne ball","out of possession","ob")):return "mb"
    if any(has(q,t) for t in ("ohne ball","out of possession","ob")) and not any(has(q,t) for t in ("mit ball","in possession","mb")):return "ob"
    return None

def load_cards():
    raw=json.loads(CARD_PATH.read_text(encoding="utf-8"))
    cards=[]
    for base in raw["cards"]:
        k=base["id"]; card={**base}
        card["category"]=CATEGORY.get(k,"Fussballakademie")
        card["fm_major"]=[27] if card["category"] in ("FM-Wissen","Community","Trainerprofil") else []
        # General heuristics are not patch-specific empirical claims.
        card["verified_builds"]=[]
        card["phase"]=PHASES.get(k,["mb","ob"])
        card["side"]="any"
        card["concepts"]=list(CONCEPTS.get(k,()))
        card["knowledge_version"]=raw["version"]
        card["conflict_group"]=None
        ph,pr,hyp,measure,risk,check=APPLICATION[k]
        card.update(phase_detail=ph,required_evidence=pr,hypothesis=hyp,countermeasure=measure,side_effect=risk,evaluation=check)
        card["evidence_status"]="candidate" if "COMMUNITY" in card["trust"] else "documented_or_rule"
        cards.append(card)
    return cards

def allowed(card,area,phase,side,major,build,patch_question):
    if area and area not in card["tags"]:return False
    if phase and phase not in card["phase"]:return False
    if side and card["side"] not in ("any",side):return False
    if card["fm_major"] and major not in card["fm_major"]:return False
    if card["verified_builds"] and build not in card["verified_builds"]:return False
    # Patch-/bug-specific requests must not be satisfied with broad anecdotal cards.
    if patch_question and card["category"]=="Community" and build not in card["verified_builds"]:return False
    return True

class RagBook:
    def __init__(self,cards=None):
        self.cards=load_cards() if cards is None else cards
        self.db=sqlite3.connect(":memory:")
        self.db.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,title,concepts,body, tokenize='unicode61 remove_diacritics 2')")
        self.db.executemany("INSERT INTO docs VALUES(?,?,?,?)",[(c["id"],norm(c["topic"]),norm(" ".join(c["concepts"])),norm(c["lesson"]+" "+c["example"])) for c in self.cards])
        self.by_id={c["id"]:c for c in self.cards}
    def close(self):self.db.close()
    def search(self,question,area=None,phase=None,side=None,major=27,build=None,limit=5):
        start=time.perf_counter();q=norm(question)
        if not isinstance(question,str) or not question.strip():return {"cards":[],"reason":"leere Frage"}
        # Reject off-domain and cross-version patch assertions, not a general search engine.
        patch=bool(PATCH_QUERY.search(question))
        if re.search(r"\b(?:fm ?26|fm ?24)\b",q):major=26 if "26" in q else 24
        inferred=domains(q);phase=phase or phase_of(q)
        hits={}
        for c in self.cards:
            if not allowed(c,area,phase,side,major,build,patch):continue
            if inferred and not set(inferred)&set(c["tags"]) and not area:continue
            found=[t for t in c["concepts"] if has(q,t)]
            if found:hits[c["id"]]=found
        # The relevance gate is actual domain concepts. FTS merely orders admissible candidates.
        if not hits:return {"cards":[],"reason":"kein belegter relevanter Lernbereich","domains":inferred,"phase":phase,"ms":round((time.perf_counter()-start)*1000,3)}
        terms=sorted({w for w in re.findall(r"[a-z0-9]+",q) if len(w)>=3 and w not in STOP})
        tokens=" OR ".join('"'+w+'"' for w in terms[:32])
        scores={}
        if tokens:
            placeholders=",".join("?"*len(hits))
            for i,sc in self.db.execute(f"SELECT id,bm25(docs,0,3,4,1) FROM docs WHERE docs MATCH ? AND id IN ({placeholders})",(tokens,*hits)):
                scores[i]=sc
        order=sorted(hits,key=lambda i:(-len(hits[i]),scores.get(i,0),i))
        picked=order[:max(1,min(6,limit))]
        out=[]
        for i in picked:
            c=self.by_id[i]
            conflicts=[v["id"] for v in self.cards if c.get("conflict_group") and v["id"]!=i and v.get("conflict_group")==c["conflict_group"] and allowed(v,area,phase,side,major,build,patch)]
            out.append({**c,"matched_concepts":hits[i],"conflicting_cards":conflicts})
        return {"cards":out,"reason":"gezielte Wissenskarten, keine Spielbeobachtung","domains":inferred,"phase":phase,"build":build,
                "limited_patch_evidence":patch and not any(build in c["verified_builds"] for c in out),
                "ms":round((time.perf_counter()-start)*1000,3)}
def retrieve(question,**kwargs):
    book=RagBook()
    try:return book.search(question,**kwargs)
    finally:book.close()
def render(result):
    if not result.get("cards"):return ""
    lines=["WISSENSKONTEXT (allgemeine Regeln, keine Feststellungen zu deinem Spiel):"]
    for c in result["cards"]:
        lines.append(f"[{c['id']} | {c['trust']} | {c['category']} | Version {c['knowledge_version']}] {c['lesson']} Voraussetzung für Anwendung: {c.get('required_evidence','Belege prüfen')}. Hypothese: {c.get('hypothesis','')}. Gegenmaßnahme: {c.get('countermeasure','')}. Nebenwirkung: {c.get('side_effect','')}. Erfolgskontrolle: {c.get('evaluation','')}. Quelle: {c['source']}")
        if c.get("conflicting_cards"):lines.append("Widersprechende Kandidaten: "+", ".join(c["conflicting_cards"]))
    if result.get("limited_patch_evidence"):lines.append("Für genau diesen Patch keine bestätigte Community-Aussage vorhanden.")
    return "\n".join(lines)

CARD_REF=re.compile(r"\[(K\d{2,4})\]")
def check_card_references(text,provided):
    allowed_ids=set(provided); valid=[]; unknown=[]
    def repl(m):
        card=m.group(1)
        if card in allowed_ids:
            valid.append(card);return m.group(0)
        unknown.append(card)
        return "[nicht bereitgestellte Wissensquelle: "+card+"]"
    return CARD_REF.sub(repl,text),sorted(set(valid)),sorted(set(unknown))

def factual_only(question):
    """Pure lookup goes to data tools; explanation or mixed question may use knowledge."""
    q=norm(question)
    interpretation=("warum","wieso","ursache","schuld","interpret","analyse","bewert","verbesser","empfehl","vorschlag","hypothese","bedeutet","erklar","was ist","was sind","taktische","risiko","vergleich")
    if any(has(q,t) for t in interpretation):return False
    return any(has(q,t) for t in ("wie viel","wieviel","wann","zeige","zeig","nenne","liste","fakten","ergebnis","ballbesitzquote","xg-wert"))

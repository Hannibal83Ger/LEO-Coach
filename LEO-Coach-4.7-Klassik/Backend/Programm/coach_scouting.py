"""Read-only, bounded bridge from the actual Scouting and Gems result to Leo."""
import scouting as s
import transfer_fees as fees

LIMIT=6

def capture(src,cover,rows,total,page,scope,filters,lens=None):
    if not src or not rows:return None
    ids=tuple(int(r["n"]) for r in rows[:LIMIT])
    details={}
    if lens:
        for r in rows[:LIMIT]:
            details[int(r["n"])]={
                "Gem-Wertung (0–100)":round(r["gemfit"]*5,1),
                "Rollenfit":round(r["rolefit"],2),
                "Rollen":[(p,label) for p,label,*_ in r.get("picks",[])],
                "Umschulung":r.get("pos") if r.get("conversion") else None,
                "Belegte Leistung":r.get("signal")}
            if a:=r.get("advanced"):
                details[int(r["n"])]["Fachbewertung"]={
                    "Profile":a["profile"],"Bewertungen 0–100":a["ratings"],"Stärken":a["parts"],
                    "Warnungen":a["warnings"],"Transfer":a["financial"],"Liga-Werte":a["stats"],
                    "Minuten":a["minutes"],"Vertrauensgrundlage":a["statement"],"System":a["system"],
                    "Kadervergleich":a["current"],"Paarhypothesen":a["pairs"],"Zielstürmerprofil":a["target"],
                    "Spielermerkmale":"Nicht ausgelesen" if a["traits_missing"] else a["traits"]}
    for r in rows[:LIMIT]:
        if isinstance(r,dict) and r.get("age475"):details.setdefault(int(r["n"]),{})["Alters-GEM (TEST, Perzentil)"]=r["age475"]
    return {"src":src,"ids":ids,"details":details,"Datum":cover.get("date"),"Treffer":total,
            "Seite":page+1,"Suche":scope,"Filter":filters,"Gem-Profil":lens}

def context(db,src,snapshot,focused=None):
    if not snapshot or snapshot["src"]!=src:return None
    ids=list(snapshot["ids"])
    if focused is not None and focused not in ids:ids=[focused]+ids[:-1]
    result={k:v for k,v in snapshot.items() if k not in ("src","ids","details")}
    result["Preishinweis"]="Save-Werte ohne belegte EUR-Einheit. Schätzung, Marktwert und Klausel sind verschieden."
    candidates=[]
    result["Suchgrenze"]=snapshot["Filter"].get("Preismodus") or "Der Preisfilter begrenzt den Marktwert, nicht die tatsächliche Ablöse."
    for n in ids:
        r=s.player(db,src,n)
        if r is None:continue
        row={"Name":r["name"],"Verein":r["club"],"Position":r["position"],"Alter":r["age"],
             "Marktwertspanne":[r["value_low"],r["value_high"]],
             "CA":r["ca"],"PA":r["pa"]}
        if n==focused:row["Ausgewählt"]=True
        if facts:=snapshot["details"].get(n):row.update(facts)
        evidence=fees.evidence(db,src,r["tag"])
        e=fees.best(evidence)
        if e:row["Ablösehinweis"]={"Art":"Ausstiegsklausel" if e["kind"]=="clause" else "Eigenes Gebot in Vertragsphase",
                                 "Save-Wert":e["amount"],"Bedingungen":{"Boni":e.get("bonuses"),"Weiterverkauf-Prozent":e.get("resale")}}
        else:
            estimate=fees.estimate(r,snapshot["Datum"]) if snapshot["Datum"] else None
            row["Ablösehinweis"]=({"Art":"Grobe Schätzung","Save-Spanne":[estimate["low"],estimate["high"]]}
                                   if estimate else "Nicht belegt")
        possible=[{"Art":a["label"],"Save-Wert":a["amount"]} for a in evidence if a["kind"]=="conditional"][:3]
        if possible:row["Bedingte Klauseln"]=possible
        candidates.append(row)
    result["Kandidaten (Auszug)"]=candidates
    return result

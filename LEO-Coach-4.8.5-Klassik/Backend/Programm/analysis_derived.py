"""Reproducible, source-labelled ratios. Never divide unpaired or missing values."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Ratio:
    title:str
    numerator:str
    denominator:str
    multiplier:int
    units:str
    why:str

MODEL=(
 Ratio("xG je Schuss","expected_goals","shots",1,"xG","Chancenqualität pro Versuch. Viele Schüsse können trotzdem schlechte Chancen sein."),
 Ratio("Schüsse aufs Tor je 100 Schüsse","shots_on_target","shots",100,"%","Zielgenauigkeit, nicht automatisch Gefährlichkeit."),
 Ratio("Distanzschussanteil","shots_outside_box","shots",100,"%","Anteil der Abschlüsse von außerhalb, sagt nicht, ob jeder einzelne Schuss schlecht war."),
 Ratio("Progressive Pässe je 100 Passversuche","progressive_passes","passes_attempted",100,"je 100","Vorwärtsfortschritt relativ zur Passmenge. Keine Aussage über die Gründe ohne Passwege."),
 Ratio("Pässe ins letzte Drittel je 100 Passversuche","final_third_passes","passes_attempted",100,"je 100","Wie häufig das letzte Drittel relativ zum eigenen Passvolumen erreicht wird."),
 Ratio("Angekommene Pässe je 100 Passversuche","passes_completed","passes_attempted",100,"%","Passsicherheit ohne Aussage über Zielzone oder Risiko."),
 Ratio("Angekommene Flanken je 100 Flanken","crosses_completed","crosses_attempted",100,"%","Wie oft die Hereingabe ankommt, nicht wie gefährlich der Anschluss ist."),
 Ratio("Gewonnene Tacklings je 100 Tacklings","tackles_completed","tackles_attempted",100,"%","Zweikampferfolg bei Tacklings, nicht gesamte Verteidigungsstärke."),
 Ratio("Gewonnene Luftduelle je 100 Luftduelle","headers_won","aerial_challenges_attempted",100,"%","Kopfballduell-Erfolg. Wenige Duelle lassen den Wert stark schwanken."),
)

def each(games):
    """Same paired fixtures per metric for both teams; weight by actual attempts."""
    rows=[]
    for r in MODEL:
        valid=[]
        for g in games:
            stats=(g.get("own") or {},g.get("other") or {})
            values=[(x.get(r.numerator),x.get(r.denominator)) for x in stats]
            if any(n is None or d is None or d<=0 for n,d in values):continue
            if r.units=="%" and any(n>d for n,d in values):continue
            valid.append(values)
        sides=[]
        for i in range(2):
            a=sum(v[i][0] for v in valid);b=sum(v[i][1] for v in valid)
            sides.append({"value":a*r.multiplier/b if b else None,"numerator":a if valid else None,
                          "denominator":b if valid else None})
        rows.append({"title":r.title,"units":r.units,"why":r.why,"paired":len(valid),"possible":len(games),
                     "home":sides[0],"away":sides[1],
                     "formula":r.numerator+" ÷ "+r.denominator+(" × 100" if r.multiplier==100 else "")})
    return rows

def scatter(games):
    points=[]
    for g in games:
        for i,side in enumerate(("own","other")):
            s=g.get(side) or {};n=s.get("shots");x=s.get("expected_goals")
            if n and x is not None:points.append((n,x/n,i,g["date"],g["opponent"]))
    return points

def pair_notes(record,connections,team):
    counts=connections(record,team)
    total=sum(counts.values())
    if not total:return []
    out=[]
    for (a,b),n in counts.most_common(5):
        if not n:continue
        incoming=sum(v for (u,y),v in counts.items() if y==b)
        name=lambda k:record["names"].get((team,k),str(k))
        out.append({"von":name(a),"an":name(b),"angekommen":n,"anteil_aller_gelesenen_verbindungen":n/total,
                    "anteil_beim_empfänger":n/incoming,"basis_team":total,"basis_empfänger":incoming})
    return out

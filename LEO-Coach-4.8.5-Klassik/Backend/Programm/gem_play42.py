"""Cross-role performance search; no inferred match events or tracking."""
from bisect import bisect_left,bisect_right
from collections import defaultdict
from dataclasses import dataclass
import math
from role_panel import natural

MIN_MINUTES=450
MIN_COHORT=12
CUTOFF=55

# Direct season counters, scoped by the reader to first-team league seasons.
M={
 "luft":("Kopfballduelle gewonnen/90","headers_won",None),
 "tackle":("Tacklings gewonnen/90","tackles_completed",None),
 "inter":("Abgefangene Bälle/90","interceptions",None),
 "gewinne":("Ballgewinne/90","possession_won",None),
 "blocks":("Blocks/90","blocks",None),
 "klaer":("Klärungen/90","clearances",None),
 "sicher":("Passquote","passes_completed","passes_attempted"),
 "progress":("Progressive Pässe/90","progressive_passes",None),
 "pass":("Angekommene Pässe/90","passes_completed",None),
 "schluessel":("Entscheidende Pässe/90","key_passes",None),
 "xa":("xA/90","expected_assists",None),
 "flanke":("Angekommene Flanken/90","crosses_completed",None),
 "drib":("Dribblings/90","dribbles",None),
 "sturm":("xG ohne Elfmeter/90","non_penalty_expected_goals",None),
 "tore":("Tore/90","goals",None),
 "vorlagen":("Vorlagen/90","assists",None),
 "druck":("Druckaktionen/90","pressures",None),
 "parade":("Paradenquote","saves","shots_on_target_faced"),
 "luftquote":("Kopfballduellquote","headers_won","aerial_challenges_attempted"),
 "flankenquote":("Flankenquote","crosses_completed","crosses_attempted"),
 "ballverlust":("Ballverluste/90 (weniger besser)","possession_lost",None),
 "fehler":("Fehler mit Torfolge/90 (weniger besser)","mistakes_leading_to_goal",None),

}

GK={"gk"}; DC={"dc","sw"}; FB={"dl","dr","wbl","wbr"}
CM={"dm","mc","amc"}; WM={"ml","mr","aml","amr"}; ST={"stc","amc"}
LOWER_IS_BETTER={"ballverlust","fehler"}
LEFT={"dl","wbl","ml","aml"}; RIGHT={"dr","wbr","mr","amr"}

@dataclass(frozen=True)
class Profile:
 group:str
 title:str
 positions:frozenset
 metrics:tuple
 evidence:str=""

P={}
def add(group,key,title,pos,metrics="",evidence=""):
 P[key]=Profile(group,title,frozenset(pos),tuple(metrics.split()),evidence)

D="Defensive"; C="Mittelfeld"; A="Offensive"
for group,pos,pre in ((D,DC|FB,"d"),(C,CM,"m")):
 add(group,pre+"air","Balleroberer · Luft",pos,"luft")
 add(group,pre+"feet","Balleroberer · Boden",pos,"tackle inter")
 add(group,pre+"both","Balleroberer · Luft + Boden",pos,"luft tackle inter")
 add(group,pre+"all","Allrounder",pos,"gewinne progress sicher")

add(D,"pass","Passgeber",DC|FB,"pass sicher")
add(D,"build","Spielmacher aus der Abwehr",DC|FB,"progress sicher")
add(D,"dconnect","Abwehr · Verbinder",DC|FB,"pass sicher inter","Verbindung von Abwehr zum Mittelfeld benötigt zugeordnete Passwege")
add(D,"box","Abwehr · tief (Boxverteidiger)",DC,"klaer blocks luft","Sicherung im eigenen Strafraum braucht Ortsbelege; Saisonwerte allein zeigen die Höhe der Linie nicht")
add(D,"depth","Abwehr · hoch (Tiefe sichern)",DC|FB,"inter tackle","Herausrücken und Absicherung einer hohen Linie benötigen Szenen mit Position der Abwehrlinie")
add(D,"stop","Defensiver Außen",FB,"tackle inter","Flügelsicherung benötigt Ortsdaten")
add(D,"keeper","Torwart · Schussstopper",GK,"parade")
add(D,"area","Torwart · Strafraumbeherrscher",GK,"","Herauslaufen und Flankenabfangen benötigen Spielszenen")
add(D,"starter","Torwart · Spieleröffner",GK,"progress sicher")
add(D,"dhalf","Halbraum-Sicherer",DC|FB|{"dm"},"inter","Halbraumaktionen nicht im Saisonwert enthalten")
add(D,"dhalfbuild","Halbraum-Aufbauer",DC|FB|{"dm"},"progress","Halbraum und flache Zuspiele benötigen Spielszenen")

add(C,"anchor","Anker",{"dm","mc"},"inter gewinne sicher")
add(C,"dm_wunder","DM – Abräumer & kreativer Direktpass",{"dm"},"luft tackle inter progress schluessel","Die unmittelbare Passfolge nach Ballgewinn zum Stürmer benötigt verknüpfte Ereignisse mit Empfänger; Saisonwerte belegen nur das Leistungsprofil.")
add(C,"tempo","Taktgeber",CM,"pass sicher progress")
add(C,"creator","Spielmacher",CM,"schluessel xa")
add(C,"widewin","Außen · Ballgewinner",FB|WM,"tackle gewinne")
add(C,"cross","Außen · Flankenläufer",FB|WM,"flanke drib")
add(C,"invert","Außen · invertierter Spieler",FB|WM,"progress sicher","Weg nach innen benötigt Ortsdaten")
add(C,"inside","Außen · innerer Offensivspieler",WM,"drib xa","Weg nach innen benötigt Ortsdaten")
add(C,"widehybrid","Außen · Breite + innen",FB|WM,"flanke progress","Wechsel zwischen Flügel und Halbraum benötigt Ortsdaten")
add(C,"press","Pressingjäger",CM|WM,"druck gewinne")
add(C,"resist","Pressinglöser",CM|WM,"sicher drib","Ballaktionen unter Druck benötigen Spielszenen")
add(C,"carry","Raumträger",CM|WM,"drib","Progressive Läufe nicht aus Dribblings ableitbar")
add(C,"b2b","Box-to-Box",CM,"gewinne progress sturm","Läufe zwischen beiden Strafräumen benötigen Spielszenen")
add(C,"mhalf","Halbraum-Anspielstation",CM|WM,"sicher","Anspiele zwischen Linien benötigen Ortsdaten")
add(C,"mhalfcreator","Halbraum-Spielmacher",CM|WM,"schluessel xa","Pässe aus dem Halbraum benötigen Ortsdaten")
add(C,"mhalfrun","Halbraum-Läufer",CM|WM,"drib sturm","Läufe und Nachrücken benötigen Ortsdaten")

add(A,"finisher","Vollstrecker",ST|WM,"tore sturm")
add(A,"target","Zielspieler",ST,"luft sturm","Verwertete Zielspieler-Anspiele benötigen Spielszenen")
add(A,"connect","Stürmer · Verbinder",ST,"sicher schluessel vorlagen")
add(A,"headfin","Torjäger · Kopf",ST,"tore luft","Kopfballtore sind nicht aus Luftduellen und Toren ableitbar")
add(A,"footfin","Torjäger · Fuß",ST,"tore sturm","Tore per Fuß sind nicht aus Toren oder xG ableitbar")
add(A,"mixfin","Torjäger · Kopf + Fuß",ST,"tore luft sturm","Beide Abschlussarten brauchen zugeordnete Torereignisse")
add(A,"strikerall","Stürmer · Allrounder",ST,"sturm tore xa luft sicher")
add(A,"dropst","Stürmer · tief",ST,"pass schluessel xa","Zurückfallen in tiefere Zonen benötigt Ortsdaten")
add(A,"highst","Stürmer · hoch",ST,"sturm tore","Hohe Positionierung und Tiefenläufe benötigen Ortsdaten, nicht Körpergröße")
add(A,"runner","Tiefenläufer",ST|WM,"sturm","Tiefenläufe benötigen Ortsdaten")
add(A,"wing","Klassischer Flügelspieler",WM,"drib flanke")
add(A,"wingcreator","Invertierter Vorbereiter",WM,"schluessel xa","Weg nach innen benötigt Ortsdaten")
add(A,"cut","Nach innen ziehender Torjäger",WM,"sturm tore","Läufe nach innen benötigen Ortsdaten")
add(A,"ahybrid","Flügel · Breite + innen",WM,"flanke sturm","Wechsel der Spur benötigt Ortsdaten")
add(A,"apress","Pressingstürmer",ST|WM,"druck gewinne")
add(A,"achances","Chancenmacher",ST|WM,"schluessel xa")
add(A,"far","Zweiter-Pfosten-Läufer",ST|WM,"sturm","Ballferne Läufe benötigen Ortsdaten")
add(A,"ahalfassist","Halbraum-Vorbereiter",ST|WM,"schluessel xa","Zuspiele aus Halbräumen benötigen Ortsdaten")
add(A,"ahalfgoal","Halbraum-Torjäger",ST|WM,"tore sturm","Laufweg aus dem Halbraum benötigt Ortsdaten")

add(D,"airquality","Luftduell-Spezialist",DC|FB,"luft luftquote")
add(D,"secureline","Risikobewusster Aufbau",DC|FB,"sicher progress ballverlust fehler")
add(C,"securemid","Ballkontrolle unter Risiko",CM|WM,"sicher ballverlust pass","Saisonwerte ohne Druck- oder Situationskontext")
add(C,"crossquality","Flanken-Spezialist (Ertrag + Quote)",FB|WM,"flanke flankenquote")
add(A,"secureconnect","Ballsicherer Verbinder",ST|WM,"sicher schluessel ballverlust")

def value(e,key):
 if not e:return None
 _,field,den=M[key]
 x=e.get(field)
 if x is None or type(x) not in (int,float) or not math.isfinite(x) or x<0:return None
 base=e.get(den or "minutes")
 if type(base) not in (int,float) or not math.isfinite(base) or base<=0:return None
 if den and x>base:return None
 return round(x/base*(100 if den else 90),2)

def bench(pool):
 """Pool entries are (position codes, season doc). No mixed competitions."""
 bins=defaultdict(list)
 unique={ (p.positions,k) for p in P.values() for k in p.metrics }
 index=defaultdict(set)
 for pos,k in unique:
  for code in pos:index[code].add((pos,k))
 memo={}
 for codes,e in pool:
  comp=e.get("benchmark") if e else None
  if not comp or (e.get("minutes") or 0)<MIN_MINUTES:continue
  keys=memo.get(codes)
  if keys is None:keys=memo[codes]=set().union(*(index[c] for c in codes))
  vv={}
  for pos,k in keys:
   if k not in vv:vv[k]=value(e,k)
   if vv[k] is not None:bins[(comp,pos,k)].append(vv[k])
 for v in bins.values():v.sort()
 return bins

def evaluate(position,e,chosen,side,zone,bins):
 codes=natural(position);e=e or {};mins=e.get("minutes") or 0
 if side!="Egal" and codes:
  if (side in ("Links","Beidseitig") and not codes&LEFT or
      side in ("Rechts","Beidseitig") and not codes&RIGHT):return None
 lines=[];must=[];bonus=[]
 for key,req in chosen:
  p=P[key]
  compatible=bool(codes&p.positions) if codes else None
  evidence=[]
  for k in p.metrics:
   x=value(e,k);base=bins.get((e.get("benchmark"),p.positions,k),())
   rank=(50*(bisect_left(base,x)+bisect_right(base,x))/len(base)
         if x is not None and len(base)>=MIN_COHORT and mins>=MIN_MINUTES else None)
   if rank is not None and k in LOWER_IS_BETTER:
    # A non-negative adverse counter at its absolute floor is not worse
    # because many peers tie at zero. No claim of causal responsibility.
    rank=100 if x==0 else 100-rank
   evidence.append((M[k][0],x,round(rank) if rank is not None else None,len(base)))
  scored=[v for _,_,v,_ in evidence if v is not None]
  avg=round(sum(scored)/len(scored)) if scored else 0
  reason=[]
  if compatible is None or (not codes and side!="Egal"):reason.append("Position nicht belegt")
  if mins<MIN_MINUTES:reason.append("Unter 450 Ligaminuten")
  if not evidence or len(scored)<len(evidence):reason.append("Saisonwerte oder Vergleichsgruppe fehlen")
  if p.evidence:reason.append(p.evidence)
  if compatible is False or (scored and min(scored)<CUTOFF):state="nein"
  elif reason:state="prüfen"
  else:state="passt"
  lines.append((p.title,req,state,evidence,reason))
  (must if req=="Muss" else bonus).append((state,avg))
 if any(x=="nein" for x,_ in must):return None
 if not must and bonus and all(x=="nein" for x,_ in bonus):return None
 state="prüfen" if zone!="Egal" or (any(x!="passt" for x,_ in must) if must else not any(x=="passt" for x,_ in bonus)) else "passt"
 return {"status":state,"lines":lines,"minutes":mins,"comp":e.get("competition") or "Liga nicht zugeordnet",
         "zone":zone,"side":side,"must":min((v for _,v in must),default=0),
         "bonus":sum(v for s,v in bonus if s=="passt")+sum(v for s,v in bonus if s=="prüfen")/4}


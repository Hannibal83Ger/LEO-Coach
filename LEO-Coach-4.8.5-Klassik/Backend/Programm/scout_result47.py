"""Transparent, sortable projection of the exact selected LEO search criteria.
Percentiles are league/position cohort performance, not match probabilities.
Attribute axes are 0-100 indices. No missing value is imputed.
"""
from gem_play42 import P
from ability_compass46 import NAMES,CORE
from bisect import bisect_left,bisect_right
import json,math,os

CORE_WEIGHT=.65

def core_enabled(chosen,ability,pick=("","","")):
 return bool(chosen or any(k in CORE for k,_ in ability) or any(pick[1:]))

def core_result(gate,axes):
 # The same FM attribute counts only once even if multiple roles/axes request it.
 checks=list(gate.get("checks",[]))
 required=[x for x in checks if x.get("required")]
 explicit=[x for d in axes.values() for x in d.get("critical",[])]
 selected=(required or ([] if explicit else checks))+explicit
 unique={};weight={}
 for x in selected:
  key=x.get("key");v=x.get("value")
  if not key:continue
  if key in unique and unique[key]!=v:unique[key]=None
  else:unique[key]=v
  # Different sources may emphasize the same attribute; count it once.
  weight[key]=max(weight.get(key,0),x.get("weight",1))
 if not unique:return None,False,0,0
 valid={k:v for k,v in unique.items() if type(v) is int and 1<=v<=20}
 score=round(5*sum(v*weight[k] for k,v in valid.items())/sum(weight.values()),1) if len(valid)==len(unique) else None
 return score,True,len(valid),len(unique)

def columns(chosen,ability,pick=("","",""),squad=False):
 if not chosen and not ability and not any(pick[1:]):return (("squad471","KADER +/-",100),("squadstatus471","TRANSFERZIEL",140),("why47","VERDRÄNGT WEN?",340)) if squad else ()
 return (("relative47","VERGLEICH /100",125),("match47","SUCHINDEX /100",115),
         *((("core47","KERNATTRIBUTE /100",145),) if core_enabled(chosen,ability,pick) else ()),
         *((("squad471","KADER +/-",100),("squadstatus471","TRANSFERZIEL",140)) if squad else ()),
         *((("f47_role","FM-ROLLE /100",125),) if any(pick[1:]) else ()),
         *((("critical471","KRITISCHE GRENZEN",135),) if chosen or any(pick[1:]) else ()),
         *((f"p47_{k}",P[k].title+" /100",max(95,min(190,12+len(P[k].title)*7))) for k,_ in chosen),
         *((f"a47_{k}",NAMES[k]+" /100",max(100,min(180,12+len(NAMES[k])*7))) for k,_ in ability),
         ("coverage47","BELEGE",90),("why47","WARUM TREFFER?",340))

def weights_for(chosen,ability,saved=None,pick=("","","")):
 saved=saved or {}
 return {**({"f47_role":saved.get("f47_role",2)} if any(pick[1:]) else {}),**{f"p47_{k}":saved.get(f"p47_{k}",2 if req=="Muss" else 1) for k,req in chosen},
         **{f"a47_{k}":saved.get(f"a47_{k}",2) for k,_ in ability}}

def read_weights(root):
 try:
  result=json.loads((root/"LEO-Suchgewichte.json").read_text(encoding="utf-8"))
  return {k:v for k,v in result.items() if isinstance(k,str) and k.startswith(("p47_","a47_","f47_")) and type(v) in (int,float) and math.isfinite(v) and 0<=v<=100}
 except (OSError,ValueError,TypeError,AttributeError):return {}

def save_weights(root,weights):
 target=root/"LEO-Suchgewichte.json";tmp=target.with_suffix(".tmp")
 tmp.write_text(json.dumps(weights,ensure_ascii=False,indent=2),encoding="utf-8");os.replace(tmp,target)

def project(row,chosen,ability,saved=None,pick=("","","")):
 if not chosen and not ability and not any(pick[1:]):
  k=row.get("squad471")
  return {"values":{"squad471":k.get("delta"),"squadstatus471":k["status"],"why47":k["detail"]},"texts":{"squad471":"-" if k.get("delta") is None else f'{k["delta"]:+.1f}',"squadstatus471":k["status"],"why47":k["detail"]},"why":[k["detail"]],"excluded":False} if k else {}
 weights=weights_for(chosen,ability,saved,pick);perf=row.get("performance42") or {};lines=perf.get("lines") or []
 axes=row.get("ability46") or {};values={};texts={};why=[];parts=[];used=total=0
 k=row.get("squad471")
 if k:
  values["squad471"]=k.get("delta");texts["squad471"]="-" if k.get("delta") is None else f'{k["delta"]:+.1f}'
  values["squadstatus471"]=texts["squadstatus471"]=k["status"];why.append(k["detail"])
 gate=row.get("critical471") or {}
 excluded=perf.get("status")=="ausgeschlossen" or gate.get("status")=="stop"
 if gate:
  values["critical471"]={"ok":2,"offen":1,"stop":0}[gate["status"]]
  texts["critical471"]={"ok":"OK","offen":"?","stop":"STOP"}[gate["status"]]+f' {gate["passed"]}/{gate["total"]}'
  why.extend(["TEST · "+gate["level"]]+gate["failures"]+gate["unknown"]+gate["warnings"])
 if "f47_role" in weights:
  v=gate.get("role_score");values["f47_role"]=v;texts["f47_role"]=f"{v:.1f}".replace(".",",") if v is not None else "-"
  why.append(f"FM-Rollenfit: {v:.1f}/100" if v is not None else "FM-Rolle nicht vollständig bewertbar")
  total+=1;used+=int(v is not None);parts.append((v,weights["f47_role"]))
 for i,(k,req) in enumerate(chosen):
  p=P[k];line=lines[i] if i<len(lines) else None
  valid=bool(line and line[0]==p.title and line[1]==req and len(line[3])==len(p.metrics))
  samples=line[3] if valid else []
  ranks=[x[2] for x in samples if x[2] is not None];n=len(p.metrics)
  actual=len(ranks);used+=actual;total+=n+int(bool(p.evidence))
  # A non-numeric profile with no metric still has a missing evidence requirement.
  if n==0 and not p.evidence:total+=1
  score=round(sum(ranks)/n,1) if n and actual==n else None
  state=line[2] if valid else "prüfen"
  coverage=f"{actual}/{n}" if n else "Ortsbeleg fehlt"
  reason="; ".join(line[4]) if valid and line[4] else ""
  values["p47_"+k]=score
  texts["p47_"+k]=("-" if score is None else f"{score:.1f}".replace(".",",")+("?" if state=="prüfen" else ""))
  why.append(f"{p.title} ({req}): "+(f"{score:.1f}/100" if score is not None else "nicht vollständig bewertbar")+f" · {state} · {coverage}"+(" · "+reason if reason else ""))
  if gate.get("profile_states",{}).get(k)=="stop":
   texts["p47_"+k]+=" !"
   # A failed bonus contributes no credit, without failing other Muss gates.
   if req=="Bonus":score=0
  parts.append((score,weights["p47_"+k]))
 for k,threshold in ability:
  d=axes.get(k) or {};v=d.get("value") if d.get("complete") else None
  total+=1;used+=int(v is not None)
  values["a47_"+k]=v;texts["a47_"+k]=f"{v:.1f}".replace(".",",") if v is not None else "-"
  why.append(f"{NAMES[k]}: "+(f"{v:.1f} ≥ {threshold:g}" if v is not None else "Wert fehlt"))
  if d.get("critical"):
   why.append("Kernwerte: "+", ".join(f"{x['label']} {x['value']}/{x['min']}" for x in d["critical"]))
  parts.append((v,weights["a47_"+k]))
 if perf.get("zone","Egal")!="Egal":total+=1;why.append("Halbraum: Ortsbelege fehlen")
 if perf.get("side","Egal")!="Egal":
  total+=1
  from role_panel import natural
  from gem_play42 import LEFT,RIGHT
  codes=natural(row.get("position") or "")
  side=perf["side"]
  verified=bool(codes and (side not in ("Links","Beidseitig") or codes&LEFT) and (side not in ("Rechts","Beidseitig") or codes&RIGHT))
  used+=int(verified)
  why.append("Positionsseite: "+("belegt" if verified else "prüfen"))
 parts=[(v,w) for v,w in parts if w>0]
 secondary=sum(v*w for v,w in parts)/sum(w for _,w in parts) if parts and all(v is not None for v,_ in parts) else None
 core,has_core,core_used,core_total=core_result(gate,axes)
 if has_core:
  values["core47"]=core
  texts["core47"]=f"{core:.1f}".replace(".",",") if core is not None else "?"
  used+=core_used;total+=core_total
  why.append(f"Kernattribute: {core_used}/{core_total} belegt; rollenspezifisch gewichtet; 65 % Kernwerte / 35 % restliche Kriterien.")
 # With disabled secondary criteria, the core remains the entire index.
 if excluded or (has_core and core is None):score=None
 elif has_core and not parts:score=core
 elif has_core and secondary is not None:score=round(CORE_WEIGHT*core+(1-CORE_WEIGHT)*secondary,1)
 elif not has_core and secondary is not None:score=round(secondary,1)
 else:score=None
 # Missing spatial facts remain visible and are never interpreted as proven.
 uncertain=used<total or bool(perf and perf.get("status")!="passt")
 coverage=round(100*used/total,1) if total else None
 values.update(match47=score,coverage47=coverage,why47=" | ".join(why))
 texts.update(match47=("STOP" if excluded else "-" if score is None else f"{score:.1f}".replace(".",",")+("?" if uncertain else "")),
              coverage47=f"{used}/{total}" if total else "-",why47=values["why47"])
 values["relative47"]=None;texts["relative47"]="-"
 return {"values":values,"texts":texts,"why":why,"uncertain":uncertain,"weights":weights,"excluded":excluded,"has_core":has_core}

def common_comparison(rows,chosen,ability,saved=None,pick=("","","")):
 weights={k:w for k,w in weights_for(chosen,ability,saved,pick).items() if w>0}
 if not weights:return
 valid=[r["result47"] for r in rows if r.get("result47") and not r["result47"]["excluded"] and (not r["result47"].get("has_core") or r["result47"]["values"].get("core47") is not None) and all(r["result47"]["values"].get(k) is not None for k in weights)]
 n=len(valid)
 if n<12:
  for r in rows:
   if r.get("result47"):r["result47"]["comparison_note"]=f"Vergleich: {n} vollständige Treffer; mindestens 12 benötigt."
  return
 bins={k:sorted(d["values"][k] for d in valid) for k in weights}
 total=sum(weights.values())
 core_bins=sorted(d["values"]["core47"] for d in valid if d["values"].get("core47") is not None)
 for d in valid:
  ranks={k:50*(bisect_left(bins[k],d["values"][k])+bisect_right(bins[k],d["values"][k]))/n for k in weights}
  second=sum(ranks[k]*weights[k] for k in weights)/total
  if d.get("has_core"):
   c=d["values"].get("core47")
   if c is None or len(core_bins)!=n:continue
   core_rank=50*(bisect_left(core_bins,c)+bisect_right(core_bins,c))/n
   score=round(CORE_WEIGHT*core_rank+(1-CORE_WEIGHT)*second,1)
  else:score=round(second,1)
  d["values"]["relative47"]=score;d["texts"]["relative47"]=f"{score:.1f}".replace(".",",")+("?" if d["uncertain"] else "")
  d["comparison_note"]=f"Gleiche Treffergruppe (n={n}): "+", ".join(f"{("FM-Rollenfit" if k=="f47_role" else P[k[4:]].title if k.startswith('p47_') else NAMES[k[4:]])} {ranks[k]:.1f} (Gewicht {100*weights[k]/total:.0f} %)" for k in weights)


def rank(rows,key,descending):
 known=[];missing=[]
 for r in rows:
  d=r.get("result47",{});v=d.get("values",{}).get(key)
  (missing if v is None or v=="" else known).append((v,r))
 known.sort(key=lambda t:t[0].casefold() if isinstance(t[0],str) else t[0],reverse=descending)
 if key in ("match47","relative47"):
  missing.sort(key=lambda t:(t[1].get("result47",{}).get("values",{}).get("core47") or -1),reverse=True)
 return [r for _,r in known+missing]

def explanation(row):
 d=row.get("result47",{})
 if not d:return ""
 return "\n".join(d["why"]+([d["comparison_note"]] if d.get("comparison_note") else []))

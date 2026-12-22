"""Conservative, explainable role and adjacent-position recommendations."""
import json
import gem_model as gm
import role_panel as rp
import profil_de as pr

NEAR={
 "dc":("dm","mc","dl","dr"),"sw":("dc","dm"),
 "dm":("mc","dc","amc"),"mc":("dm","amc","ml","mr"),"amc":("mc","stc","aml","amr"),
 "dl":("wbl","dc","ml","dm"),"dr":("wbr","dc","mr","dm"),
 "wbl":("dl","ml","aml"),"wbr":("dr","mr","amr"),
 "ml":("aml","wbl","mc"),"mr":("amr","wbr","mc"),
 "aml":("ml","amc","stc"),"amr":("mr","amc","stc"),"stc":("amc","aml","amr"),
}
LABEL={rp.key(k):name for entries in pr.GROUPS.values() for k,name in entries}
def position_ratings(raw):
    answer={}
    try:r=json.loads(raw)
    except (ValueError,TypeError):return answer
    for k,v in r:
        if k.startswith("Positionswert ") and type(v)==int and 1<=v<=20:answer[k.split()[-1]]=v
    return answer
def recommend(raw,positions):
    have=rp.natural(positions)
    if not have:return None,None
    attrs=rp.attributes(raw)
    rated=position_ratings(raw)
    def score(p):
        x=gm.fit_player(attrs,p,(p,"",""))
        if not x:return None
        fit,_,picks=x
        names=[]
        evidence=set()
        coverage=1
        for phase,name,(v,known,total) in picks:
            r=next((r for (ph,_),r in rp.catalog().items() if ph==phase and rp.label(r)==name and p in r["positions"]),None)
            if r:evidence.update(rp.key(k) for k in r["key_attributes"])
            coverage=min(coverage,known/total)
            names.append((phase,name))
        ranked=sorted(((attrs[k],LABEL.get(k,k)) for k in evidence if k in attrs),key=lambda y:(-y[0],y[1]))
        return {"pos":p,"fit":fit,"roles":names,"rating":rated.get(p),"strengths":ranked[:3],"coverage":coverage}
    natural=[x for p in sorted(have) if (x:=score(p))]
    if not natural:return None,None
    native=max(natural,key=lambda x:x["fit"])
    if have=={"gk"}:return native,None
    close=set(q for p in have for q in NEAR.get(p,()))
    sides={"dl":"dr","dr":"dl","wbl":"wbr","wbr":"wbl","ml":"mr","mr":"ml","aml":"amr","amr":"aml"}
    mirrored={sides[p] for p in have if p in sides}
    possible=set(rp.POSITIONS)-have-{"gk","sw"}
    scored=[x for p in sorted(possible) if (x:=score(p)) and x["coverage"]>=.80]
    def variant(x):
        x["delta"]=x["fit"]-native["fit"]
        if x["delta"]>= (.55 if x["pos"] in close or x["pos"] in mirrored else .90):
            x["kind"]="better"
        elif x["pos"] in mirrored and abs(x["delta"])<=.25:
            x["kind"]="side"
        else:return None
        return x
    possible=[x for v in scored if (x:=variant(v))]
    if not possible:return native,None
    possible.sort(key=lambda x:(x["kind"]=="better",x["fit"]+(x["rating"] or 0)*.025-(0 if x["pos"] in close or x["pos"] in mirrored else 1.25)),reverse=True)
    first,*rest=possible
    first["alternatives"]=rest[:2]
    return native,first

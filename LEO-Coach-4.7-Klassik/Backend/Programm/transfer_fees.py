"""Ablösesignale aus exakt demselben lokalen Save. Keine Preisprognosen."""
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import hashlib,json,sys,sqlite3
import scouting as s
import save_source as live

SCHEMA="""create table if not exists fee_signals(src text,uid text,doc text,primary key(src,uid));
create table if not exists fee_scan(src text primary key,info text);
"""
CLAUSES={
 "MINIMUM_FEE_RELEASE":"Allgemeine Ausstiegsklausel",
 "MINIMUM_FEE_RELEASE_FOREIGN":"Nur für ausländische Vereine",
 "MINIMUM_FEE_RELEASE_DOMESTIC":"Nur für inländische Vereine",
 "MINIMUM_FEE_RELEASE_DOMESTIC_HIGHER_DIVISION":"Nur für inländische Vereine einer höheren Liga",
 "RELEGATION_RELEASE":"Bei Abstieg",
 "NON_PROMOTION_RELEASE":"Bei Nichtaufstieg",
}
def info(db,src):
    try:x=db.execute("select info from fee_scan where src=?",(src,)).fetchone()
    except sqlite3.OperationalError:return None
    return json.loads(x[0]) if x else None
def evidence(db,src,uid):
    if not uid:return []
    try:x=db.execute("select doc from fee_signals where src=? and uid=?",(src,str(uid))).fetchone()
    except sqlite3.OperationalError:return []
    return json.loads(x[0]) if x else []
def code(v):
    x=getattr(v,"label",v)
    return getattr(x,"name",x if isinstance(x,str) else "")
def money(v):
    return int(v) if type(v)==int and 0<=v<=10_000_000_000 else None
def clauses(r,today):
    if not r.player_uid or not r.club_uid or not isinstance(today,date):return []
    start,end=r.start,r.end
    if not isinstance(start,date) or not isinstance(end,date) or not start<=today<end:return []
    out=[]
    for c in r.clauses or ():
        k=code(c.kind)
        a=money(c.value)
        if k not in CLAUSES or a is None or a==0:continue
        expiry=None
        if k in ("MINIMUM_FEE_RELEASE_DOMESTIC","MINIMUM_FEE_RELEASE_DOMESTIC_HIGHER_DIVISION") and type(c.parameter)==int and 0<c.parameter<=3660:
            expiry=start+timedelta(days=c.parameter)
            if expiry<=today:continue
        plain=k=="MINIMUM_FEE_RELEASE" and c.parameter is None
        text=CLAUSES[k] if k!="MINIMUM_FEE_RELEASE" or plain else "Ausstiegsklausel mit Zusatzbedingung"
        out.append({"kind":"clause" if plain else "conditional","amount":a,"label":text,
                    "club":r.club_name or "","expiry":str(expiry) if expiry else None})
    return out
def offer(r,buyer_uid):
    if not buyer_uid or r.buyer_club_uid!=buyer_uid or not r.player_uid:return None
    k=code(r.status)
    if k not in ("CONTRACT","SUBMITTED"):return None
    base=money(r.fee)
    if base is None:return None
    rates=[money(x.fee) for x in (r.installment_fees or ())]
    incomplete=any(x is None for x in rates)
    fixed=base+sum(x for x in rates if x is not None)
    if fixed>10_000_000_000:return None
    bonuses=[]
    for name,l in (("Liga-Einsätze",r.appearance_fees or ()),("Länderspiele",r.international_appearance_fees or ())):
        for a in l:
            if money(a.fee) is not None and type(a.appearances)==int and 0<a.appearances<=2000:
                bonuses.append((name,a.appearances,a.fee))
    own="negotiating" if k=="CONTRACT" else "pending"
    return {"kind":own,"amount":fixed,"base":base,"rates":sum(x for x in rates if x is not None),
            "label":"Eigenes Gebot in Vertragsphase" if k=="CONTRACT" else "Eigenes Gebot (Antwort offen)",
            "club":r.seller_club_name or "","date":str(r.submitted_on) if r.submitted_on else None,
            "bonuses":bonuses,"resale":r.next_sale_profit_percent,"incomplete":incomplete}
def best(rows):
    for k in ("negotiating","clause"):
        a=[x for x in rows if x["kind"]==k and not x.get("incomplete")]
        if a:
            if k=="negotiating":return max(a,key=lambda x:(x.get("date") or "",x["amount"]))
            return min(a,key=lambda x:x["amount"])
    return None

def load(root,src,path):
    with closing(s.open_db(root)) as db:
        db.executescript(SCHEMA)
        seen=info(db,src)
        if seen:return seen
        path=Path(path).resolve(strict=True)
        st=live.sig(path)
        exact="fm27:"+hashlib.sha256((live.info_key(root,path)+str(st)).encode()).hexdigest()
        if exact!=src:raise ValueError("Spielstand geändert")
        vend=str(Path(__file__).with_name("vendor"))
        if vend not in sys.path:sys.path.insert(0,vend)
        import fmsave
        from fmsave._errors import FmsaveError
        rows={}
        m={"contracts":False,"bids":False,"unconditional":0,"conditional":0,"accepted":0,"pending":0}
        with fmsave.open(path) as fm:
            today=fm.info.game_date
            try:
                for c in fm.contracts():
                    a=clauses(c,today)
                    if a:rows.setdefault(str(c.player_uid),[]).extend(a)
                m["contracts"]=True
            except (FmsaveError,OSError,ValueError,RuntimeError,AttributeError,NotImplementedError):
                # If reader failed, discard partial contract claims rather than call them verified.
                rows={}
            try:
                managed={x.club_uid for x in fm.managed_clubs() if x.club_uid}
                if len(managed)==1:
                    own=next(iter(managed));bids={}
                    for r in fm.transfer_offers():
                        a=offer(r,own)
                        if a:bids.setdefault(str(r.player_uid),[]).append(a)
                    for uid,a in bids.items():rows.setdefault(uid,[]).extend(a)
                    m["bids"]=True
            except (FmsaveError,OSError,ValueError,RuntimeError,AttributeError,NotImplementedError):pass
        if live.sig(path)!=st:raise ValueError("Spielstand beim Lesen geändert")
        m["unconditional"]=sum(best([x for x in a if x["kind"]=="clause"]) is not None for a in rows.values())
        m["conditional"]=sum(any(x["kind"]=="conditional" for x in a) for a in rows.values())
        m["accepted"]=sum(any(x["kind"]=="negotiating" for x in a) for a in rows.values())
        m["pending"]=sum(any(x["kind"]=="pending" for x in a) for a in rows.values())
        with db:
            db.executemany("insert or replace into fee_signals values (?,?,?)",((src,k,json.dumps(a,ensure_ascii=False)) for k,a in rows.items()))
            db.execute("insert or replace into fee_scan values (?,?)",(src,json.dumps(m)))
        return m

def estimate(player,today,raw_cells=None):
    """Planning range, not a quoted or statistically calibrated price.

    Uses the contract-duration component of FMSuperScout's MIT feeMultiplier.
    This file reader has no reliable sale status, willingness, buyer premium or bids
    from rivals. Leave enough room rather than fabricate these missing inputs.
    """
    base=money(player["value_high"])
    if not base or not player["club"]:return None
    try:
        until=(raw_cells.get("vertragend",raw_cells.get("contractend")) if raw_cells is not None else
               next(v for k,v in json.loads(player["raw"]) if str(k).casefold() in ("vertrag · end","vertrag bis","contract end")))
        end=date.fromisoformat(until)
        day=date.fromisoformat(today) if isinstance(today,str) else today
        if not isinstance(day,date) or end<=day:return None
    except (ValueError,TypeError,StopIteration):return None
    months=(end-day).days/30.4375
    scale=min(1.35,max(.60,.70 + .014*months))
    age=player["age"]
    if isinstance(age,int) and age>=31:scale*=.8
    elif isinstance(age,int) and age>=29:scale*=.9
    elif isinstance(age,int) and age<=23:scale*=1.05
    center=base*scale
    step=1000 if center<=250_000 else 10000 if center<=2_500_000 else 100000 if center<=20_000_000 else 500000
    floor=max(0,int(center*.65)//step*step)
    ceil=(int(center*1.65)+step-1)//step*step
    if ceil<=floor:return None
    return {"low":floor,"high":ceil,"months":round(months),"base":base,
            "note":"Grobe Spanne für die Planung. Verkaufsliste, Verhandlungsbereitschaft und Konkurrenzgebote fehlen."}

"""Own-team event projection. No inference of tracking identity or historical tactic."""
from collections import Counter
from math import isfinite

def project(game,passes,crosses,shots,actions):
    people=(game.get('event_players') or {}).get('own') or {}
    lookup={str(k):v for k,v in people.items() if v.get('name')}
    ids=Counter(p.get('id') for p in lookup.values())
    def who(k):
        p=lookup.get(str(k),{})
        return p.get('name'), p.get('id') if ids[p.get('id')]==1 else None
    def xy(v):
        if isinstance(v,(list,tuple)) and len(v)==2 and all(type(z) in (float,int) and isfinite(z) and abs(z)<=1 for z in v):
            return [(v[0]+1)/2,(1-v[1])/2]
    out=[]
    cross_ids={r['id'] for r in crosses if r.get('id') is not None}
    for kind,rows in [('Pass',passes),('Flanke',crosses),('Schuss',shots),('Aktion',actions)]:
        for r in rows:
            name,uid=who(r.get('actor'))
            receiver,rid=who(r.get('receiver')) if kind in ('Pass','Flanke') else (None,None)
            x,y=xy(r.get('start')),xy(r.get('end'))
            depth=(r['end'][1]-r['start'][1])/2 if x and y else None
            event=r.get('event') if kind=='Schuss' else r.get('id')
            out.append(dict(actor=name,uid=uid,receiver=receiver,rid=rid,kind=kind,
                detail=r.get('type') or r.get('result') or r.get('outcome') or kind,
                minute=r.get('minute'),start=x,end=y,completed=r.get('completed'),key=r.get('key_pass'),
                counted=r.get('counted'),xg=r.get('xg'),goal=kind=='Schuss' and r.get('result')=='Tor',
                duplicate=kind=='Pass' and event in cross_ids,
                gain=kind=='Pass' and r.get('completed') is True and depth is not None and depth>=.09,
                entry=kind=='Pass' and r.get('completed') is True and bool(x and y and x[1]>1/3>=y[1]),
                restart=r.get('restart')))
    return out

def verified_runs(src,branch,mid,revision,team,view):
    """Only independent segments already aligned to the saved match. Never infer identity."""
    import json
    from pathlib import Path
    p=Path(src).parent/'LEO-Routen'/f'{mid}.json'
    if not p.is_file():return []
    try:
        if p.stat().st_size>8_000_000:return []
        data=json.loads(p.read_text(encoding="utf-8-sig"))
        if not isinstance(data,dict):return []
        expected=dict(schema='leo.routes.v1',branch=branch,match=mid,revision=revision,team=team,
                      frame='point01',identity_verified=True,geometry_verified=True)
        if any(data.get(k)!=v or type(data[k])!=type(v) for k,v in expected.items()):return []
        names={v["uid"]:v["name"] for v in view['players']}
        def valid(a):
            return isinstance(a,list) and len(a)==2 and all(type(v) in (float,int) and 0<=v<=1 for v in a)
        out=[]
        for r in data["segments"]:
            if not isinstance(r,dict):continue
            uid,phase,minute=r.get("uid"),r.get("phase"),r.get("minute")
            if type(uid)!=int or uid not in names or phase not in ('MB','OB'):continue
            if type(minute)!=int or not 0<=minute<=160:continue
            if not(valid(r.get("start")) and valid(r.get("end"))):continue
            out.append(dict(kind="Lauf",detail=phase,minute=minute,uid=uid,actor=names[uid],
                            start=r['start'],end=r['end'],duplicate=True))
        return out
    except (OSError,ValueError,TypeError,KeyError,RecursionError):return []

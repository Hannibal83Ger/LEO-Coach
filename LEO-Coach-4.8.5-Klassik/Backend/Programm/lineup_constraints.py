"""Exact fixed assignments and one hard age quota; transparent reserve coverage."""
from collections import Counter,deque
from dataclasses import dataclass,field
import math

@dataclass(frozen=True)
class Rules:
    locks:dict=field(default_factory=dict) # pitch slot ID -> roster ID
    excluded:frozenset=frozenset()
    bank:frozenset=frozenset()
    min_u21:int=0
    bench_size:int=7
    preferences:dict=field(default_factory=dict)

def solve(scores,slots,players,rules):
    n=len(slots);m=len(players); ids=[p["n"] for p in players]
    if len(set(ids))!=m:raise ValueError("Spieler-ID doppelt im Aufstellungspool.")
    if not 0<=rules.min_u21<=n:raise ValueError("Die U21-Mindestzahl passt nicht zur Formation.")
    if set(rules.locks)-set(slots):raise ValueError("Eine fixierte Position gibt es in dieser Formation nicht.")
    if len(set(rules.locks.values()))!=len(rules.locks):raise ValueError("Ein Spieler ist für mehrere Positionen fixiert.")
    if set(rules.locks.values()) & (rules.excluded|rules.bank):
        raise ValueError("Ein fixierter Starter ist gleichzeitig ausgeschlossen oder für die Bank fixiert.")
    if rules.excluded & rules.bank:raise ValueError("Ein Bankspieler ist zugleich ausgeschlossen.")
    if not 0<=rules.bench_size<=15 or len(rules.bank)>rules.bench_size:raise ValueError("Zu viele Spieler fest für die Bank eingeplant.")
    roster=set(ids)
    if set(rules.locks.values())-roster:raise ValueError("Ein fixierter Starter fehlt im verfügbaren Kader.")
    if rules.bank-roster:raise ValueError("Ein fixierter Bankspieler fehlt im verfügbaren Kader.")
    active=[]
    reserved=set(rules.locks.values())
    for i,slot in enumerate(slots):
        fixed=rules.locks.get(slot)
        line=[v if v is not None and who not in rules.excluded and who not in rules.bank
              and (who==fixed if fixed is not None else who not in reserved) else None
              for v,who in zip(scores[i],ids)]
        if fixed is not None and line[ids.index(fixed)] is None:
            raise ValueError(f"Fixierter Spieler an Position {slot+1}: Positions- oder Rollenfit nicht belastbar.")
        active.append(line)
    young=[type(p["age"]) is int and 0<p["age"]<21 for p in players]
    # Source -> slots -> unique player -> age group -> sink. Unit capacity gives
    # one appearance per player; the adult cap forces the requested U21 minimum.
    start=0;slots0=1;people0=slots0+n;adult=people0+m;u21=adult+1;sink=u21+1
    graph=[[] for _ in range(sink+1)]; refs={}
    def add(a,b,cap,cost):
        x=[b,cap,cost,len(graph[b])]
        graph[a].append(x);graph[b].append([a,0,-cost,len(graph[a])-1])
        return x
    for i,row in enumerate(active):
        add(start,slots0+i,1,0)
        for j,v in enumerate(row):
            if v is not None and math.isfinite(v):
                refs[i,j]=add(slots0+i,people0+j,1,-round(v*10000))
    for j in range(m):add(people0+j,u21 if young[j] else adult,1,0)
    add(adult,sink,n-rules.min_u21,0);add(u21,sink,n,0)
    flow=0
    while flow<n:
        distances=[math.inf]*len(graph);distances[start]=0
        parents=[None]*len(graph);queue=deque([start]);seen={start}
        while queue:
            node=queue.popleft();seen.remove(node)
            for i,(to,cap,cost,_) in enumerate(graph[node]):
                if cap and distances[to]>distances[node]+cost:
                    distances[to]=distances[node]+cost;parents[to]=(node,i)
                    if to not in seen:seen.add(to);queue.append(to)
        if parents[sink] is None:break
        to=sink
        while to!=start:
            node,i=parents[to]
            edge=graph[node][i];edge[1]-=1;graph[to][edge[3]][1]+=1
            to=node
        flow+=1
    if flow<n and rules.min_u21:
        raise ValueError(f"Keine vollständige Elf mit mindestens {rules.min_u21} belegten U21-Spielern und diesen Vorgaben.")
    chosen=[None]*n
    for (i,j),e in refs.items():
        if e[1]==0:chosen[i]=j
    if any(chosen[slots.index(k)] is None for k in rules.locks):
        raise ValueError("Nicht alle Fixierungen sind gleichzeitig machbar.")
    return chosen

def reserves(players,base,slots,requirements,picked,rules):
    keep={x for x in picked if x is not None}
    bank=[i for i,p in enumerate(players) if p["n"] in rules.bank]
    candidates=[i for i,p in enumerate(players) if i not in keep and i not in bank and p["n"] not in rules.excluded]
    covered=set()
    def covers(j):
        return {i for i in range(len(slots)) if (q:=base[i][j]) is not None and q>=7.0}
    keeper={i for i,q in enumerate(requirements) if any(pos=="gk" for _,pos,_ in q)}
    for j in bank:covered|=covers(j)
    while len(bank)<rules.bench_size and candidates:
        def score(j):
            c=covers(j)
            return (bool((c-covered)&keeper),len(c-covered),
                    max((base[i][j] for i in c),default=0),len(c),-j)
        j=max(candidates,key=score)
        if not covers(j):break
        candidates.remove(j);bank.append(j);covered|=covers(j)
    return [{"n":players[j]["n"],"name":players[j]["name"],"covers":sorted(slots[i] for i in covers(j))}
            for j in bank],sorted(slots[i] for i in range(len(slots)) if i not in covered)

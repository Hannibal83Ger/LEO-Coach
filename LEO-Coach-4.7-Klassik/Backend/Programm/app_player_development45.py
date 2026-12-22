"""Bounded player archive and observations, via the existing accepted career."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
PG=Path(__file__).resolve().parent
PROJECT=PG.parents[2]/"Leo_KI_Modul"
sys.path[:0]=[str(PROJECT),str(PG),str(PG.parents[1])]
from player_dossier42 import read_player
from manual_tactics import snapshot_id
from source_plan341 import team_archive_context,accepted
from wolke_store import club_profile,career_key
from training44 import strict_json
import player_development as mem
import post_match_archive as pm

def number(x,low,high):
    return x if type(x) in (int,float) and low<=x<=high else None

def matches(root, doc, scope, uid):
    today=doc["source"]["game_date"]; team=doc["team"]["team_id"]
    result=[]; covered=0; clubs=0
    with closing(pm.open_readonly(root/"LEO-Nachspiel.sqlite")) as db:
        row=db.execute("select branch from cursor where scope=?",(scope,)).fetchone()
        if not row:return [],0,0
        branch=row[0]
        for m in pm.catalog(db,scope,branch,end=today,limit=40):
            if m["team"]!=team:continue
            clubs+=1
            variants=[s for s in pm.snapshots(db,branch,m["id"]) if s["save_day"]<=today and
                     {"partie","spielerberichte"}.issubset(s["kinds"])]
            if not variants:continue
            newest=max(v["save_day"] for v in variants)
            possible=[v for v in variants if v["save_day"]==newest]
            pairs=[]
            for v in possible:
                part=dict(db.execute("""select e.kind,e.blob_id from seen e join match m on m.id=e.match_id
                 where m.branch=? and e.match_id=? and e.snapshot=? and e.kind in ('partie','spielerberichte')""",
                              (branch,m["id"],v["digest"])).fetchall())
                if set(part)=={"partie","spielerberichte"}:pairs.append((part["partie"],part["spielerberichte"]))
            if not pairs or len(set(pairs))!=1:continue
            game,rows=[pm.get(db,x) for x in pairs[0]]
            if type(rows) is not list:continue
            covered+=1
            own=[x for x in rows if type(x) is dict and x.get("id")==uid and x.get("side")=="own"]
            if len(own)!=1:continue
            p=own[0]
            minute=number(p.get("minutes"),0,150)
            if not minute:continue
            result.append(dict(fixture=m["id"],day=m["day"],source_day=newest,opponent=game.get("opponent"),
              competition=game.get("competition"),position=p.get("match_position"),minutes=minute,
              starter=p.get("match_starter") if type(p.get("match_starter")) is bool else None,
              goals=number(p.get("goals"),0,30),assists=number(p.get("assists"),0,30),rating=number(p.get("rating"),0.1,10)))
    return result,covered,clubs

def execute(root,req,path=None):
    if type(req) is not dict or req.get("op") not in ("read","remember") or set(req)!={"uid","op","revision","expected_source"} or (req["op"]=="read" and req["expected_source"] is not None):
        raise ValueError("Anfrage nicht erlaubt.")
    root=Path(root)
    if path is None:path=(PG.parents[1] if (PG.parents[1]/"isolated-test.flag").is_file() else PROJECT)/"player-development.sqlite3"
    doc,_,scope=team_archive_context(root)
    rev=snapshot_id(doc);career=career_key(doc);club=doc["team"]["club_uid"]
    uid=req["uid"];today=doc["source"]["game_date"]
    mem.identity(career,club,uid)
    if req["revision"]!=rev:raise ValueError("Aktiver Spielstand hat sich geaendert.")
    cl=club_profile(root,doc)
    shortlist=[p for p in (cl.get("players",[]) if cl else []) if p.get("uid")==uid]
    if len(shortlist)!=1:raise ValueError("Nicht genau ein eigener Spieler mit dieser FM-ID.")
    dossier=read_player(root,uid)
    current=None
    if not dossier.get("error"):
        if dossier.get("name")!=shortlist[0].get("name") or dossier.get("day","")>today:raise ValueError("Spielerquelle nicht konsistent.")
        try:current=mem.specimen(dossier)
        except (ValueError,TypeError,KeyError):pass
    played,coverage,window=matches(root,doc,scope,uid)
    if snapshot_id(accepted(root))!=rev:raise ValueError("Aktiver Spielstand hat sich geaendert.")
    saved=False
    if req["op"]=="remember":
        if current is None or current["source"]!=req["expected_source"]:raise ValueError("Der angezeigte Attributstand hat sich geaendert.")
        saved=mem.save(path,career,club,uid,current,today)
    recorded=mem.read(path,career,club,uid,today)
    saved_current=current is not None and any(x["source"]==current["source"] for x in recorded)
    items=recorded+([current] if current is not None and not saved_current else [])
    return dict(schema="leo.player.development.v1",revision=rev,uid=uid,player=shortlist[0]["name"],date=today,
        catalogue_date=current["day"] if current else None,catalogue_source=current["source"] if current else None,attributes=len(current["attrs"]) if current else 0,
        catalogue_saved=saved_current,just_saved=saved,stored=len(recorded),progress=mem.change(items),
        covered=coverage,archive_window=window,played=played)

if __name__=="__main__":
    try:
        if sys.argv[2]!="player-development":raise ValueError()
        print(json.dumps(execute(Path(sys.argv[1]),strict_json(sys.stdin.buffer.read(8193))),ensure_ascii=True,allow_nan=False))
    except (OSError,ValueError,KeyError,AttributeError,TypeError,sqlite3.Error):
        print('{"error":"Kein eindeutiger Spielerverlauf fuer die aktuelle Karriere verfuegbar."}')

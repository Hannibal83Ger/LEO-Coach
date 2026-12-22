"""Read-only Developer API adapters; use existing stores without ingestion."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs
import zlib

import data_center_api as center
from offline_data4 import connect, projection
from source_plan341 import accepted, team_archive_context

SCHEMA = "leo.developer.v1"
ROUTES = {("GET", path): description for path, description in {
    "/matcharchive/status": "Lossless native match archive and semantic coverage",
    "/datawatch/status": "Current revision freshness and integrity check status",
    "/database/status": "Readability and schema versions of known offline stores",
    "/club/dashboard": "Versioned club and finance catalogue for the accepted career",
    "/career/snapshots": "Local archived snapshot history for the selected career",
    "/mystic/status": "Aggregated statistics and evidence coverage from the active archive branch",
    "/scouting": "Coverage of the active scouting index",
    "/scouting/players": "Search the active scouting index (page, q, pos, sort)",
    "/scouting/players/{row_id}": "Indexed player by source-local row ID, with normalized attributes",
    "/gem/status": "Coverage of the active GEM input; no reranking",
    "/archive/status": "Completed fixtures and branch inventory for the accepted career",
    "/archive/matches": "Completed fixtures on one career branch (offset, limit, branch)",
    "/archive/matches/{match_id}": "Available revisions and evidence for one archived fixture",
    "/archive/matches/{match_id}/{kind}": "One verified archived evidence category (revision, offset, limit, side)",
    "/training": "Cached saved calendar and local drafts (kind: saved, draft, templates, native_drafts; offset, limit)",
    "/training/sessions": "The existing FM27 training session catalogue",
    "/players/{uid}/dossier": "Accepted-career dated player dossier (native player UID)",
    "/squad/atmosphere": "Dated selected-squad morale and contract-status evidence",
    "/standards/penalties": "Dated recorded penalty attributes and a local workshop draft",
    "/defensive/review": "Saved recent matches, zones and repeated defensive evidence",
    "/training/context": "Bounded, scoped training context and explicit missing evidence",
    "/archive/matches/{match_id}/evidence": "Bounded normalized match evidence, pass chains and documented goal context",
    "/standards": "Saved standard routines or locally authored plans (kind, offset, limit)",
}.items()}
STORE_NAMES = ("fm-save-snapshots.sqlite3", "Scouting.sqlite", "LEO-Nachspiel.sqlite", "LEO-Lab.sqlite")
STORE_TYPES = ("snapshots", "scouting", "archive", "lab")
PLAYER_FIELDS = ("n", "name", "club", "position", "age", "ca", "pa", "value_low", "value_high")
MATCH = re.compile(r"/archive/matches/([1-9][0-9]{0,15})(?:/([a-z]+))?")
DOSSIER = re.compile(r"/players/([1-9][0-9]{0,9})/dossier")
PLAYER = re.compile(r"/scouting/players/([1-9][0-9]{0,15})")
ARCHIVE_KINDS = {"summary":"partie", "teams":"teamberichte", "players":"spielerberichte",
                 "passes":"passes", "shots":"shots", "actions":"actions", "crosses":"crosses",
                 "paths":"positionspfade"}
class InvalidQuery(ValueError):
    pass

def args(query, allowed):
    try:
        if len(query)>1024:
            raise ValueError()
        q = parse_qs(query, keep_blank_values=True, max_num_fields=4, encoding="utf-8", errors="strict")
        if set(q)-set(allowed) or any(len(v)!=1 or len(v[0])>128 or
                                      any(ord(c)<32 for c in v[0]) for v in q.values()):
            raise ValueError()
        return {k:v[0] for k,v in q.items()}
    except (UnicodeError, ValueError):
        raise InvalidQuery() from None

def integer(q, key, default, lo, hi):
    val = q.get(key, str(default))
    if not re.fullmatch(r"[0-9]{1,16}",val) or not lo<=int(val)<=hi:
        raise InvalidQuery()
    return int(val)

def response(source, data, *, state="available"):
    return 200, {"schema":SCHEMA,"state":state,"source":source, **data}

def unavailable(code):
    return 503, {"schema":SCHEMA,"state":"unavailable","error":code}

def missing(code):
    return 404, {"schema":SCHEMA,"state":"unavailable","error":code}

def database(root):
    rows = []
    for label,filename in zip(STORE_TYPES,STORE_NAMES):
        path = root/filename
        try:
            with closing(connect(path)) as db:
                db.execute("select 1 from sqlite_master limit 1").fetchone()
                version = db.execute("PRAGMA user_version").fetchone()[0]
            rows.append(dict(store=label,state="readable", schema_version=version,size_bytes=path.stat().st_size))
        except (OSError, sqlite3.Error):
            rows.append(dict(store=label,state="unavailable"))
    return response("local_sqlite",{"stores":rows})

def scouting(root, path, query, match):
    if path in ("/scouting","/gem/status"):
        args(query, ())
        packet=projection(root,"gem" if path=="/gem/status" else "scouting")
        return response("active_scouting_index",{"coverage":packet["rows"],"snapshot":packet.get("source")},
                        state=packet["state"])
    import scouting as scout
    q=args(query, () if match else ("page","q","pos","sort"))
    with closing(connect(root/"Scouting.sqlite")) as db:
        db.row_factory=sqlite3.Row
        from wolke_store import active_scout
        src=active_scout(root,db)
        if not src:
            return unavailable("active_scouting_source_unavailable")
        if match:
            player=scout.player(db,src,int(match[1]))
            if player is None:
                return missing("indexed_player_not_found")
            from gem_intelligence import adjusted_attributes
            result={k:player[k] for k in PLAYER_FIELDS}
            result["uid"]=player["tag"] or None
            result["attributes"]=adjusted_attributes(player["raw"])
            from ability_compass46 import from_raw
            result["attribute_compass"]={"schema":"leo.attribute_compass.v1","type":"calculated_attribute_quality_not_match_performance","scores":from_raw(player["raw"],player["position"],detail=True)}
            return response("active_scouting_index",{"source_revision":src,"player":result,
                                                     "identity":"n_is_source_local_row_id"})
        sort=q.get("sort","pa")
        if sort not in ("pa","ca","age","price","name","club","pos"):
            raise InvalidQuery()
        page=integer(q,"page",0,0,5000)
        total,rows=scout.search(db,src,q=q.get("q",""),pos=q.get("pos",""),sort=sort,page=page)
        return response("active_scouting_index",{"source_revision":src,"total":total,"page":page,
                       "next_page":page+1 if (page+1)*100<total else None,
                       "rows":[{k:r[k] for k in PLAYER_FIELDS} for r in rows]})

def archive(root, path, query, match):
    import post_match_archive as pm
    allowed=("revision","side","offset","limit") if match and match[2] else ()
    if match and match[2]=="evidence":
        allowed=("side","kind","offset","limit")
    if path=="/archive/matches":
        allowed=("branch","offset","limit")
    q=args(query,allowed)
    offset,limit=integer(q,"offset",0,0,500000),integer(q,"limit",50,1,100)
    side=q.get("side","own")
    rev=q.get("revision")
    if side not in ("own","other") or rev is not None and not pm.DIGEST.fullmatch(rev):
        raise InvalidQuery()
    if "side" in q and (not match or match[2] not in ("passes","shots","actions","crosses","evidence")):
        raise InvalidQuery()
    doc, _, scope=team_archive_context(root)
    with closing(pm.open_readonly(root/"LEO-Nachspiel.sqlite")) as db:
        current=db.execute("select branch,day from cursor where scope=?",(scope,)).fetchone()
        if path=="/archive/status":
            branches=db.execute("""select b.id,b.parent,count(m.id) from branch b
                        left join match m on m.branch=b.id where b.scope=? group by b.id
                        order by b.id desc limit 101""",(scope,)).fetchall()
            return response("completed_match_archive",{"active_branch":current[0] if current else None,
                       "last_save_day":current[1] if current else None,
                       "branches":[dict(id=b,parent=p,fixtures=n) for b,p,n in branches[:100]],
                       "truncated":len(branches)>100})
        if not current:
            return unavailable("career_archive_unavailable")
        if path=="/archive/matches":
            branch=integer(q,"branch",current[0],1,10**15)
            if db.execute("select 1 from branch where id=? and scope=?",(branch,scope)).fetchone() is None:
                return missing("archive_branch_not_found")
            rows=pm.catalog(db,scope,branch,offset=offset,limit=limit+1)
            return response("completed_match_archive",{"branch":branch,"offset":offset,"rows":rows[:limit],
                                                       "next_offset":offset+limit if len(rows)>limit else None})
        mid=int(match[1])
        hit=db.execute("""select m.branch,m.day,m.own,m.opponent from match m join branch b on b.id=m.branch
                   where m.id=? and b.scope=?""",(mid,scope)).fetchone()
        if not hit:
            return missing("archived_fixture_not_found")
        branch,day,team,opponent=hit
        meta=dict(id=mid,branch=branch,day=day,team=team,opponent=opponent)
        item=match[2]
        if not item:
            revs=pm.snapshots(db,branch,mid)
            return response("completed_match_archive",{"fixture":meta,"revisions":revs[:100],
                                                       "truncated":len(revs)>100})
        if item == "evidence":
            from mcp44_projection import archive_evidence
            kind=q.get("kind","coverage")
            if kind not in ("coverage","events","sequences","goals","losses"):
                raise InvalidQuery()
            from wolke_store import archive_revision
            source=archive_revision(pm.snapshots(db,branch,mid),doc["source"]["game_date"])
            if not source:
                return unavailable("archive_category_missing_in_revision")
            shown=archive_evidence(db,mid,source["digest"],side,kind,offset,limit)
            if shown is None:
                return unavailable("archive_evidence_not_recorded")
            public_source={k:source[k] for k in ("save_day","build","reader_version","schema_version") if k in source}
            return response("completed_match_archive",{"fixture":meta,"revision":public_source,"kind":kind,"side":side,**shown})
        if item not in ARCHIVE_KINDS:
            return missing("unknown_archive_category")
        revisions=pm.snapshots(db,branch,mid)
        if rev:
            source=next((v for v in revisions if v["digest"]==rev),None)
            if not source:
                return missing("archive_revision_not_found")
        else:
            from wolke_store import archive_revision
            source=archive_revision(revisions,doc["source"]["game_date"])
        kind=ARCHIVE_KINDS[item]
        if not source or kind not in source["kinds"]:
            return unavailable("archive_category_missing_in_revision")
        digests=db.execute("select blob_id from seen where match_id=? and snapshot=? and kind=? limit 2",
                           (mid,source["digest"],kind)).fetchall()
        if len(digests)!=1:
            return unavailable("ambiguous_archive_category")
        packet=pm.get(db,digests[0][0])
        base={"fixture":meta,"revision":source,"kind":item}
        if item in ("passes","shots","actions","crosses"):
            if not isinstance(packet,dict) or side not in packet:
                return unavailable("side_not_recorded")
            base|={"side":side,**center.page(packet[side],offset,limit)}
        elif item=="paths":
            base|={"projection":"inventory_only","player_and_scale_verified":False,
                   **center.page([dict(path=k,samples=v["count"],first_clock=v.get("first_clock"))
                                  for k,v in packet.items()],offset,limit)}
        elif item=="players":
            base.update(center.page(packet,offset,limit))
        else:
            base["value"]=packet
        return response("completed_match_archive",base)

def saved_modules(root,path,query):
    from training_center import LIB, label, scope as training_scope
    if path=="/training/sessions":
        args(query,())
        return response("bundled_fm27_session_catalogue",{"rows":[dict(v,label_de=label(k)) for k,v in LIB.items()]})
    q=args(query,("kind","offset","limit"))
    offset,limit=integer(q,"offset",0,0,500000),integer(q,"limit",50,1,100)
    if path=="/training" and q.get("kind")=="native_drafts":
        # The WPF workshop persists separately from the classic training centre.
        from wolke_store import plan_path
        legacy=root.resolve().parent.parent/"Trainingsentwuerfe.json"
        try:
            file,bound=plan_path(root)
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
            file,bound=legacy,False
        if not file.is_file() and legacy.is_file():
            file,bound=legacy,False
        if not file.is_file():return response("native_workshop_drafts",{"career_bound":bound,"rows":[]},state="empty")
        with file.open("rb") as stream:
            raw=stream.read(65537)
        if len(raw)>65536:
            return unavailable("native_training_drafts_invalid")
        plans=json.loads(raw)
        teams=("Erste","Zweite","U21","U18")
        if not isinstance(plans,list) or len(plans)!=len(teams):
            return unavailable("native_training_drafts_invalid")
        rows=[]
        for team, plan in zip(teams,plans):
            slots,fixtures,recovery=plan["slots"],plan["fixtures"],plan["recoveryMonday"]
            if (not isinstance(slots,list) or len(slots)!=21 or
                any(v is not None and (not isinstance(v,str) or len(v)>100) for v in slots) or
                not isinstance(fixtures,list) or len(fixtures)!=7 or
                any(type(v) is not bool for v in fixtures) or type(recovery) is not bool):
                return unavailable("native_training_drafts_invalid")
            rows.append(dict(team=team,slots=slots,fixtures=fixtures,recoveryMonday=recovery))
        return response("native_workshop_drafts",{"career_bound":bound,**center.page(rows,offset,limit)})
    if path=="/training":
        kind=q.get("kind","saved")
        if kind not in ("saved","draft","templates"):
            raise InvalidQuery()
        doc=accepted(root)
        from shadow_save4 import original
        paths=tuple(dict.fromkeys((doc["source"]["file"], str(original(doc["source"]["file"])))))
        keys=tuple(training_scope(x) for x in paths)
        marks=",".join("?" for _ in keys)
        with closing(connect(root/"Scouting.sqlite")) as db:
            if kind=="templates":
                rows=db.execute(f"""select digest,created from leo_training_v1 where scope in ({marks}) and kind='template'
                        group by digest order by max(created) desc limit ? offset ?""",(*keys,limit+1,offset)).fetchall()
                return response("local_training_templates",{"offset":offset,
                       "rows":[dict(id=d,created=c) for d,c in rows[:limit]],
                       "next_offset":offset+limit if len(rows)>limit else None})
            r=db.execute(f"""select created,payload from leo_training_v1 where scope in ({marks}) and kind=?
                        order by created desc,digest desc limit 1""",(*keys,"draft" if kind=="draft" else "fm_save")).fetchone()
        if not r:
            return unavailable("cached_training_unavailable")
        unzip=zlib.decompressobj()
        decoded=unzip.decompress(r[1],4*1024*1024)
        if not unzip.eof:
            return unavailable("training_cache_invalid")
        plan=json.loads(decoded)
        src="local_training_draft" if kind=="draft" else "cached_saved_calendar"
        return response(src,{"cached_at":r[0],"verified_current":False,
               "metadata":{k:plan.get(k) for k in ("date","build","club","club_id","team_id","base")},
               **center.page(plan.get("slots",[]),offset,limit)},state=plan.get("state","available"))
    if q.get("kind","saved")=="saved":
        pkt=projection(root,"standards")
        rows=pkt["rows"]
        if not isinstance(rows,list):
            return unavailable("saved_standard_routines_unavailable")
        return response("accepted_save_standards",{"snapshot":pkt["source"],**center.page(rows,offset,limit)},
                        state="available" if rows else "unavailable")
    if q["kind"]!="drafts":
        raise InvalidQuery()
    doc=accepted(root)
    from shadow_save4 import original
    path=doc["source"]["file"]
    from classic_data41 import club_name
    club=club_name(doc)
    keys=tuple(dict.fromkeys(training_scope(str(p),key) for p in (path,original(path)) for key in ((club,None) if club else (None,))))
    marks=",".join("?" for _ in keys)
    with closing(connect(root/"Scouting.sqlite")) as db:
        raw=db.execute(f"""select payload from leo_set_piece_v1 where scope in ({marks})
                        order by saved desc,digest desc limit ? offset ?""",(*keys,limit+1,offset)).fetchall()
    return response("local_standard_drafts",{"offset":offset,"rows":[json.loads(r[0]) for r in raw[:limit]],
                                            "next_offset":offset+limit if len(raw)>limit else None})

def route(root, path, query=""):
    match= MATCH.fullmatch(path)
    player= PLAYER.fullmatch(path)
    dossier_match= DOSSIER.fullmatch(path)
    if (("GET",path) not in ROUTES or "{" in path) and not match and not player and not dossier_match:
        return None
    root=Path(root)
    try:
        if dossier_match:
            args(query,())
            uid=int(dossier_match[1])
            if uid>4294967294:raise InvalidQuery()
            from mcp44_projection import dossier
            p=dossier(root,uid)
            return response("dated_career_player_catalogue",p) if p else unavailable("dated_player_dossier_unavailable")
        if path in ("/squad/atmosphere","/standards/penalties"):
            q=args(query,("offset","limit"))
            offset,limit=integer(q,"offset",0,0,500000),integer(q,"limit",30,1,100)
            from mcp44_projection import atmosphere, penalties
            p=(atmosphere if path=="/squad/atmosphere" else penalties)(root,offset,limit)
            return response("accepted_career_local_catalogue",p) if p is not None else unavailable("career_projection_unavailable")
        if path=="/defensive/review":
            q=args(query,("limit",))
            from defense44 import read
            p=read(root,limit=integer(q,"limit",5,1,5))
            return response("completed_match_archive",{"review":p})
        if path=="/training/context":
            args(query,())
            from training44 import context
            p=context(root)
            return response("training_evidence_bundle",{"context":p})
        if path=="/matcharchive/status":
            args(query,())
            from matcharchive_watch49 import summary
            s=summary()
            if not isinstance(s,dict):return unavailable("matcharchive_unavailable")
            allowed=("state","archives","bytes","semantic_frames","counts","failed_sources","origins","last_import_utc","integrity_checked")
            return response("lossless_native_match_archive",{"archive":{k:s[k] for k in allowed if k in s}})
        if path=="/datawatch/status":
            args(query,())
            from datawatch49 import active,load,identity
            ident=identity(accepted(root),root)
            status=load(root/"datawatch-status.json") or {}
            allowed=("result","date","revision","build","club_uid","team_id","coverage","checked_at","live_day","save_age_game_days","age_status","live_date_quality","crosscheck","last_deep_check_game_day")
            if status.get("revision")!=ident.get("revision"):status={}
            current=active(root) is not None
            return response("cpu_datawatch",{"current_catalogue":current,"accepted_revision":ident.get("revision"),"accepted_date":ident.get("date"),"status":{k:status[k] for k in allowed if k in status}},state="available" if current else "unavailable")
        if path=="/database/status":
            args(query,())
            return database(root)
        if path=="/club/dashboard":
            args(query,())
            from wolke_store import club_profile
            data=club_profile(root)
            if data is None:return response("verified_club_catalogue",{"data":None},state="unavailable")
            return response("verified_club_catalogue",{"data":{k:v for k,v in data.items() if k!="career_key"}})
        if path=="/career/snapshots":
            args(query,())
            from wolke_store import snapshot_history
            return response("accepted_career_snapshots",{"rows":snapshot_history(root)})
        if path=="/mystic/status":
            args(query,())
            from wolke_store import mystic_summary
            return response("completed_match_archive",mystic_summary(root))
        if path=="/gem/status" or path.startswith("/scouting"):
            return scouting(root,path,query,player)
        if path.startswith("/archive/"):
            return archive(root,path,query,match)
        return saved_modules(root,path,query)
    except InvalidQuery:
        return 400,{"schema":SCHEMA,"error":"invalid_query"}
    except (ImportError, OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, IndexError, zlib.error):
        return unavailable("offline_module_data_unavailable")

"""Bounded read-only tools shared by LEO HOME and the authenticated localhost API."""
from contextlib import closing
from datetime import date
import json
import re
import sqlite3
import time
from urllib.parse import parse_qsl,urlsplit

import scouting as s

PREFIX="/v1/home"
MAX_COST=10_000_000_000
ID=(1,300_000)
SHORT=(0,70)
LIMIT=(1,20)
OFFSET=(0,5000)
DATE=("date",)
MATCH=("match",)

# Definition table doubles as an allowlist and Ollama's exact argument schema.
TOOLS={
 "get_current_career":("Aktiver Spielstand, FM-Datum, Build, betreuter Verein wenn eindeutig.",{},()),
 "get_current_date":("Das gespeicherte Ingame-Datum, nicht das reale Datum.",{},()),
 "get_managed_club":("Betreuter Verein im aktiven Save, keine Fremdvereins-Ansicht.",{},()),
 "get_squad":("Erste Mannschaft des nachgewiesenen eigenen Vereins, IDs pro Save.",{"limit":LIMIT,"offset":OFFSET},()),
 "search_players":("Spieler in der gesamten aktiven lokalen Scouting-Datenbank. query ist Name/Verein; price_max ist Marktwert.",
                    {"query":SHORT,"position":(0,12),"age_max":(12,65),"price_min":(0,MAX_COST),
                     "price_max":(0,MAX_COST),"ca_min":(1,200),"limit":LIMIT,"offset":OFFSET,"sort":("name","price","ca","pa","age")},()),
 "get_player":("Lesbares Spielerprofil mit Attributen. player_id stammt aus derselben Save-Revision.",{"player_id":ID},("player_id",)),
 "compare_players":("Direkter Attributvergleich zweier konkreter Spieler desselben Saves.",
                    {"player_id":ID,"other_id":ID},("player_id","other_id")),
 "get_contracts":("Gespeicherte Vertragsdaten und aktuelles Gehalt; keine Forderung an einen neuen Verein.",{"player_id":ID},("player_id",)),
 "get_transfer_signals":("Echte geprüfte Klauseln und eigene Gebote oder ausdrücklich grobe Schätzung.",{"player_id":ID},("player_id",)),
 "get_tactics":("Gespeicherte Taktiken, Rollen und Formationscodes; keine Annahme der aktiven Formation.",{"limit":(1,5)},()),
 "get_tactic_history":("Gespeicherte Ereignisse zum Taktikverlauf dieser Karriere.",{"limit":(1,10)},()),
 "get_fixtures":("Gespeicherte abgeschlossene Begegnungen des eigenen Teams; gibt match_ref für Detailfragen.",
                 {"limit":LIMIT,"offset":OFFSET,"opponent":SHORT},()),
 "get_league_table":("Gespeicherter Tabellenstand des eigenen Teams und direkte Nachbarn. Keine aus Teilspielplan errechnete Tabelle.",{},()),
 "get_league_campaign":("Eigene Ligabilanz mit Toren, xG, Schüssen und erster/zweiter Hälfte. Nur bei eindeutigem Ligawettbewerb.",{},()),
 "get_match_report":("Gespeicherte Spielwerte beider Teams; match_ref vorher aus get_fixtures holen.",{"match_ref":MATCH},("match_ref",)),
 "get_shots":("Gespeicherte Einzelabschlüsse; Seite und URL-unabhängige Matchreferenz erforderlich.",
              {"match_ref":MATCH,"side":("own","other"),"limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_passes":("Gespeicherte Passereignisse; kein Ersatz für unbekannte Spielerzuordnung.",
               {"match_ref":MATCH,"side":("own","other"),"limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_crosses":("Gespeicherte Flanken; Höhe fehlt, wenn sie nicht im Save belegt ist.",
                 {"match_ref":MATCH,"side":("own","other"),"limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_match_events":("Gespeicherte andere Aktionen dieser Matchreferenz.",{"match_ref":MATCH,"side":("own","other"),
                      "limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_ball_losses":("Belegte Ballverlust-Ereignisse. Keine unterstellte Ursache für Gegentore.",
                     {"match_ref":MATCH,"side":("own","other"),"limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_ball_recoveries":("Belegte Ballgewinne aus derselben Partie.",{"match_ref":MATCH,"side":("own","other"),
                         "limit":LIMIT,"offset":OFFSET},("match_ref",)),
 "get_match_capture":("Separate aktuell ausgewählte FMMatchLens-Aufnahme mit Zugehörigkeit, Datum und Beleggrenzen.",{},()),
 "get_tracking":("Gemessene Breite und Tiefe der separaten Aufnahme. Keine mit Save/Live vermischten Daten.",{"side":("home","away"),"phase":("MB","OB","unknown","all")},()),
 "get_season_stats":("Echte Liga-Spielerwerte des betreuten Vereins. Kein Ligavergleich oder Datenexport.",{"limit":LIMIT,"offset":OFFSET},()),
 "compare_periods":("Vergleicht zwei datierte, nicht überlappende Spielserien gleicher Auswahlregeln; Stichproben inklusive.",
                    {"from_a":DATE,"to_a":DATE,"from_b":DATE,"to_b":DATE,"competition":SHORT},
                    ("from_a","to_a","from_b","to_b")),
 "analyze_opponent":("Nächster Gegner aus bestätigtem Spielplan oder belegte direkte Duelle mit Namensfilter.",
                      {"opponent":SHORT,"limit":(1,8)},()),
 "get_career_memory":("Freigegebene lokale Notizen und gemerkte Entscheidungen derselben Karriere.",
                       {"topic":SHORT,"limit":(1,8)},()),
 "get_data_coverage":("Welche Quellen belegt, getrennt oder nicht verfügbar sind.",{},()),
}
KNOWN_GAPS={
 "get_finances":"Kein geprüfter vollständiger Vereinsfinanzstand in der aktuellen Projektion.",
 "get_training_data":"Das Training ist noch eine Vorschau; keine ausgelesenen Trainingspläne.",
 "get_injury_data":"Kein durchgehender geprüfter Verletzungsstand; Fitness-Schnappschuss ist davon verschieden.",
 "analyze_player_development":"Keine durchgehende historische Attributreihe je Spieler für diese Abfrage.",
 "compare_tactics":"Taktik-Soll/Ist und A/B-Reiter existieren; Planvergleich als gemeinsames Chat-Werkzeug noch nicht verdrahtet.",
}
GROUPS=(
 (("erinner","früher","notiz","entscheidung","besprochen","letzten mal"),("get_career_memory","get_tactic_history")),
 (("transfer","ablöse","scout","spieler","budget","stürmer","innenverteidiger","talent","gem","opa","und om","brauche"),("get_squad","search_players","get_player","compare_players","get_transfer_signals","get_contracts")),
 (("saison","serie","zeitraum","vergleich","form","tabelle","spieltag","pep"),("get_league_campaign","get_league_table","compare_periods","get_fixtures","get_season_stats")),
 (("gegentreffer","gegentor","verlust","hoffenheim","tracking","aufnahme","breite","kompaktheit","laufweg"),("get_match_capture","get_tracking","get_match_report","get_shots","get_ball_losses")),
 (("schuss","flanke","tor","chance","pass","spiel","xg","verlust"),("get_fixtures","get_match_report","get_shots","get_passes","get_crosses","get_match_events","get_ball_losses","get_ball_recoveries")),
 (("taktik","formation","rolle","pep","aufstellung"),("get_tactics","get_squad","get_tactic_history","get_match_report","get_fixtures")),
 (("gegner","nächste","vorbereitung"),("analyze_opponent","get_league_table","get_fixtures")),
)

class ToolError(ValueError):
    def __init__(self,code,message):
        super().__init__(message)
        self.code=code


def prop(spec):
    if spec==MATCH:return {"type":"string","pattern":"^[0-9a-f]{64}$"}
    if spec==DATE:return {"type":"string","format":"date"}
    if type(spec[0]) is str:return {"type":"string","enum":list(spec)}
    if spec in (SHORT,(0,12)):return {"type":"string","maxLength":spec[1]}
    return {"type":"integer","minimum":spec[0],"maximum":spec[1]}


def schemas(question):
    q=s.fold(question)
    names=["get_current_career","get_data_coverage"]
    for words,group in GROUPS:
        if any(s.fold(w) in q for w in words):names.extend(group)
    if len(names)==2:names.extend(("get_squad","get_fixtures","analyze_opponent","get_tactics","get_league_table","search_players"))
    names=list(dict.fromkeys(names))[:14]
    return [{"type":"function","function":{"name":n,"description":TOOLS[n][0],"parameters":{"type":"object",
             "properties":{k:prop(v) for k,v in TOOLS[n][1].items()},
             "required":list(TOOLS[n][2]),"additionalProperties":False}}} for n in names]


def arguments(name,values,http=False):
    if name not in TOOLS:raise ToolError("unknown_tool","Dieses Werkzeug ist nicht freigegeben.")
    fields,required=TOOLS[name][1:]
    if not isinstance(values,dict) or not set(values)<=fields.keys() or not all(k in values for k in required):
        raise ToolError("invalid_arguments","Unbekannte oder fehlende Filter.")
    converted={}
    for k,v in values.items():
        spec=fields[k]
        p=prop(spec)
        if p["type"]=="integer":
            if http and isinstance(v,str) and re.fullmatch(r"[0-9]{1,11}",v):v=int(v)
            good=type(v) is int and spec[0]<=v<=spec[1]
        elif not isinstance(v,str):
            good=False
        elif spec==MATCH:good=bool(re.fullmatch(r"[0-9a-f]{64}",v))
        elif spec==DATE:
            try:good=date.fromisoformat(v).isoformat()==v
            except ValueError:good=False
        elif "enum" in p:good=v in spec
        else:good=len(v)<=spec[1] and not any(ord(ch)<32 for ch in v)
        if not good:raise ToolError("invalid_arguments","Filter unzulässig: "+k)
        converted[k]=v
    return converted


def cut(rows,limit,offset=0):
    return {"rows":rows[offset:offset+limit],"total":len(rows),
            "next_offset":offset+limit if len(rows)>offset+limit else None}


def configured(db):
    row=db.execute("select value from settings where key='active'").fetchone()
    return row[0] if row else None


class StudioTools:
    def __init__(self,root,revision,*,save_doc=None,capture=None,strict_active=True):
        self.root=root
        self.revision=revision
        self.save_doc=save_doc
        self.capture=capture
        self.strict_active=strict_active

    def invoke(self,name,values,*,http=False):
        if name in KNOWN_GAPS:
            if values!= {}:raise ToolError("invalid_arguments","Für dieses Werkzeug gibt es keine Filter.")
            return {"status":"unavailable","reason":KNOWN_GAPS[name]}
        a=arguments(name,values,http=http)
        if not self.revision:
            raise ToolError("source_unavailable","Kein aktiver Spielstand.")
        deadline=time.monotonic()+2
        try:
            uri=(self.root/"Scouting.sqlite").resolve().as_uri()+"?mode=ro"
            with closing(sqlite3.connect(uri,uri=True,timeout=.5)) as db:
                db.row_factory=sqlite3.Row
                db.execute("pragma query_only=ON")
                db.set_progress_handler(lambda:int(time.monotonic()>deadline),2500)
                db.execute("BEGIN")
                active=configured(db)
                if self.strict_active and active!=self.revision:
                    raise ToolError("save_changed","Der ausgewählte Spielstand wurde gewechselt.")
                row=db.execute("select stats from sources where id=?",(self.revision,)).fetchone()
                if not row:raise ToolError("source_unavailable","Aktive Quelle fehlt.")
                meta=json.loads(row[0])
                out=self.read(name,a,db,meta)
                db.rollback()
                if self.strict_active and configured(db)!=self.revision:
                    raise ToolError("save_changed","Der ausgewählte Spielstand wurde gewechselt.")
                return {"revision":self.revision,"save_date":meta.get("date"),**out}
        except (sqlite3.Error,OSError,UnicodeError,json.JSONDecodeError):
            raise ToolError("source_unavailable","Lokaler Datenstand fehlt, konnte nicht gelesen werden oder ist beschäftigt.") from None

    def _team(self,db):
        from team_source import REPORT_REV
        own=list(db.execute("""select teams.key,teams.value from team_snapshots as t,
                     json_each(t.data,'$.teams') as teams
                     where t.src=? and json_extract(t.data,'$.report_rev')=?
                     and json_extract(teams.value,'$.own')=1 limit 2""",(self.revision,REPORT_REV)))
        return (own[0][0],json.loads(own[0][1])) if len(own)==1 else (None,None)

    def _analysis(self,db,tid):
        if isinstance(self.save_doc,dict):return self.save_doc
        if not tid:return None
        from analysis_data import REV
        ready=db.execute("select 1 from sqlite_master where type='table' and name='match_analysis'").fetchone()
        if not ready:return None
        row=db.execute("select doc from match_analysis where src=? and team=? and rev=?",(self.revision,tid,REV)).fetchone()
        return json.loads(row[0]) if row else None

    def search(self,db,a):
        where=["src=?"];params=[self.revision]
        for word in s.fold(a.get("query","")).split():
            where.append("instr(normalized,?)>0");params.append(word)
        if a.get("position"):
            from role_panel import natural
            requested=natural(a["position"])
            if len(requested)!=1:raise ToolError("invalid_arguments","Bitte genau eine bekannte Position angeben.")
            pos=next(iter(requested))
            db.create_function("has_position",1,lambda text:int(pos in natural(text)),deterministic=True)
            where.append("has_position(position)")
        for k,col,op in (("age_max","age","<="),("price_min","value_low",">="),("price_max","value_high","<="),("ca_min","ca",">=")):
            if k in a:where.append(col+op+"?");params.append(a[k])
        order={"name":"name collate nocase asc","price":"value_high asc nulls last","ca":"ca desc nulls last",
               "pa":"pa desc nulls last","age":"age asc nulls last"}[a.get("sort","name")]
        limit,offset=a.get("limit",10),a.get("offset",0)
        query="select n,name,club,position,age,ca,pa,value_low,value_high from players where "+" and ".join(where)
        rows=[self.public(x) for x in db.execute(query+" order by "+order+",n limit ? offset ?",[*params,limit+1,offset])]
        return {"source":"local_scouting_save","rows":rows[:limit],"next_offset":offset+limit if len(rows)>limit else None,
                "price_definition":"Save-Marktwert, keine Ablöseforderung.","limit":limit}

    @staticmethod
    def public(r):
        return {"player_id":r["n"],"name":r["name"],"club":r["club"],"position":r["position"],
                "age":r["age"],"ca":r["ca"],"pa":r["pa"],"market_low":r["value_low"],"market_high":r["value_high"]}

    def profile(self,db,player_id):
        row=db.execute("select * from players where src=? and n=?",(self.revision,player_id)).fetchone()
        if not row:raise ToolError("player_not_found","Spieler-ID gehört nicht zum aktiven Save.")
        return row

    def attributes(self,row):
        from role_panel import attributes,key
        from profil_de import GROUPS
        attrs=attributes(row["raw"])
        return {part:{label:attrs[key(k)] for k,label in cols if key(k) in attrs} for part,cols in GROUPS.items()}

    def read(self,name,a,db,meta):
        limit=a.get("limit",8);offset=a.get("offset",0)
        if name=="search_players":return self.search(db,a)
        if name in ("get_player","compare_players","get_contracts","get_transfer_signals"):
            import transfer_fees as fees
            first=self.profile(db,a["player_id"])
            base=self.public(first)
            if name=="get_player":return base|{"source":"local_scouting_save","attributes":self.attributes(first)}
            if name=="compare_players":
                second=self.profile(db,a["other_id"])
                A,B=self.attributes(first),self.attributes(second)
                diffs=[{"attribut":k,"a":v,"b":B[g][k],"differenz":v-B[g][k]} for g,r in A.items() for k,v in r.items() if k in B[g]]
                diffs.sort(key=lambda x:(-abs(x["differenz"]),x["attribut"]))
                return {"source":"local_scouting_save","players":[base,self.public(second)],"attribute_count":len(diffs),"differences":diffs[:20]}
            if name=="get_contracts":
                labels={"vertragstart":"Vertrag seit","vertragend":"Vertrag bis","vertragwage":"Wochengehalt im Save",
                        "vertragtype":"Vertragsart","vertragpromisedsquadstatus":"Vereinbarte Kaderrolle"}
                from role_panel import key
                vals={labels[key(k)]:v for k,v in json.loads(first["raw"]) if key(k) in labels}
                return base|{"source":"local_scouting_save","contract":vals,"available":bool(vals)}
            values=fees.evidence(db,self.revision,first["tag"])
            return base|{"source":"local_scouting_save","evidence":values[:8],"best_evidence":fees.best(values),
                         "estimate":fees.estimate(first,meta.get("date")) if meta.get("kind")=="fm27" and meta.get("date") else None,
                         "warning":"Wechselbereitschaft und verhandelter Endpreis sind nicht bestätigt."}
        if name=="get_current_date":return {"source":"save","date":meta.get("date")}
        tid,team=self._team(db)
        info={"club":team["club"],"team_id":tid} if team else None
        if name in ("get_current_career","get_managed_club"):
            return {"source":"save","club":info,"date":meta.get("date"),"build":meta.get("build"),
                    "status":"available" if team else "no_unambiguous_managed_club"}
        if name=="get_data_coverage":
            doc=self._analysis(db,tid)
            return {"source":"local_studio","scouting_players":meta.get("rows"),"own_team":bool(team),
                    "saved_matches":len(doc.get("games",[])) if doc else None,
                    "capture_separate":bool(self.capture),"not_available":KNOWN_GAPS}
        if name in ("get_match_capture","get_tracking"):
            c=self.capture
            if not c:return {"status":"unavailable","reason":"Keine getrennte FMMatchLens-Aufnahme gewählt."}
            base={"source":"separate_fmlens_capture","match_id":c.get("matchId"),"date":c.get("date"),
                  "teams":{k:t.get("name") for k,t in c["teams"].items()}}
            if name=="get_match_capture":
                return base|{"frames":c.get("frames"),"positions":c.get("positions"),"events":len(c.get("events",[]))}
            from capture_spatial import compare
            q=compare(c.get("shape",[]),a.get("side",c.get("own","home")),phase=None if a.get("phase","all")=="all" else a["phase"])
            return base|{"measured":{k:v for k,v in q.items() if k!="occupancy"} if q else None,
                         "limit":"Team-Ausdehnung, keine modellierte Raumkontrolle."}
        if not team:return {"status":"unavailable","reason":"Kein eindeutig betreuter Verein in dieser Quelle."}
        if name=="get_squad":
            ids=team.get("players",[])
            return {"source":"save",**info,"rows":[self.public(self.profile(db,n)) for n in ids[offset:offset+limit]],
                    "total":len(ids),"next_offset":offset+limit if len(ids)>offset+limit else None}
        if name=="get_tactics":
            from role_panel import localized
            from team_source import board
            return {"source":"save","rows":[{"name":t.get("name"),"style":t.get("style"),"mentality":t.get("mentality"),
                       "phases":{ph:[{"position":v["pos"],"role":localized(ph,v["role"])} for v in board(t,ph)[0]]
                       for ph in ("ip","oop")}} for t in team.get("tactics",[])[:min(limit,5)]],
                    "limit":"Die aktive Taktik ist anhand der gespeicherten Varianten nicht automatisch bestätigt."}
        if name in ("get_career_memory","get_tactic_history"):
            if not meta.get("loc"):return {"status":"unavailable","reason":"Keine belegte Karriere-ID."}
            from career_bus import from_snapshot
            scope=str(meta["loc"])+":"+str(tid)
            if name=="get_career_memory":
                from leo_memory import memory_folder,scope_key
                from trainer_memory import evaluate,records
                folder=memory_folder(type("Host",(),{"root":self.root})())
                path=folder/"Leo.sqlite"
                query=s.fold(a.get("topic",""))
                terms=[term for term in query.split() if len(term)>=3]
                def relevant(value):
                    return not terms or any(term in s.fold(value) for term in terms)
                notes=[]
                if path.is_file():
                    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=.3)) as memory:
                        memory.row_factory=sqlite3.Row
                        notes=[dict(r) for r in memory.execute("select kind,note,stamp from notes where scope=? order by id desc limit 60",(scope_key(scope),))]
                structured=[]
                doc=None
                for r in records(folder,scope,60):
                    if not relevant(" ".join(str(r.get(k,"")) for k in ("kind","titel","detail","ziel","änderung"))):continue
                    public={k:r[k] for k in ("kind","status","day","titel","detail","ausgangstaktik","änderung","ziel") if k in r}
                    if r["kind"]=="Experiment" and r["status"]=="Bestätigt" and len(structured)<3:
                        if doc is None:doc=self._analysis(db,tid) or {}
                        comparison=evaluate(r,doc.get("games",[]))
                        if comparison:
                            public["vergleich"]={k:v for k,v in comparison.items() if k!="vergleichspartien"}
                    structured.append(public)
                    if len(structured)>=min(limit,10):break
                return {"source":"same_career_notes","rows":[r|{"note":r["note"][:400]} for r in notes if relevant(r["note"])][:limit],
                        "trainerwissen":structured,"cross_career":False,
                        "warning":"Empfehlungen und offene Experimente sind nicht als umgesetzt bestätigt."}
            host=type("Host",(),{"root":self.root,"src":self.revision})()
            journal=from_snapshot(host,self.revision,meta,team)
            present=db.execute("select 1 from sqlite_master where type='table' and name='career_events'").fetchone()
            rows=db.execute("""select game_day as date,kind as type,note as summary,source
                from career_events where career=? and module in ('Taktik','Taktik-Labor')
                order by id desc limit ?""",(journal.career,limit)) if present and journal else ()
            return {"source":"same_career_log","rows":[dict(r) for r in rows]}
        if name=="analyze_opponent" and not a.get("opponent"):
            from tactics_advice import REV
            row=db.execute("select data from advice_snapshots where src=? and team=? and rev=?",(self.revision,tid,REV)).fetchone()
            p=json.loads(row[0]) if row else {}
            return {"source":"same_save_fixture_advice","next":p.get("next"),"rival_matches":(p.get("opponent") or [])[:limit],
                    "available":bool(p.get("next"))}
        doc=self._analysis(db,tid)
        if not doc:return {"status":"unavailable","reason":"Data Center für diesen Save noch nicht gelesen."}
        return read_match(doc,name,a,self.root,self.revision)

def read_match(doc,name,a,root,revision):
    from data_center_api import fixture_ref,match_summary,scene_source
    limit=a.get("limit",8);offset=a.get("offset",0)
    games=doc.get("games",[])
    q=s.fold(a.get("opponent",""))
    if name in ("get_fixtures","analyze_opponent"):
        rows=[match_summary(g) for g in games if not q or q in s.fold(g.get("opponent"))]
        return {"source":"save","scope":"Abgeschlossene Partien; Gegnerfilter sind direkte Duelle.",
                **cut(rows,limit,offset)}
    if name=="get_season_stats":
        cols=("name","id","minutes","goals","assists","expected_goals","expected_assists","shots","key_passes","progressive_passes")
        rows=[{k:p[k] for k in cols if k in p} for p in doc.get("season") or []]
        return {"source":"save","scope":"Erste Mannschaft, Liga","id_kind":"native_uid_not_scouting_row_id",**cut(rows,limit,offset)}
    if name in ("get_league_table","get_league_campaign"):
        tables=doc.get("tables") or []
        # Reports may contain reserve/cup tables. Select solely when the own Team-ID
        # and a unique competition are known, otherwise report no single position.
        own_id=next((str(g["team_id"]) for g in games if g.get("team_id") is not None),None)
        found=[]
        for t in tables:
            rows=t["rows"]
            pos=[i for i,r in enumerate(rows) if str(r.get("team_id"))==own_id]
            if len(pos)==1:
                i=pos[0];found.append({"competition":t.get("name"),"competition_id":t.get("competition_id"),
                                       "own":rows[i],"nearby":rows[max(0,i-2):i+3],"teams":len(rows)})
        if name=="get_league_table":
            return {"source":"saved_league_tables","unique":len(found)==1,"tables":found[:4]}
        if len(found)!=1 or found[0]["competition_id"] is None:
            return {"source":"saved_league_fixtures","status":"unavailable","reason":"Eigene Liga nicht eindeutig bestätigt."}
        table=found[0]
        rows=sorted((g for g in games if g.get("key") and str(g["key"][0])==str(table["competition_id"])
                     and str(g.get("team_id"))==own_id),key=lambda g:(g["date"],str(g["key"])))
        def stats(rows):
            sizes={"matches":len(rows)}
            if rows:
                sizes.update(start=rows[0]["date"],end=rows[-1]["date"],
                             wins=sum(g["gf"]>g["ga"] for g in rows),draws=sum(g["gf"]==g["ga"] for g in rows),
                             losses=sum(g["gf"]<g["ga"] for g in rows),goals_for=sum(g["gf"] for g in rows),
                             goals_against=sum(g["ga"] for g in rows))
            for side,prefix in (("own","own"),("other","opp")):
                for k,metric in (("expected_goals","xg"),("shots","shots")):
                    read=[(g.get(side) or {}).get(k) for g in rows]
                    vals=[v for v in read if type(v) in (float,int)]
                    sizes[prefix+"_"+metric]={"total_complete":round(sum(vals),4) if vals and len(vals)==len(read) else None,
                                              "reports":len(vals)}
            return sizes
        mid=len(rows)//2
        return {"source":"saved_league_fixtures","scope":"Aktueller Save, nicht automatisch letzte Saison",
                "competition":table["competition"],"table_points":table["own"].get("points"),
                "season":stats(rows),"first":stats(rows[:mid]),"second":stats(rows[mid:]),
                "warning":"Zeitlicher Vergleich, keine Bestätigung der eingesetzten Taktik oder ihrer Wirkung."}
    if name=="compare_periods":
        a1,a2,b1,b2=(a[k] for k in ("from_a","to_a","from_b","to_b"))
        if a1>a2 or b1>b2 or not (a2<b1 or b2<a1):
            raise ToolError("invalid_arguments","Datumsfenster müssen gültig, geordnet und überschneidungsfrei sein.")
        from analysis_advanced import summary
        def interval(lo,hi):
            chosen=[g for g in games if lo<=g["date"]<=hi and
                    (not a.get("competition") or g.get("competition")==a["competition"])]
            return {"from":lo,"to":hi,"games":len(chosen),
                    "metrics":{k:{"value":v,"samples":n} for k,(v,n) in summary(chosen).items()}}
        return {"source":"saved_reports","a":interval(a1,a2),"b":interval(b1,b2),
                "warning":"Ein Zeitvergleich belegt keine Wirkung einer Taktikänderung."}
    game=next((g for g in games if fixture_ref(g)==a["match_ref"]),None)
    if game is None:raise ToolError("match_not_found","Partie gehört nicht zum gewählten Save.")
    brief=match_summary(game)
    if name=="get_match_report":
        return {"source":"save","match":brief,"own":game.get("own"),"other":game.get("other"),
                "players_with_reports":len(game.get("players",()))}
    kind={"get_shots":"shots","get_passes":"passes","get_crosses":"crosses","get_match_events":"actions",
          "get_ball_losses":"actions","get_ball_recoveries":"actions"}[name]
    event_source=scene_source(game)
    if event_source=="unavailable":
        return {"source":"save","status":"unavailable","match":brief,"reason":"Kein eindeutig gepinntes Ereignisarchiv."}
    group=game.get("retained_crosses") if kind=="crosses" else (game.get("retained_events") or {}).get(kind)
    if group is None:
        return {"source":event_source,"status":"unavailable","match":brief,"reason":"Diese Ereignisart ist nicht belegt."}
    side=a.get("side","own")
    rows=group.get(side,[])
    if name=="get_ball_losses":rows=[r for r in rows if r.get("type")=="Ballverlust"]
    if name=="get_ball_recoveries":rows=[r for r in rows if r.get("type")=="Ballgewinn"]
    peoples=(game.get("event_players") or {}).get(side,{})
    result=cut(rows,limit,offset)
    expose=("minute","second","result","type","body","xg","start","end","completed","restart","kind","outcome",
            "contact","height","key_pass","clock","actor","receiver","shot")
    result["rows"]=[{k:r[k] for k in expose if k in r}|{"player":(peoples.get(str(r.get("actor"))) or {}).get("name"),
                        "recipient":(peoples.get(str(r.get("receiver"))) or {}).get("name")} for r in result["rows"]]
    return {"source":event_source,"match":brief,"side":side,**result}


def route(service,path):
    parsed=urlsplit(path)
    if len(path)>2048 or len(parsed.query)>1500:return 400,{"error":"invalid_query"}
    try:
        try:items=parse_qsl(parsed.query,strict_parsing=True,max_num_fields=12,keep_blank_values=True,errors="strict")
        except (ValueError,UnicodeError):raise ToolError("invalid_arguments","URL-Filter sind ungültig.") from None
        values=dict(items)
        if len(values)!=len(items):raise ToolError("invalid_arguments","Doppelte Filter.")
        rp=parsed.path
        if rp==PREFIX+"/tools":
            if values:raise ToolError("invalid_arguments","Die Werkzeugliste akzeptiert keine Filter.")
            return 200,{"source":"local_read_only","tools":{k:{"description":v[0],"args":{x:prop(y) for x,y in v[1].items()},
                                      "required":list(v[2])} for k,v in TOOLS.items()},"gaps":KNOWN_GAPS}
        if rp=="/v1/scouting/search":return 200,service.invoke("search_players",values,http=True)
        if pm:=re.fullmatch(r"/v1/scouting/player/([0-9]{1,6})",rp):
            if values:raise ToolError("invalid_arguments","Das Spielerprofil akzeptiert keine Filter.")
            return 200,service.invoke("get_player",{"player_id":int(pm[1])},http=True)
        if nm:=re.fullmatch(PREFIX+r"/tools/([a-z_]{1,50})",rp):
            return 200,service.invoke(nm[1],values,http=True)
        return 404,{"error":"unknown_endpoint"}
    except ToolError as e:
        status={"source_unavailable":503,"save_changed":409,"unknown_tool":404,"player_not_found":404,"match_not_found":404}.get(e.code,400)
        return status,{"error":e.code,"message":str(e)}

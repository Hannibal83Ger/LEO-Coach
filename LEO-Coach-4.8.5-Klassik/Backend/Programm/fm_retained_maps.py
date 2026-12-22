"""Renderer input for already exported, retained FM match data. No recording is read."""
import hashlib
import json
from math import isfinite
from pathlib import Path

SCHEMA="leo.fm27.retained-datahub.v1"
NATIVE="active_human_retained_cbe"
MAX=8*1024*1024


def file_for(root,revision,key):
    base=root.parent if root.name.casefold()=="scouting" else root
    stamp=hashlib.sha256(json.dumps([revision,list(key)],ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    return base/"FM-Karten"/(stamp+".json")


def _number(v):
    return type(v) in (float,int) and isfinite(v)


def _ident(x):
    return type(x) is int and 0<x<2**53


def _team(fixture,key):
    row=fixture.get(key)
    return row.get("native_id") if isinstance(row,dict) else None


def _report(row,game):
    if not isinstance(row,dict) or row.get("source_kind")!=NATIVE or row.get("saved_file_fallback") is not False:
        raise ValueError("Keine gehaltenen FM-Spieldaten aus dem erwarteten Datenleser.")
    fixture=row.get("fixture")
    if not isinstance(fixture,dict):
        raise ValueError("Der Kartenquelle fehlt die Partiezuordnung.")
    _,home,away,day,_=game["key"]
    if (fixture.get("date"),_team(fixture,"home_team"),_team(fixture,"away_team"))!=(day,home,away):
        raise ValueError("Die FM-Karte gehört zu einer anderen Partie.")
    score=(fixture.get("scores") or {}).get("final_score")
    if score is not None:
        expected=(game["gf"],game["ga"]) if game["own_side"]=="home" else (game["ga"],game["gf"])
        if (score.get("home"),score.get("away"))!=expected:
            raise ValueError("Die Spielstände der Kartenquelle stimmen nicht überein.")
    team=row.get("team_native_id")
    if team not in (home,away) or not _ident(team):
        raise ValueError("Die FM-Karte gehört nicht zu einem Team dieser Partie.")
    if not _ident(row.get("native_match_key")):
        raise ValueError("Fehlender nativer Match-Schlüssel.")
    return team


def unpack(packet,revision,game):
    if not isinstance(packet,dict) or packet.get("schema")!=SCHEMA or packet.get("save_revision")!=revision:
        raise ValueError("Kartenpaket passt nicht zum aktiven Save-Stand.")
    if packet.get("fixture_key")!=list(game["key"]):
        raise ValueError("Kartenpaket passt nicht zur gewählten Partie.")
    raw=packet.get("reports")
    if not isinstance(raw,list) or not 1<=len(raw)<=80:
        raise ValueError("Kartenpaket ohne gültige Seitenberichte.")
    reports={};match=None
    for row in raw:
        team=_report(row,game)
        if match is not None and row["native_match_key"]!=match:
            raise ValueError("Unterschiedliche native Partien im Kartenpaket.")
        match=row["native_match_key"]
        who=row.get("person_native_id")
        if who is not None and not _ident(who):
            raise ValueError("Spieler-ID der Karte ungültig.")
        if (team,who) in reports:
            raise ValueError("Die Kartenquelle enthält doppelte Auswahlen.")
        reports[team,who]=row
    return {"reports":reports,"native_match_key":match,"date":game["date"]}


def load(root,revision,game):
    if not game or not isinstance(game.get("key"),(list,tuple)):return None
    path=file_for(root,revision,game["key"])
    try:
        with path.open("rb") as f:raw=f.read(MAX+1)
    except FileNotFoundError:return None
    if len(raw)>MAX:raise ValueError("Das FM-Kartenpaket ist zu groß.")
    return unpack(json.loads(raw),revision,game)


def heat(report):
    """Use only the already supplied native-style grid. No counting frames."""
    value=(report or {}).get("heat_map")
    if not isinstance(value,dict) or value.get("method")!="interpolated":
        return None
    if value.get("source_kind")!="reconstructed_native_all_phase_heatmap_algorithm":
        return None
    w,n=value.get("grid_width"),value.get("grid_length")
    if (w,n) not in ((13,20),(65,100)):return None
    matrix=value.get("mean_intensity_by_length_then_width")
    if not isinstance(matrix,list) or len(matrix)!=n:return None
    if any(not isinstance(row,list) or len(row)!=w or any(not _number(x) or not 0<=x<=1 for x in row) for row in matrix):
        return None
    return matrix


def edges(report):
    """Only existing reconciled connection counts; no guessed completed passes."""
    if not report:return []
    offers=report.get("passing_outlets")
    if not isinstance(offers,dict) or offers.get("state")!="available":return []
    result={};sum_edges=0
    for to in offers.get("receivers",[])[:46]:
        receiver=to.get("person_native_id")
        if not _ident(receiver):return []
        subtotal=0
        for fr in to.get("suppliers",[])[:46]:
            source,n=fr.get("person_native_id"),fr.get("completions")
            if not _ident(source) or source==receiver or type(n) is not int or n<=0 or (source,receiver) in result:return []
            result[source,receiver]=(str(fr.get("name") or source),str(to.get("name") or receiver),n)
            subtotal+=n
        if subtotal!=to.get("completed_passes_received"):return []
        sum_edges+=subtotal
    if report.get("person_native_id") is None and sum_edges!=offers.get("team_completed_passes"):return []
    return [(a,b,*offer) for (a,b),offer in sorted(result.items(),key=lambda entry:-entry[1][2])]


def average_xy(report):
    if not report:return {}
    bounds=report.get("pitch_geometry") or {}
    w,h=bounds.get("half_width_native"),bounds.get("half_length_native")
    if not all(_number(v) and v>0 for v in (w,h)):return {}
    answer={}
    for p in (report.get("average_positions") or [])[:46]:
        uid=p.get("canonical_person_id")
        x,y=p.get("native_axis_0"),p.get("native_axis_1")
        if _ident(uid) and _number(x) and _number(y) and abs(x)<=w and abs(y)<=h:
            answer[uid]=((x/w+1)/2,(y/h+1)/2)
    return answer


def import_reader_result(path,root,revision,game):
    """Import the actual result of a retained-data query for the selected FM fixture."""
    from os import replace
    import tempfile
    with Path(path).open("rb") as f:raw=f.read(MAX+1)
    if len(raw)>MAX:raise ValueError("Das FM-Kartenpaket ist zu groß.")
    item=json.loads(raw)
    if not isinstance(item,dict):raise ValueError("FM-Resultat muss eine JSON-Tabelle sein.")
    if item.get("schema")==SCHEMA:
        grouped=unpack(item,revision,game)["reports"]
    else:
        _report(item,game)
        fixture=item["fixture"];kickoff=(fixture.get("kickoff_time") or {}).get("time")
        score=(fixture.get("scores") or {}).get("final_score") or {}
        expected=(game["gf"],game["ga"]) if game["own_side"]=="home" else (game["ga"],game["gf"])
        if fixture.get("record_kind")!="result_record" or (score.get("home"),score.get("away"))!=expected:
            raise ValueError("Ergebnis und ausgewählter FM-Bericht stimmen nicht eindeutig überein.")
        if kickoff and game["key"][4] and kickoff!=str(game["key"][4])[:5]:
            raise ValueError("Die Anstoßzeiten stimmen nicht überein.")
        path_out=file_for(root,revision,game["key"])
        previous=load(root,revision,game) if path_out.exists() else None
        grouped=dict(previous["reports"]) if previous else {}
        grouped[item["team_native_id"],item.get("person_native_id")]=item
    data={"schema":SCHEMA,"save_revision":revision,"fixture_key":list(game["key"]),
          "reports":[{k:row[k] for k in ("state","source_kind","saved_file_fallback","fixture","team_native_id",
                "person_native_id","native_match_key","passing_outlets","average_positions","pitch_geometry","heat_map")
                      if k in row} for row in grouped.values()]}
    checked=unpack(data,revision,game)
    out=file_for(root,revision,game["key"]);out.parent.mkdir(parents=True,exist_ok=True)
    name=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",delete=False,dir=out.parent,suffix=".tmp") as f:
            name=Path(f.name);json.dump(data,f,ensure_ascii=False,allow_nan=False)
        replace(name,out)
    finally:
        if name is not None:name.unlink(missing_ok=True)
    return checked


DIRECTIONS=("↑ Oben","↗ Oben rechts","→ Rechts","↘ Unten rechts",
            "↓ Unten","↙ Unten links","← Links","↖ Oben links","Fast gleicher Ø-Ort","Ohne Ø-Position")


def direction_groups(report, routes=None, points=None):
    """Weight map directions by held completions, not by number of unique pairs.

    The native axes are deliberately not interpreted as the team's attack
    direction. A segment connects two average positions, not individual passes.
    """
    from math import atan2, floor, hypot, pi
    if routes is None:routes=edges(report)
    if points is None:points=average_xy(report)
    bounds=(report or {}).get("pitch_geometry") or {}
    w,h=bounds.get("half_width_native"),bounds.get("half_length_native")
    geometry=_number(w) and _number(h) and w>0 and h>0
    totals={key:0 for key in DIRECTIONS}
    labels={}
    for source,dest,_,_,n in routes:
        if geometry and source in points and dest in points:
            x,y=points[source];xx,yy=points[dest]
            dx,dy=(xx-x)*w,(yy-y)*h
            if hypot(dx,dy)<min(w,h)*.01:
                key=DIRECTIONS[-2]
            else:
                key=DIRECTIONS[floor(atan2(dx,-dy)/(pi/4)+.5)%8]
        else:
            key=DIRECTIONS[-1]
        labels[source,dest]=key
        totals[key]+=n
    return totals,labels

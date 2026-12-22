"""Save/lineup and draft context shared by deterministic analysis and optional coach."""
import json
import tactics_advice as advisor
import tactic_workbench as workbench
import team_source as tm
import career_bus as career


def data(d,*,save_only=False):
    snapshot=workbench.source_for(d,save_only=True) if save_only else workbench.source_for(d)
    if not snapshot:
        return None,None
    cover,team_id,team,source,stamp,tactics=snapshot
    report=advisor.cached(d.db,d.src,team_id)
    context={"Verein":team["club"],"_scope":str(cover.get("loc") or d.src)+":"+str(team_id),
             "_coach_scope":{"career":cover.get("loc") or d.src,"save":cover.get("loc") or d.src,"club":team_id},
             "Taktikstand":{"Quelle":"Live-Aufstellung" if source=="live" else "FM-Save","Datum":stamp}}
    if cover.get("loc") and team_id is not None:
        context["_memory_scope"]=context["_scope"]
    context["_career_journal"]=career.from_snapshot(d,d.src,cover,team)
    if report:
        context["Nächster Gegner"]=report["next"]
        context["Statistikstand"]=report["save_date"]
        context["Bericht"]={k:v for k,v in advisor.briefing(report,tactic_date=stamp)}
    else:context["Statistikstand"]="Gegner- und Matchbericht noch nicht geladen."
    if tactics:
        tac=tactics[min(d.team_tactic,len(tactics)-1)]
        boards={ph:tm.board(tac,ph)[0] for ph in workbench.PHASE}
        key=workbench.draft_key(cover.get("loc") or d.src,team_id,tac,source,boards=boards)
        draft=getattr(d,"tactic_drafts",{}).get(key)
        if draft is None:
            row=d.db.execute("select value from settings where key=?",(key,)).fetchone()
            draft=json.loads(row[0]) if row else {}
        context["Taktikname"]=tac["name"]
        context["Mentalität FM"]=tac["mentality"]
        picks={p["slot"]:p["name"] for p in tac.get("live_picks",[])} if source=="live" else {}
        context["Formationen FM"]={workbench.PHASE[ph]:[
            {"Position":v["pos"],"Rolle":workbench.rp.localized(ph,v["role"]),"Spieler":picks.get(v["pick"])}
            for v in boards[ph]] for ph in workbench.PHASE}
        if draft:
            from fm_instruction_catalog import groups
            changed=[]
            for ph in workbench.PHASE:
                for v in boards[ph]:
                    k=f'{ph}:{v["pick"]}' if v["pick"] is not None else f'{ph}:physical:{v["slot"]}'
                    chosen=workbench.rp.catalog().get((ph,draft.get(k)))
                    if chosen:changed.append({"Phase":workbench.PHASE[ph],"Position":v["pos"],
                                               "Spieler":picks.get(v["pick"]),"Neue Rolle":workbench.rp.label(chosen)})
                for g in groups("team",ph):
                    item=draft.get(f'catalog:team:{ph}:{g["group"]}')
                    choice=next((c["title"] for c in g["choices"] if c["id"]==item),None)
                    if choice:changed.append({"Phase":workbench.PHASE[ph],"Team":g["title"],"Entwurf":choice})
            context["Lokaler Entwurf (nicht in FM)"]={"Mentalität":draft.get("mentality"),"Änderungen":changed}
            if save_only:
                refs=[]
                for k,v in draft.items():
                    bits=k.split(":")
                    if len(bits)<4 or bits[0]!="catalog" or bits[2] not in workbench.PHASE:continue
                    kind,phase=bits[1:3]
                    family="team" if kind=="team" else "player" if kind in ("slot","personal") else None
                    if family is None:continue
                    for g in groups(family,phase):
                        if str(g["group"])!=bits[-1]:continue
                        c=next((c for c in g["choices"] if c["id"]==v),None)
                        if c:refs.append({"Gruppe":str(g["group"]),"Ebene":kind,"Phase":workbench.PHASE[phase],
                                          "Name":g["title"],"Auswahl":c["title"]})
                context["Lokaler Entwurf (nicht in FM)"]["Katalogoptionen"]=refs

    else:context["Formation"]="Für diese Quelle noch nicht lesbar."
    return context,team_id


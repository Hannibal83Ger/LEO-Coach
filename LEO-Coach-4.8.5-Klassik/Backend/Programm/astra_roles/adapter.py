"""Adapt the verified offline-reader slot records to Astra Decoder 0.5."""
from .decoder05 import decode
from .learned_roles import lookup

BUILD="27.2.1+2536568"

def individual_candidates(tactic, source, team):
    if source.get("build") != BUILD:
        return {"status":"unverified_build","slots":[]}
    def raw(p):
        return dict(slot=p["physical_slot"], role_raw=p["role_raw"],
                    role_raw_decimal=str(p["role_raw"]), trail_raw=p["trail_raw"],
                    role_upstream_name=p.get("role_upstream_name"),
                    position_mask_raw=p["position_mask_raw"],
                    settings_count=p["individual_instruction_count"],
                    settings=p["individual_instruction_units_raw"])
    try:
        pairs=tactic["display"]["slots_by_mb_identity"]
        if len(pairs)!=11: raise ValueError("Incomplete tactic")
        mapping=[None]*11
        rows=[]
        for pair in pairs:
            a,b=raw(pair["mb"]),raw(pair["ob"])
            if not (0<=a["slot"]<11 and 0<=b["slot"]<11) or mapping[a["slot"]] is not None:
                raise ValueError("Invalid pair")
            mapping[a["slot"]]=b["slot"]
            rows.append(dict(mb=a,ob=b))
        # Raw-code proposals are scoped to this team, club, date and build by the decoder.
        context=dict(team) if isinstance(team,dict) else {}
        identity=tactic["identity"]
        context["team_id"]=identity["team_id"]
        if context.get("club_uid") is None:
            context["club_uid"]=identity.get("club_uid")
        inbound=dict(schema="leo.fm27.individual-tactical-settings.v1",
                     source=source,team=context,tactics=[dict(identity=tactic["identity"],
                       tactic_individual_settings=rows,slot_mapping_mb_to_ob=mapping)])
        out=decode(inbound)
    except (ValueError,TypeError,KeyError,IndexError):
        return {"status":"invalid_input","slots":[]}
    for row in out["slots"]:
        for candidate in row["anweisungen_hypothese"].values():
            candidate.update(experimental=True, badge="Testzuordnung",
                             source="Astra Decoder 0.5 / FMMatchLens", confirmed=False)
        measured=lookup(source.get("build"),row.get("phase"),row.get("maske"),row.get("key"))
        if measured:
            row["lab_role"]=measured
    return {"status":"candidates_only","version":"0.5","slots":out["slots"]}

def position_roles(decoded,phase,known):
    """Display labels only. Never return proposals to scoring or selection."""
    entries={r["slot"]+1:r for r in decoded["slots"] if r["phase"]==phase}
    result={}
    for slot,(original,evidence) in known.items():
        row=entries.get(slot,{})
        proposal=row.get("vorschlag")
        if measured:=row.get("lab_role"):
            result[slot]=(measured["de"],"LEO LAB: "+measured["method"]+" (FM "+measured["build"]+")")
        elif row.get("de"):
            result[slot]=(row["de"],"Rolle vom Save-Reader benannt")
        elif original:
            result[slot]=(original,evidence)
        elif proposal:
            result[slot]=(proposal["de"]+" ?",proposal["grund"])
        else:
            result[slot]=("Unbekannt ?", "Keine belastbare Rollen-Zuordnung")
    return result
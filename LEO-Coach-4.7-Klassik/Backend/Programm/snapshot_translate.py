POS_DE = {0:"Torwart",2:"Rechtsverteidiger",3:"Linksverteidiger",4:"Innenverteidiger",7:"Defensives Mittelfeld",8:"Rechtes Mittelfeld",9:"Linkes Mittelfeld",10:"Zentrales Mittelfeld",11:"Rechtsaußen",12:"Linksaußen",13:"Offensives Mittelfeld zentral",14:"Stürmer zentral"}
MENT_DE={1:"Sehr defensiv",2:"Defensiv",3:"Vorsichtig",4:"Ausgewogen",5:"Positiv",6:"Offensiv",7:"Sehr offensiv"}
def translate_position(x):
    return {"code":x.get("raw"),"upstream_label":x.get("label"),"de":POS_DE.get(x.get("raw")),
            "status":"mapped_known_position" if x.get("raw") in POS_DE else "raw_code_only"}

def role_name(raw, phase, references):
    if not isinstance(raw,str): return None
    hits=[r for r in references if r.get("phase")==phase and
          any(isinstance(r.get(k),str) and r[k].casefold()==raw.casefold() for k in ("key","name"))]
    if len(hits)!=1 or not hits[0].get("name_de"): return None
    return {"de":hits[0]["name_de"],"key":hits[0]["key"],"phase":phase,
            "source":"LEO Studio FM27 roll catalogue rev7: exact phase and upstream name/key match",
            "verification":"display_label_only_not_an_independent_in_game_confirmation"}

def translate(t,role_reference):
    slots=sorted(t["slots"],key=lambda s:s["number"])
    m=[x["unknown"]["out_of_possession_position_index"] for x in slots]
    coverage=t.get("leo_phase_coverage",{})
    if [x["number"] for x in slots]!=list(range(11)) or len(m)!=11 or set(m)!=set(range(11)) or m!=coverage.get("without_ball_slot_map"):
        raise ValueError("Formation slot mapping not independently checkable as a full permutation")
    settings=t["unknown"]
    keys={f"team_instruction_{i:02}" for i in range(19)}
    if not keys<=settings.keys(): raise ValueError("Missing one or more of the 19 settings")
    for s in slots:
        for ph in ("in_possession","out_of_possession"):
            if not s[ph+"_positions"] or s[ph+"_setting_count"]!=len(s[ph+"_settings"]):
                raise ValueError("Incomplete native positions or individual setting units")
    def phase(s,ph):
        return {"physical_slot":s["number"],
                "positions":[translate_position(p) for p in s[ph+"_positions"]],
                "position_mask_raw":s[ph+"_mask"],
                "role_raw":s["unknown"][ph+"_role_bits"],
                "trail_raw":s["unknown"][ph+"_trail_bits"],
                "role_upstream_name":s[ph+"_role"],
                "role_translation":role_name(s[ph+"_role"],"ip" if ph=="in_possession" else "oop",role_reference),
                "role_verification":"upstream_label_not_matched_against_this_save_screenshot" if s[ph+"_role"] is not None else "raw_code_only",
                "individual_instruction_count":s[ph+"_setting_count"],
                "individual_instruction_units_raw":s[ph+"_settings"]}
    display=[{"mb_slot":i,"ob_slot":m[i],"mb":phase(slots[i],"in_possession"),
              "ob":phase(slots[m[i]],"out_of_possession")} for i in range(11)]
    return {"identity":{"team_id":t["team_id"],"stored_index":t["index"],"native_name":t["name"]},
            "native_record":t,"display":{"mentality_de":MENT_DE.get(t["mentality"]["raw"]),
            "team_instruction_02_mentality_de":MENT_DE.get(settings["team_instruction_02"]),
            "team_instruction_values_by_offset":[{"offset":i,"value":settings[f"team_instruction_{i:02}"],
               "de":MENT_DE.get(settings[f"team_instruction_{i:02}"]) if i==2 else None,
               "status":"known_mentality_field" if i==2 else "raw_only"} for i in range(19)],
            "slot_mapping_mb_to_ob":m,"slots_by_mb_identity":display},
            "team_standards":{"ref":"#/team_standards","tactic_specific_assignment":"not_evidenced"}}


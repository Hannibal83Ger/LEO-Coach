"""Evidence-separated, formation-agnostic FM27 synergy rules. Read only."""
from collections import Counter
import json
from pathlib import Path
from functools import lru_cache

SOURCES={
 "official":{"kind":"official_phase_and_suitability","url":"https://www.footballmanager.com/the-dugout/tactical-effectiveness-understanding-fm27s-key-new-feature","supports":"MB/OB und Rollenpassung getrennt prüfen; kein Paarbonus."},
 "community":{"kind":"community_patterns","url":"https://assman.ai/de/guides","supports":"Ideen und Häufigkeiten, kein Wirkungsnachweis."},
 "checks":{"kind":"community_report","url":"https://www.fm-arena.com/threads/inside-the-fm27-match-engine-how-it-actually-works.140/page-2#post-24","supports":"Kontextabhängige Interaktionen berichtet; kein universelles Paar belegt."},
 "wide":{"kind":"community_guide","url":"https://assman.ai/guides/fullback-winger-pairings","supports":"Breite, Einrücken und Absicherung ergänzen sich abhängig von der restlichen Staffelung."},
 "strike":{"kind":"community_guide","url":"https://assman.ai/guides/striker-partnerships","supports":"Verbindung plus Tiefe; ohne Ball getrennt bewerten."},
}
# Each FM27 catalogue role participates, even when it supplies only a neutral job.
ROLE_TAGS={
 "keeper":"BGK GK-IP NGK GK-OOP LHK SK",
 "build":"BGK BCB ACB DLP BBP MPM PWB-IP",
 "outlet_long":"NGK NCB TF",
 "base_defence":"CB-IP BCB NCB WCB-IP FB-IP",
 "advance_defender":"ACB OCB WB-IP AWB",
 "outside_runner":"OCB WB-IP AWB",
 "invert_defender":"IFB IWB PWB-IP",
 "width":"W-IP WM",
 "wide_attack":"W-IP WM IF IW PW WFD",
 "cut_inside":"IF IW PW WFD",
 "screen_mb":"DM-IP HB",
 "deep_link":"DLP MPM BBP",
 "channel_run":"CHM SS CHF",
 "mid_run":"BBM BBP CHM",
 "mid_link":"BBM BBP CM-IP MPM DLP AP AM-IP CHM WCM-IP",
 "between_lines":"AM-IP AP FR SS",
 "wide_mid":"WCM-IP WM",
 "forward_link":"DLF F9 TF",
 "forward_depth":"P CHF WFD SS",
 "central_forward":"CFD-IP",
 "balance_ob":"DM-OOP CM-OOP AM-OOP",
 "cover_mid":"SDM SCM WDM WCM-OOP DDM",
 "cover_back":"CCB CWD HFB HWB",
 "backline":"CB-OOP WCB-OOP FB-OOP WB-OOP",
 "step_backline":"SCB SWD PFB PWB-OOP",
 "step_mid":"PDM PCM",
 "track":"TW TWM TCF TAM",
 "outlet":"OCF SCF OAM SAM IOW WOW OWM",
 "wide_ob":"W-OOP WMF",
 "front_ob":"CFD-OOP",
}
TRAIN={
 "flank_overlap":"Breite und Rückraumstaffelung im Flügelangriff prüfen.",
 "flank_invert":"Aufbau über Außen und Zentrum gemeinsam einüben; freie Passwinkel beobachten.",
 "flank_cover":"Übergabe auf der Außenseite und Absicherung nach Ballverlust üben.",
 "strike_link":"Wandspiel und Tiefenlauf auf unterschiedlichen Höhen abstimmen.",
 "keeper_build":"Erste Anspielstationen im Aufbau und Ausweichpass gegen Pressing prüfen.",
 "defence_cover":"Herausrücken und Sichern der Tiefe als Paar beobachten.",
 "midfield_link":"Aufbauverbindung und die Absicherung des vorrückenden Mittelfelds abstimmen.",
 "midfield_press":"Pressingauslöser und Sicherung hinter dem Herausrückenden abstimmen.",
 "rest_attack":"Ballgewinn, erstes Anspiel und Rückwärtsarbeit zusammen üben.",
}
# Base position codes only; high column flags are not assumed to be a zone or a side.
POS={0:("tor","zentral"),2:("abwehr","rechts"),3:("abwehr","links"),4:("abwehr","zentral"),
     5:("abwehr","rechts"),6:("abwehr","links"),7:("mittelfeld","zentral"),8:("mittelfeld","rechts"),
     9:("mittelfeld","links"),10:("mittelfeld","zentral"),11:("angriff","rechts"),12:("angriff","links"),
     13:("angriff","zentral"),14:("angriff","zentral")}
@lru_cache(maxsize=1)
def catalogue():
    return json.loads(Path(__file__).with_name("astra_roles").joinpath("Rollen-DE.json").read_bytes())

def normalize(value):
    return "".join(x for x in str(value or "").casefold() if x.isalnum())

def match_role(build, phase, row):
    from astra_roles.learned_roles import BUILD
    if build!=BUILD:return None,None
    lab=row.get("lab_role") or {}
    key=lab.get("id")
    cat=catalogue()
    if key in cat and cat[key]["phase"]==phase:return key,"leo_lab"
    upstream=normalize(row.get("reader"))
    # Exact whole normalized English name; no fuzzy inference, no candidates.
    keys=[key for key,role in cat.items() if role["phase"]==phase and upstream and normalize(role["en"])==upstream]
    return (keys[0],"upstream_exact_name") if len(keys)==1 else (None,None)

def traits(key):
    return sorted(tag for tag,group in ROLE_TAGS.items() if key and key in group.split())

def evaluate(tactic,source,team,decoded=None):
    if decoded is None:
        from astra_roles.adapter import individual_candidates
        decoded=individual_candidates(tactic,source,team)
    if not decoded["slots"]:
        return {"schema":"leo.roles.synergy.v1","state":decoded["status"],"sources":SOURCES,"coverage":{},"rules":[],"slots":[]}
    b=source.get("build");slots=[]
    for r in decoded["slots"]:
        ph=r["phase"];key,provenance=match_role(b,ph,r)
        try:
            mask=int(r["maske"],16)
        except (ValueError,TypeError):
            mask=0
        base=mask & ~((1<<20)|(1<<21))
        code=base.bit_length()-1 if base and base&(base-1)==0 else -1
        zone,side=POS.get(code,("offen","offen"))
        # Wing-back masks 5/6 are still provisional for placement. Do not treat
        # them as a confirmed side in a pairing unless the linked OB slot agrees.
        if code in (5,6):
            counterpart=next((x for x in decoded["slots"] if x["phase"]!=ph and x["mb"]==r["mb"]),None)
            if not counterpart or int(counterpart["maske"],16)&0xFFFFF not in ({4,32} if code==5 else {8,64}):
                side="offen"
        slots.append(dict(phase=ph,slot=r["slot"]+1,identity=r["mb"]+1,role=key,
                          label=(catalogue().get(key) or {}).get("de"),role_source=provenance,
                          zone=zone,side=side,tags=traits(key)))
    rules=[]
    def group(ph,tag,zone=None,side=None):
        return [s for s in slots if s["phase"]==ph and tag in s["tags"] and
                (zone is None or s["zone"]==zone) and (side is None or s["side"]==side)]
    def emit(key,ph,title,assessment,why,people,refs=()):
        rules.append(dict(rule=key,phase=ph,title=title,assessment=assessment,reason=why,
                          slots=list(dict.fromkeys((x["phase"],x["slot"]) for x in people)),
                          source_ids=["official","community","checks",*refs],
                          evidence="role_structure_hypothesis",training_idea=TRAIN[key]))
    for side in ("links","rechts"):
        outside=group("mb","outside_runner","abwehr",side)
        inside_w=group("mb","cut_inside",side=side)
        broad=group("mb","width",side=side)
        invert=group("mb","invert_defender","abwehr",side)
        ob_cover=group("ob","cover_back",side=side)+group("ob","cover_mid",side=side)+group("ob","track",side=side)
        if outside and inside_w:
            emit("flank_overlap","mb",f"{side.title()} · Außenbahn + Halbraum",
                 "ergänzung_mit_bedingung","Der Verteidiger kann außen Breite geben, der Flügel innen anschließen. "+
                 ("Eine seitliche OB-Absicherungsrolle ist vorgesehen; Verhalten nicht gemessen." if ob_cover else
                  "Seitliche OB-Absicherung ist aus den Rollen nicht eindeutig belegt."),
                 [outside[0],inside_w[0],*ob_cover[:1]],["wide"])
        if broad and invert:
            others=group("mb","between_lines")+group("mb","mid_link","mittelfeld","zentral")
            emit("flank_invert","mb",f"{side.title()} · Breite + Einrücken","ergänzung_mit_bedingung",
                 "Flügel hält Breite, Verteidiger kann nach innen anschließen. "+(
                 "Zentrale Mitspieler sind vorhanden: Passwinkel und Raumteilung prüfen." if others else
                 "Ob ein freier Innenraum entsteht, ist nicht gemessen."),
                 [broad[0],invert[0],*others[:1]],["wide"])
        pressing=group("ob","step_backline",side=side)
        if pressing:
            emit("flank_cover","ob",f"{side.title()} · Herausrücken am Flügel",
                 "ergänzung_mit_bedingung" if ob_cover else "prüfbedarf",
                 "Seitliche Sicherungsrolle ist im Plan vorhanden; tatsächliche Deckung nicht belegt." if ob_cover else
                 "Kein eindeutig erkannter Spieler mit seitlichem Sicherungsauftrag auf dieser Seite.",
                 [pressing[0],*ob_cover[:1]],["wide"])
    link=group("mb","forward_link","angriff","zentral")
    depth=group("mb","forward_depth","angriff","zentral")+group("mb","channel_run","angriff","zentral")
    forward=next(((a,d) for a in link for d in depth if a["slot"]!=d["slot"]),None)
    if forward:
        emit("strike_link","mb","Angriff · Verbindung + Tiefe","ergänzung_mit_bedingung",
             "Ein Spieler kann entgegenkommen, der andere Tiefe geben. Passfolge und Strafraumbesetzung prüfen.",forward,["strike"])
    keeper=group("mb","build","tor");base=group("mb","build","abwehr")
    if keeper and base:emit("keeper_build","mb","Torwart + Aufbauverteidiger","ergänzung_mit_bedingung",
                            "Beide Rollen bieten einen kurzen Aufbauansatz. Ob der Passweg unter Druck funktioniert, muss die Partie zeigen.",[keeper[0],base[0]])
    step=group("ob","step_backline",side="zentral");cover=group("ob","cover_back",side="zentral")
    if step and cover:emit("defence_cover","ob","Abwehrzentrum · Herausrücken + Sichern","ergänzung_mit_bedingung",
                           "Ein Verteidiger kann herausrücken, der andere Tiefe sichern. Gegnerlaufwege und Abstand bleiben offen.",[step[0],cover[0]])
    deep=group("mb","deep_link","mittelfeld");run=group("mb","mid_run","mittelfeld")
    pair=next(((a,d) for a in deep for d in run if a["slot"]!=d["slot"]),None)
    guards=group("mb","screen_mb","mittelfeld")
    if pair:
        emit("midfield_link","mb","Mittelfeld · Verbindung + Vorstoß","ergänzung_mit_bedingung",
             "Ein tiefer Verbindungsspieler und ein Läufer bieten verschiedene Höhen. "+("Ein tiefer Sicherungsauftrag ist vorgesehen." if guards else "Sicherung hinter dem Vorstoß prüfen."),[*pair,*guards[:1]])
    press=group("ob","step_mid");screen=group("ob","cover_mid")
    if press:emit("midfield_press","ob","Mittelfeld · Druck + Sicherung","ergänzung_mit_bedingung" if screen else "prüfbedarf",
                  "Hinter dem anlaufenden Spieler ist eine Sicherungsrolle vorgesehen." if screen else
                  "Sicherung hinter dem herausrückenden Mittelfeldspieler nicht eindeutig erkannt.",[press[0],*screen[:1]])
    outlets=group("ob","outlet");track=group("ob","track")
    if outlets and track:emit("rest_attack","ob","Angriff · Gegenstoß + Rückwärtsarbeit","ergänzung_mit_bedingung",
                              "Ein Spieler bleibt als Ziel für den Gegenstoß, der andere kann zurückarbeiten. Ersten Pass nach Gewinn prüfen.",[outlets[0],track[0]])
    coverage={ph:dict(total=sum(x["phase"]==ph for x in slots),
                     known=sum(bool(x["role"]) for x in slots if x["phase"]==ph)) for ph in ("mb","ob")}
    return {"schema":"leo.roles.synergy.v1","state":"available","build":b,
            "sources":SOURCES,"coverage":coverage,"rules":rules,"slots":slots,
            "limits":"Rollenplan-Hypothesen; fehlende Regel ist kein Gegenbeleg. Kein Bonus, keine Positionsmessung und kein Kausalnachweis.",
            "historical_match_link":"not_established"}

def display(report):
    if not report["coverage"]:return ["Keine auswertbaren Rollen für diese Revision."]
    cov=" · ".join(f"{ph.upper()} {v['known']}/{v['total']} Rollen" for ph,v in report["coverage"].items())
    return [cov]+[r["phase"].upper()+" · "+r["title"]+": "+r["reason"] for r in report["rules"]]

def popup_for_snapshot(d,u,context="training"):
    import tkinter as tk
    from tkinter import ttk
    import classic_data41, manual_tactics
    loaded=classic_data41.context(d,allow_unindexed=True)
    win=tk.Toplevel(d.body)
    win.title("LEO · Rollen-Synergien")
    win.geometry("850x575")
    win.transient(d.body.winfo_toplevel())
    win.configure(bg=u.DEEP)
    pin=tk.BooleanVar(master=win,value=False)
    tk.Checkbutton(win,text="Anpinnen",bg=u.DEEP,fg=u.INK,selectcolor=u.DEEP,variable=pin,
                   command=lambda:win.attributes("-topmost",pin.get())).pack(anchor="ne",padx=10,pady=4)
    if not loaded or not loaded[0]["tactics"]:
        u.lbl(win,"Kein bestätigter Taktikstand.",12,u.MUTED).pack(fill="x");return win
    doc=loaded[0]
    chosen=manual_tactics.selected(d.root,doc)
    choices=doc["tactics"]
    selector=ttk.Combobox(win,state="readonly",values=[x["identity"]["native_name"] for x in choices])
    selector.current(choices.index(chosen) if chosen is not None else 0);selector.pack(fill="x",padx=10)
    readout=tk.Text(win,wrap="word",bg=u.DEEP,fg=u.INK,relief="flat",font=("Segoe UI",11),padx=14,pady=12)
    readout.pack(fill="both",expand=True)
    def refresh(_=None):
        t=choices[selector.current()]
        report=evaluate(t,doc["source"],doc["team"])
        lines=["Taktikstand · "+str(doc["source"].get("game_date") or "Datum offen"),
               "Die gewählte gespeicherte Taktik ist kein Nachweis für eine frühere Partie.",*display(report)]
        if context=="training":
            lines+=["","Trainingsideen (keine Änderung des Kalenders):"]+list(dict.fromkeys(r["training_idea"] for r in report["rules"]))
        lines+=["","Quellen:"]+[v["supports"]+" "+v["url"] for v in report["sources"].values()]
        readout.configure(state="normal");readout.delete("1.0","end");readout.insert("1.0","\n\n".join(lines));readout.configure(state="disabled")
    selector.bind("<<ComboboxSelected>>",refresh);refresh()
    return win

# Research context only: no inferred role pairs or new unverified synergy bonuses.
def position_familiarity_research(tab):
    from research_classic_bridge46 import position_context
    return position_context(tab)
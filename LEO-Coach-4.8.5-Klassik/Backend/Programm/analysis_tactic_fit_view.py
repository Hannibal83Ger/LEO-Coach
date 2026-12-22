"""Save-only tactics check, with an explicit human-owned A/B handoff."""
import tkinter as tk
from tkinter import ttk

import studio_edition as edition
import analysis_tactic_fit as fit


def open_check(d,u,games,universe,game,packet,caption,coach,trial_key,save_day):
    from analysis_view import popup, num
    from tactic_context import data
    origin=d.src
    context,team_id=data(d,save_only=True) if trial_key else (None,None)
    draft=(context or {}).get("Lokaler Entwurf (nicht in FM)")
    source={
        "Referenz":(context or {}).get("Taktikname"),
        "Mentalität":(context or {}).get("Mentalität FM"),
        "Formationen":(context or {}).get("Formationen FM"),
        "Lokaler Entwurf":draft,
        "Hinweis":"Plan-Referenz zur Orientierung. Für keine Partie automatisch als tatsächlich gespielte Taktik hinterlegt."
    }
    spatial=fit.map_notes(packet,game["team_id"]) if game else None
    w=popup(d,u,"Taktik · Soll/Ist",caption+" · gespeicherte Spiele, kein Live-Spieltag")
    controls=u.frm(w);controls.pack(fill="x",padx=12,pady=4)
    objective=ttk.Combobox(controls,state="readonly",values=tuple(fit.OBJECTIVES),width=31)
    initial=getattr(d,"tactical_goal",None)
    objective.set(initial if initial in fit.OBJECTIVES else next(iter(fit.OBJECTIVES)))
    objective.pack(side="left",padx=(0,8))
    u.lbl(controls,"Zielwert (optional):",9,padx=5).pack(side="left")
    target=ttk.Entry(controls,width=10);target.pack(side="left",padx=(0,4))
    unit=tk.StringVar()
    u.lbl(controls,textvariable=unit,size=9,padx=4).pack(side="left")
    note=tk.StringVar()
    u.lbl(w,textvariable=note,size=9,padx=12,pady=4,color=u.TEAL).pack(fill="x")
    panel=u.frm(w);panel.pack(fill="both",expand=True,padx=12,pady=4)
    body=tk.Text(panel,wrap="word",bg=u.PANEL,fg=u.INK,borderwidth=0,font=(u.FONT,11),padx=12,pady=8,state="disabled")
    scroll=ttk.Scrollbar(panel,orient="vertical",command=body.yview);body.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");body.pack(side="left",fill="both",expand=True)
    body.tag_configure("section",foreground=u.TEAL,font=(u.FONT,11,"bold"))
    footer=u.frm(w);footer.pack(fill="x",padx=12,pady=4)
    state={}
    def refresh(_=None):
        spec=fit.OBJECTIVES[objective.get()]
        unit.set(spec.metric.unit+(" ↑" if spec.higher else " ↓"))
        raw=target.get().strip().replace(",",".")
        threshold=None
        if raw:
            try:threshold=float(raw)
            except ValueError:threshold=None
            if not fit.stats.valid(threshold) or (spec.metric.bounded and threshold>100):
                note.set("Bitte einen gültigen Zielwert eingeben.");state.clear()
                if chat is not None:chat.configure(state="disabled")
                ab.configure(state="disabled")
                body.configure(state="normal");body.delete("1.0","end");body.configure(state="disabled")
                return
        report=fit.assess(objective.get(),games,universe,threshold,(draft or {}).get("Katalogoptionen"))
        state.clear();state.update(report)
        s=report["Auswahl"]
        note.set(report["Status"]+f' · {s["Belegt"]}/{s["Partien"]} Spielberichte mit Messwert')
        body.configure(state="normal");body.delete("1.0","end")
        def section(h,text):
            body.insert("end",h+"\n","section")
            body.insert("end",text+"\n\n")
        ref=source["Referenz"] or "Keine Save-Taktik lesbar"
        shape=" / ".join(f"{ph}: "+", ".join(p["Position"] for p in players) for ph,players in
                         (source["Formationen"] or {}).items() if players)
        section("SOLL · Plan-Referenz",f'{ref} · {source["Mentalität"] or "Mentalität offen"}\n'+
                (shape+"\n" if shape else "")+(f'Lokaler Entwurf: {len(draft["Änderungen"])} Einträge (nicht in FM).\n' if draft else "")+
                source["Hinweis"]+"\n"+("\n".join(f'{r["Phase"]} · {r["Name"]}: {r["Auswahl"]}'
                    for r in report["Relevanter lokaler Soll-Entwurf"][:8]) or "Keine passende lokale Anweisung belegt."))
        prev,now=report["Vergleich früher"],report["Vergleich aktuell"]
        section("IST · Gespeicherter Messwert",f'{report["Messwert"]}: {num(s["Wert"],3)} {report["Einheit"]} · {s["Belegt"]}/{s["Partien"]} Partien.  '+report["Formel"]+
                (f'\nVergleich {report["Vergleichspaare"]} Paare: {num(prev["Wert"],3)} → {num(now["Wert"],3)}. '+(report["Trendhinweis"] or "Kein deutlicher Trend daraus.") if now["Belegt"] else "")+
                "\n"+report["Grenze"])
        if spatial:
            label=f'{game["date"]} · {game["opponent"]}'
            pairs=", ".join(f"{a} → {b} ({n})" for a,b,n in spatial["Top-Verbindungen"])
            section("KARTE · "+label,(pairs+"\n" if pairs else "")+spatial["Grenze"])
        if report["Einzeländerung zum Test"]:
            section("EINZELTEST",report["Einzeländerung zum Test"]+"\nRisiko: "+report["Risiko"])
        else:
            section("EINZELTEST","Aus dieser Datenbasis noch keine konkrete Änderung ableiten.")
        section("GEGENPROBE",report["Gegenprobe"])
        body.configure(state="disabled")
        ab.configure(state="normal" if trial_key and report["Einzeländerung zum Test"] else "disabled")
        if chat is not None:chat.configure(state="normal")
    def ask():
        refresh()
        if not state or d.src!=origin:return
        evidence={"Taktik-Soll/Ist":{"Plan":source,"Messung":dict(state),
                  "Kartenausschnitt":{"Partie":game["date"]+" · "+game["opponent"],"Belege":spatial} if spatial else None,
                  "Auftrag":"Prüfe Plan gegen Befund. Keine gespielte Taktik, kein Torablauf und keine Ursache aus Aggregaten ableiten. "
                            "Genau einen Test mit Messgröße und Risiko, oder eine Gegenprobe, wenn der Beleg fehlt."}}
        coach(evidence)
    def trial():
        refresh()
        change=state.get("Einzeländerung zum Test")
        if not trial_key or not change or origin!=d.src:return
        import tactic_trials
        reports=[{**g,"stats":g.get("own"),"against":g.get("other")} for g in universe]
        tactic_trials.window(d,u,trial_key,[change],reports,objective.get(),state["Messwert"],save_day)
    u.btn(controls,"Abgleichen",refresh,True).pack(side="right",padx=6)
    chat=u.btn(footer,"Mit Leo besprechen",ask,True) if edition.WITH_AI else None
    if chat is not None:chat.pack(side="right",padx=4)
    ab=u.btn(footer,"A/B-Testplan öffnen",trial);ab.pack(side="right",padx=4)
    def objective_changed(_):
        target.delete(0,"end");refresh()
    objective.bind("<<ComboboxSelected>>",objective_changed)
    target.bind("<Return>",refresh)
    refresh()
    return w

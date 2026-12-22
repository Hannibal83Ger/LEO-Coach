"""Trainerzentrale: local text coach with bounded, source-labelled FM facts."""
import queue
import threading
import time
import tkinter as tk

from studio_edition import WITH_AI
from football_leo import CoachModules
import tactics_advice as advisor
from tactic_context import data
import career_bus as career
import sqlite3

PROMPTS=(("Nächster Gegner","Wie würdest du gegen den nächsten Gegner anfangen? Nenne Befund, Änderung und Messgröße."),
         ("Chancenqualität","Was sagen unsere Schüsse und xG? Welche eine Änderung soll ich als Erstes testen?"),
         ("Rollen prüfen","Welche Rollen in meiner Taktik passen gut zusammen? Wo könnte es einen Konflikt geben?"))

def chat_data(d,*,transfer_first=False,focused=None,module="Übersicht",extra=None,_snapshot=None):
    from normal_fm_source import coach
    return coach(d)


def providers(d):
    if not hasattr(d,"coach_modules"):d.coach_modules=CoachModules()
    return d.coach_modules

def open_coach(d,u,module):
    if not WITH_AI:return None
    import leo_ai
    old=getattr(d,"unified_coach_window",None)
    if old is not None and old.winfo_exists():old.destroy()
    d.unified_coach_window=leo_ai.open_chat(d,u,lambda:chat_data(d,module=module),prompts=PROMPTS)


def mount(d,u):
    stage=u.frm(d.body);stage.pack(fill="both",expand=True)
    from tk_lifetime import Lifetime
    life=Lifetime(stage)
    right=u.frm(stage,u.PANEL);right.pack(side="right",fill="y",padx=(12,0))
    left=u.frm(stage);left.pack(side="left",fill="both",expand=True)
    from home_view import mount as home_cards
    refresh_cards=home_cards(left,d,u)
    def refresh_home():
        context()
        refresh_cards()
    d.refresh_home=refresh_home
    def clear_refresh(event):
        if event.widget is stage and getattr(d,"refresh_home",None) is refresh_home:d.refresh_home=None
    stage.bind("<Destroy>",clear_refresh,add="+")
    text=tk.StringVar()
    job=tk.StringVar()
    u.lbl(right,"VEREIN UND DATENSTAND",10,u.TEAL,bold=True,padx=12,pady=8).pack(fill="x")
    u.lbl(right,textvariable=text,wraplength=230,padx=12,pady=6).pack(fill="x")
    u.lbl(right,textvariable=job,wraplength=230,padx=12,pady=6,size=9,color=u.MUTED).pack(fill="x")
    def context():
        from normal_fm_source import get
        observed=get(d)
        if observed:
            text.set(observed["club"]+"\nNormales FM-Menü\n"+(observed["game_date"] or "Datum nicht erfasst"))
        else:
            text.set("Keine bestätigte FM-Menübeobachtung geladen.")
        return chat_data(d) if WITH_AI else None
    def trainer_knowledge():
        import analysis_data
        from leo_memory import memory_folder
        from trainer_memory_view import open_panel
        info, team_id = data(d, save_only=True)
        scope = (info or {}).get("_memory_scope")
        if not scope:
            job.set("Für Trainerwissen zuerst einen eindeutig betreuten Verein laden.")
            return
        revision = d.src
        def snapshot():
            current = d.src
            doc = analysis_data.cache(d.db,current,team_id) if current == revision else None
            return info["Verein"], current, info["Taktikstand"]["Datum"], info.get("Taktikname"), (doc or {}).get("games",[])
        previous = getattr(d, "trainer_memory_window", None)
        if previous is not None and previous.winfo_exists():
            previous.destroy()
        d.trainer_memory_window = open_panel(stage.winfo_toplevel(),u,memory_folder(d),scope,snapshot)
    def load_report():
        _,team_id=data(d)
        if not team_id or not d.track:
            job.set("Kein lokaler Spielstand für einen Gegnerbericht verfügbar.");return
        src,track=d.src,d.track
        load.configure(state="disabled");job.set("Lese Gegner und letzte Spiele …")
        result=queue.Queue()
        root=d.root
        def work():
            try:advisor.collect(root,src,team_id,track);result.put(True)
            except Exception:result.put(False)
        def poll():
            try:ok=result.get_nowait()
            except queue.Empty:life.after(110,poll);return
            load.configure(state="normal")
            job.set("Bericht geladen." if ok and src==d.src else "Für den aktuellen Stand nicht lesbar oder Spielstand gewechselt.")
            refresh_home()
        threading.Thread(target=work,daemon=True).start();life.after(110,poll)
    load=u.btn(right,"Gegnerbericht laden",load_report,True)
    load.pack(fill="x",padx=10,pady=(4,8))
    u.btn(right,"Spielstand auswählen",d.choose).pack(fill="x",padx=10,pady=3)
    u.btn(right,"Trainerwissen & Experimente",trainer_knowledge).pack(fill="x",padx=10,pady=3)
    if WITH_AI:
        import compute_monitor
        u.btn(right,"Hardware & Aufgaben",lambda:compute_monitor.open_panel(d,u)).pack(fill="x",padx=10,pady=3)
    for label in ("Aufstellung","Taktik","Scouting"):
        u.btn(right,label,lambda p=label:d.show(p)).pack(fill="x",padx=10,pady=3)
    context()
    if WITH_AI:
        import leo_ai
        leo_ai.open_chat(d,u,context,parent=left,embedded=True,prompts=PROMPTS)
    else:
        panel=u.frm(left,u.PANEL);panel.pack(fill="both",expand=True)
        u.lbl(panel,"TRAINERBÜRO · OHNE KI",size=14,bold=True,padx=12,pady=10).pack(anchor="w")
        u.lbl(panel,"Spielstand, Kennzahlen und lokale Auswertungen. Kein Modell, kein Chat, kein Download.",
              size=10,color=u.MUTED,padx=12,pady=5,wraplength=620).pack(anchor="w")
        cards=u.frm(panel);cards.pack(fill="x",padx=12,pady=12)
        for title,page in (("Scouting & GEM-Suche","Scouting"),("Aufstellung","Aufstellung"),("Taktik","Taktik"),("Data Center","Spielanalyse")):
            u.btn(cards,title,lambda page=page:d.show(page)).pack(side="left",padx=(0,5))

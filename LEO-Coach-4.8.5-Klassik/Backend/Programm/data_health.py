"""Local source and coverage desk. No model or game service."""
from pathlib import Path
import sqlite3
def count(db,sql,*params):
    try:return db.execute(sql,params).fetchone()[0]
    except sqlite3.Error:return None
def human(n):
    return "Nicht eingelesen" if n is None else f"{n:,}".replace(",",".")
def mount(d,u):
    from classic_data41 import context
    from long_term_archive_view import open_archive
    from reference_library_view import open_library
    host=u.frm(d.body,u.PANEL);host.pack(fill="both",expand=True)
    saved=context(d)
    db=d.db;source=getattr(d,"committed_src",None)
    players=count(db,"select count(*) from players where src=?",source) if source else None
    local=count(db,"select count(*) from leo_reference_item_v1 where origin=?", "lokale Originaldatei")
    saves=count(db,"select count(*) from leo_reference_saves_v1 where reader like ?", "%:2")
    rpt=Path(d.root)/"LEO-Nachspiel.sqlite"
    rows=[
      ("BESTÄTIGTE SCHATTENKOPIE",f"Save {saved[0]['source']['game_date']} · FM {saved[0]['source']['build']}" if saved else "Nicht verbunden", "Live-Abgleich pausiert. Die Module verwenden nur gespeicherte Stände."),
      ("LOKALE DEVELOPER-API","LEO Coach 4.1", "Die API wird bei Bedarf im Hauptfenster aktiviert. Classic startet keinen zweiten Server."),
      ("SCOUTING & GEM",human(players)+" Spieler im gewählten Spielstand" if players is not None else "Kein Spielstand ausgewählt","Nur Spieler-, Preis-, Rollen- und Vertragsdaten, keine Karten."),
      ("NACHSPIEL & MYSTIC STATS","Archiv vorhanden" if rpt.is_file() else "Noch kein Nachspielarchiv","Kurzberichte und Einzelereignisse bleiben getrennt. Nur Spielanalyse lädt die Detailkarten."),
      ("VORLAGEN & ENTWICKLUNG",f"{human(local)} lokale Einträge; {human(saves)} Save-Revisionen","FM26 und FM27 bleiben getrennt. Archivierte Originale sind kein aktueller Menüstand."),
      ("FM-ÜBERGABE","Lokale Planer sind aktiv","Eigene Trainings- und Standardentwürfe ändern FM nicht. Native Übernahme dieser Entwürfe ist nicht verifiziert."),
    ]
    for title,value,note in rows:
        f=u.frm(host,u.DEEP);f.pack(fill="x",padx=11,pady=(8,0))
        u.lbl(f,title,size=9,color=u.TEAL,bold=True,padx=10,pady=4).pack(fill="x")
        u.lbl(f,value,size=14,color=u.FACE,bold=True,padx=10,pady=1).pack(fill="x")
        u.lbl(f,note,size=10,color=u.MUTED,padx=10,pady=5,wraplength=1050).pack(fill="x")
    bar=u.frm(host,u.PANEL);bar.pack(fill="x",padx=11,pady=8)
    u.btn(bar,"Spielstand auswählen",d.choose).pack(side="left",padx=4)
    u.btn(bar,"Vorlagenbibliothek",lambda:open_library(d,u)).pack(side="left",padx=4)
    u.btn(bar,"Langzeitarchiv",lambda:open_archive(d,u)).pack(side="left",padx=4)
    return host

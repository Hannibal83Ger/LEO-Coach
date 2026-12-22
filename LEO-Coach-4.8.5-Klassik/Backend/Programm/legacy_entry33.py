"""Open the requested retained LEO screen; data and API remain shared with 4.1."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/"vendor")]
import coach_start32
PAGES={"classic":"Übersicht","overview":"Übersicht","lineup":"Aufstellung",
       "tactics":"Taktik","analysis":"Spielanalyse","standards":"Standards",
       "training":"Training","scout":"Scouting","mystic":"Mystic Stats",
       "history":"Verlauf","data":"Leo & Daten"}

def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    page=PAGES.get(argv[0] if argv else "classic",PAGES["classic"])
    coach_start32.launch(after_ready=lambda app:app.show(page))

if __name__=="__main__":
    main()

"""CPU-only research projection for the WPF classic test stand."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from research_classic_bridge46 import tactical_shortlist
ALLOWED={"v4-balanced":("V4-1045","balanced"),"v4-group":("V4-1045","elite_floor"),"v4-venue":("V4-1045","venue_floor"),"v5-balanced":("V5-1067","balanced"),"v5-group":("V5-1067","elite_floor"),"v5-venue":("V5-1067","venue_floor")}
if __name__=="__main__":
 if len(sys.argv)!=3 or sys.argv[2] not in ALLOWED:raise SystemExit(2)
 s,o=ALLOWED[sys.argv[2]]
 print(json.dumps(tactical_shortlist(s,o,5),ensure_ascii=False))

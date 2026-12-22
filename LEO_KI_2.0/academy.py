from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
def cards_for(*tags,limit=8):
    book=json.loads((ROOT/"Fussball-Akademie-v0.1.json").read_text(encoding="utf-8"))
    cards=book["cards"]
    if tags:
        cards=[v for v in cards if set(tags)&set(v["tags"])]
    return cards[:limit]
def knowledge_prompt(*tags,limit=8):
    return "\n".join(f"[{v['id']}, {v['trust']}] {v['lesson']} Beispiel: {v['example']} Quelle: {v['source']}" for v in cards_for(*tags,limit=limit))

def practice_cases(limit=5):
    """Separate teaching material; never loaded into a specific game's evidence."""
    f=ROOT/"Fussball-Fallakten-v0.1.json"
    if not f.exists():return []
    book=json.loads(f.read_text(encoding="utf-8"))
    return [v for v in book.get("cases",[]) if v.get("spiel",{}).get("Spiel-ID") not in book.get("holdout_excluded",[])][:limit]

"""Source-only research extension of classical LEO Coach modules. Explicit opt-in; no automatic changes to rankings or FM."""
from pathlib import Path
import sys
def _research():
    root=Path(__file__).resolve().parents[3]/"LEO_KI_2.0"
    if not (root/"research_classic46.py").is_file():raise RuntimeError("LEO Forschungsdaten nicht installiert")
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    import research_classic46
    return research_classic46
def tactical_shortlist(series, objective="balanced", limit=5):
    return _research().robustness(series,objective,limit)
def recruitment_context(attributes):
    return [_research().gem_attribute_evidence(x) for x in attributes]
def training_context():
    return _research().training_effectiveness_guard()
def defensive_context():
    return _research().defending_rule_guard()
def position_context(tab):
    return _research().position_effects("HG-20261207-POS",tab)

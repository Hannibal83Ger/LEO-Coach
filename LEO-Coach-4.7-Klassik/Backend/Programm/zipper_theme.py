"""LEO Studio 3.0: original Navy palette, inspired by FM dark layouts."""
import os
BG = "#0C0A19"
SIDE = "#171229"
PANEL = "#211936"
EDGE = "#322755"
INK = "#F4F7FF"
MUTED = "#B3AACC"
ACC = "#BA91FF"
TEAL = "#43F2D5"
DARK = "#141827"
WARNING = "#FFBE75"
LIGHT = "#493867"
DEEP = "#171229"
FACE = "#F4F7FF"
LINE = "#322755"
PITCH = "#183044"
GRASS = "#203B50"
MARK = "#A0B1C2"
OPPONENT = "#FF8697"
ATTACK = "#e9a1e1"
MID = "#35E89B"
DEFENCE = "#73cee8"
KEEPER = "#b1bdcf"
AI = "#A78BFA"
BLUE = "#70B9EF"
POSITIVE = "#35E89B"
NEUTRAL = "#E4B954"


if os.environ.get('LEO_3_THEME')=='standard':
    BG = "#080D16"
    SIDE = "#0D1522"
    PANEL = "#111C2C"
    EDGE = "#27394D"
    INK = "#F2F6FC"
    MUTED = "#A9B9CD"
    ACC = "#00E5D4"
    TEAL = "#00E5D4"
    DARK = "#10181b"
    WARNING = "#FF963F"
    LIGHT = "#20354C"
    DEEP = "#172538"
    FACE = "#F2F6FC"
    LINE = "#355460"
    PITCH = "#0d2b24"
    GRASS = "#13362c"
    MARK = "#679b88"
    BLUE = "#42A5FF"


def _wolke_tokens():
    import re
    from pathlib import Path
    from xml.etree import ElementTree
    p=Path(__file__).resolve().parents[2]/"Design"/"Woelkchen-UI.svg"
    if not p.is_file() or p.stat().st_size>400000:return {}
    xml=ElementTree.fromstring(p.read_bytes())
    return {e.get("id","")[6:]:e.get("fill") for e in xml.iter()
            if e.get("id","").startswith("token-") and re.fullmatch(r"#[a-fA-F0-9]{6}",e.get("fill",""))}

try:
    _theme=_wolke_tokens()
    for _var,_key in {"BG":"background","SIDE":"rail","PANEL":"well","EDGE":"edge","INK":"text",
                      "FACE":"text","MUTED":"muted","ACC":"violet","TEAL":"mint","DEEP":"panel",
                      "DARK":"background","LINE":"edge","WARNING":"amber","OPPONENT":"rose",
                      "PITCH":"pitch_dark","GRASS":"pitch_light","BLUE":"chart_blue"}.items():
        if _key in _theme:globals()[_var]=_theme[_key]
except (OSError,ValueError,SyntaxError):
    pass

def position_color(position):
    if position == "TW":
        return KEEPER
    if position in ("IV", "RV", "LV", "SW", "LWB", "RWB"):
        return DEFENCE
    if position in ("ST", "LA", "RA", "OM"):
        return ATTACK
    return MID


def tag(parent, u, label, *, accent=TEAL):
    return u.lbl(parent, label, 8, accent, bold=True, padx=10, pady=4)


def border(widget, accent=LINE):
    widget.configure(highlightthickness=1, highlightbackground=accent, highlightcolor=accent)
    return widget

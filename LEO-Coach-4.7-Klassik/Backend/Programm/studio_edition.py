"""One Studio application; the edition only enables optional adapters."""
from pathlib import Path
import os

DEFAULT = "ki"
SUPPORTED = frozenset(("ki", "ohne-ki"))


def read_edition(base=None, env=None):
    base = Path(__file__).parent if base is None else Path(base)
    env = os.environ if env is None else env
    marker = base / "_studio_edition.txt"
    # The packaged marker is authoritative; environment override is for source tests.
    value = marker.read_text(encoding="utf-8").strip() if marker.is_file() else env.get("LEO_STUDIO_EDITION", DEFAULT)
    if value not in SUPPORTED:
        raise ValueError(f"Unbekannte Studio-Edition: {value!r}")
    return value


EDITION = read_edition()
WITH_AI = EDITION == "ki"
# The existing standalone native bridge is not required for Save/Archive
# analysis. Preserve the earlier installed KI adapter only where provided.
WITH_LIVE_READER = False  # Normal FM menu; no process reader in either edition.

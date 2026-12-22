"""Opt-in loopback Developer API using the existing LEO service."""
import argparse
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

# Embeddable Python uses an isolated ._pth; the executing application module directory is explicit.
sys.path.insert(0, str(Path(__file__).resolve().parent))
DATA = Path(__file__).resolve().parent.parent / "Daten"

def default_discovery():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_STATE_HOME")
    home = Path(base) if base else Path.home() / ("AppData/Local" if os.name == "nt" else ".local/state")
    return home / "LEO-Coach-4.5-KI" / "LEO-Developer-API.json"

@contextmanager
def exclusive(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("a+b") as h:
        h.seek(0, 2)
        if h.tell() == 0:
            h.write(b"0"); h.flush()
        h.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield

def probe(discovery):
    if discovery.stat().st_size > 8192:
        raise ValueError("Invalid discovery record")
    record = json.loads(discovery.read_bytes())
    u = urlsplit(record.get("developer_base_url") or record["base_url"])
    if u.scheme != "http" or u.hostname != "127.0.0.1" or not u.port or u.username or u.password:
        raise ValueError("Not a local API")
    token = record.get("read_bearer_token") or record["bearer_token"]
    conn = http.client.HTTPConnection("127.0.0.1", u.port, timeout=3)
    try:
        conn.request("GET", "/api/v1/health", headers={"Authorization":"Bearer "+token})
        response = conn.getresponse()
        response.read(65_536)
        if response.status != 200:
            raise OSError("Developer API not ready")
    finally:
        conn.close()
    return f"http://127.0.0.1:{u.port}/api/v1"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["serve","check"])
    parser.add_argument("--root", type=Path, default=DATA)
    parser.add_argument("--discovery", type=Path, default=default_discovery())
    parser.add_argument("--port", type=int, default=27454)
    parser.add_argument("--stdin-stop", action="store_true", help="Stop when the parent closes stdin")
    parser.add_argument("--read-only", action="store_true", help="Do not expose LAB writes")
    parser.add_argument("--astra", action="store_true", help="Separate local read-only connection for Astra")
    parser.add_argument("--live-pid",type=int)
    a = parser.parse_args()
    if not 0 <= a.port <= 65535:
        parser.error("port outside 0..65535")
    if a.astra:
        a.read_only=True
        a.discovery=default_discovery().with_name("LEO-Astra-READ.json")
        a.port=27455
    discovery = a.discovery.expanduser().resolve()
    if a.command == "check":
        try:
            print(probe(discovery))
            return 0
        except (OSError,ValueError,TypeError,KeyError):
            return 1
    try:
        from local_api import API
        root = a.root.resolve(strict=True)
        if not (root/"fm-save-snapshots.sqlite3").is_file():
            raise ValueError("No LEO data root")
        os.umask(0o077)
        with exclusive(discovery.with_suffix(".lock")):
            api=API(root,port=a.port,discovery_file=discovery,enable_lab_write=not a.read_only)
            from datawatch49 import start_watch,live_day_scoped
            reader_dir=Path(os.environ.get("LEO_READER_ROOT",str(Path(__file__).resolve().parents[3]/"FM27-Reader"))).expanduser()
            datawatch_stop=start_watch(root,lambda:live_day_scoped(root,a.live_pid,reader_dir),period_seconds=30)
            from matcharchive_watch49 import start as start_matcharchive
            archive_stop=start_matcharchive()
            try:
                # The discovery record is not printed. Parent can request shutdown via EOF.
                if os.name!="nt":
                    discovery.chmod(0o600)
                if a.stdin_stop:
                    while sys.stdin.buffer.read(256):
                        pass
                else:
                    threading.Event().wait()
            except KeyboardInterrupt:
                pass
            finally:
                archive_stop.set()
                datawatch_stop.set()
                api.close()
    except (OSError,ValueError,TypeError) as e:
        print("LEO Developer API: " + type(e).__name__ + ". Check port, permissions and data folder.",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())

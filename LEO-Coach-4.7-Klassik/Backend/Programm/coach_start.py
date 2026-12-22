"""Bundle startup. Keep working 3.0 data in its own explicit directory."""
from pathlib import Path
import contextlib, ctypes, os, sqlite3, sys, tempfile, time, traceback
here=Path(__file__).resolve().parent
release=here.parent
log=release/"Protokolle"
smoke="--selftest" in sys.argv
sys.path[:0]=[str(here),str(here/"vendor")]
os.environ["LEO_STUDIO_EDITION"]="ohne-ki"
if "--standard" in sys.argv:os.environ["LEO_3_THEME"]="standard"
else:os.environ.pop("LEO_3_THEME",None)
def data_root():
    config=release/"Datenpfad.txt"
    if config.is_file():
        value=config.read_text(encoding="utf-8-sig").strip()
        if value:
            target=(release/value).resolve()
            if target.is_dir():return target
            raise OSError("Der konfigurierte LEO-3.0-Datenordner fehlt. Datenpfad.txt prüfen.")
    return release/"Daten"
def run_smoke():
    from tkinter import Tk,Button
    from tkinter.ttk import Notebook
    from studio_edition import WITH_AI,WITH_LIVE_READER
    import desk, fmsave, training_center, post_match_archive, mystic_stats
    assert not WITH_AI and not WITH_LIVE_READER
    assert Path(fmsave.__file__).resolve().is_relative_to(here/"vendor")
    assert len(training_center.LIB)>10
    src=data_root()/"LEO-Nachspiel.sqlite"
    with tempfile.TemporaryDirectory(prefix="leo3-release-smoke-") as tmp:
        target=Path(tmp)
        if src.is_file():
            with contextlib.closing(post_match_archive.open_readonly(src)) as db, contextlib.closing(sqlite3.connect(target/src.name)) as out:
                db.backup(out)
        d=None
        r=Tk()
        r.withdraw()
        problems=[]
        r.report_callback_exception=lambda t,e,tb:problems.append("".join(traceback.format_exception(t,e,tb)))
        desk.Desk.auto_start=lambda self:None
        desk.Desk.poll_save=lambda self:None
        desk.local_api.API=lambda root: (_ for _ in ()).throw(OSError("Kein Listener im Pakettest"))
        try:
            d=desk.Desk(r,target)
            for page in d.nav:
                d.show(page)
                r.update_idletasks()
                r.update()
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            labels={w.cget("text") for w in walk(r) if isinstance(w,Button)}
            assert {"Sync","Re-Sync"} <= labels
            assert "Mystic Stats" in d.nav and "Training" in d.nav and "Standards" in d.nav
            assert not problems, problems
            d.show("Mystic Stats")
            r.update_idletasks()
            if src.is_file():
                assert any(isinstance(w,Notebook) for w in walk(d.body))
                with contextlib.closing(post_match_archive.open_readonly(target/src.name)) as db:
                    rows=sum(len(mystic_stats.reports(db,branch[0])) for branch in mystic_stats.branch_list(db))
                    assert rows>0
            else:rows=0
            assert not problems, problems
            assert not any(m in sys.modules for m in ("leo_ai","leo_setup","leo_sidecar","compute_monitor"))
            return "OK: EXE -> lokaler Python -> Tk; "+str(len(d.nav))+" Seiten, Sync, Re-Sync, "+str(rows)+" Archivpartien in Mystic Stats, FM-Reader aus Beipack, kein KI-/Live-Modul."
        finally:
            if d:d.close()
            else:r.destroy()
def main():
    if smoke:
        log.mkdir(exist_ok=True)
        s=run_smoke()
        (log/"Pakettest.txt").write_text(s,encoding="utf-8")
        return
    root=data_root();root.mkdir(exist_ok=True)
    import desk
    sys.argv=[sys.argv[0],str(root)]
    desk.launch()
if __name__=="__main__":
    try:main()
    except Exception:
        log.mkdir(exist_ok=True)
        (log/("Pakettest.txt" if smoke else "Startfehler.txt")).write_text(traceback.format_exc(),encoding="utf-8")
        if not smoke:ctypes.windll.user32.MessageBoxW(0,"LEO konnte nicht starten. Details im Ordner Protokolle.","LEO Coach 3.0",0x10)
        raise SystemExit(1)

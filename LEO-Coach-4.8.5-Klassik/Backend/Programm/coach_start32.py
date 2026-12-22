
"""Klassik 4.1 startup; no executable build."""
from pathlib import Path
import importlib, os, queue, sys, threading, traceback
import tkinter as tk
from tkinter import ttk, messagebox

HERE=Path(__file__).resolve().parent
BASE=HERE
sys.path[:0]=[str(HERE),str(BASE),str(BASE/"vendor")]
os.environ["LEO_STUDIO_EDITION"]="ohne-ki"
from loading31 import Meter

def launch(data=None, *, prepare=None, after_ready=None, visible=True):
    data=Path(data or HERE.parent/"Daten")
    root=tk.Tk()
    root.withdraw()
    splash=tk.Toplevel(root)
    splash.title("LEO Coach 4.1 / Klassik")
    splash.geometry("480x140")
    splash.resizable(False,False)
    if not visible:splash.withdraw()
    ttk.Label(splash,text="LEO Coach startet",font=("Segoe UI",15,"bold")).pack(pady=(15,5))
    meter=Meter(splash,fill="x",padx=18)
    meter.report("Schritt 1 von 3: Programm laden")
    q=queue.Queue()
    pending=None
    def stop():
        if pending is not None:root.after_cancel(pending)
        root.destroy()
    splash.protocol("WM_DELETE_WINDOW",stop)
    def load():
        try:
            mod=(prepare or (lambda:importlib.import_module("desk")))()
            q.put((mod,None))
        except Exception:q.put((None,traceback.format_exc()))
    def fail(details):
        try:(HERE/"Startfehler-3.2.txt").write_text(details,encoding="utf-8")
        except OSError:pass
        if visible:messagebox.showerror("LEO konnte nicht starten","Details stehen in Startfehler-3.2.txt.",parent=splash)
        root.destroy()
    def finish():
        nonlocal pending
        pending=None
        try:mod,error=q.get_nowait()
        except queue.Empty:
            pending=root.after(40,finish)
            return
        if error:fail(error);return
        meter.report("Schritt 2 von 3: Oberfläche und lokale Datenbank öffnen")
        splash.update_idletasks()
        try:
            data.mkdir(parents=True,exist_ok=True)
            app=mod.Desk(root,data)
        except Exception:fail(traceback.format_exc());return
        meter.report("Schritt 3 von 3: Startansicht anzeigen",3,3)
        splash.update_idletasks()
        def show():
            meter.finish();splash.destroy()
            if visible:root.deiconify()
            if after_ready:after_ready(app)
        root.after(100,show)
    threading.Thread(target=load,daemon=True).start()
    pending=root.after(20,finish)
    root.mainloop()

if __name__=="__main__":
    if "--standard" in sys.argv:os.environ["LEO_3_THEME"]="standard"
    if "--selftest" in sys.argv:
        log=HERE.parent/"Protokolle"/"Pakettest.txt"
        try:
            from package_smoke32 import run
            log.write_text(run(),encoding="utf-8")
        except Exception:
            log.write_text(traceback.format_exc(),encoding="utf-8")
            raise SystemExit(1)
    else:launch()

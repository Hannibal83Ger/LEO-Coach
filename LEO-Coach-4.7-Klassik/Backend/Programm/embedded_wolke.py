"""Owned WPF child only. Keep the existing Classic modules and logic."""
import ctypes as c
from ctypes import wintypes as w
import os,sys,tkinter as tk
from pathlib import Path
from legacy_entry33 import PAGES
if len(sys.argv)!=3 or sys.argv[1] not in {"standards","scout","mystic","history","data","training"}:
    raise SystemExit(2)
page=PAGES[sys.argv[1]]
parent=int(sys.argv[2])
u=c.WinDLL("user32",use_last_error=True)
u.IsWindow.argtypes=[w.HWND];u.IsWindow.restype=w.BOOL
u.GetParent.argtypes=[w.HWND];u.GetParent.restype=w.HWND
u.GetWindowLongW.argtypes=[w.HWND,c.c_int];u.GetWindowLongW.restype=c.c_long
u.SetWindowLongW.argtypes=[w.HWND,c.c_int,c.c_long];u.SetWindowLongW.restype=c.c_long
u.SetParent.argtypes=[w.HWND,w.HWND];u.SetParent.restype=w.HWND
u.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT]
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
if not u.IsWindow(parent):raise SystemExit(3)
os.environ["LEO_WOLKE_EMBED"]="1"
from desk import Desk
r=tk.Tk()
r.withdraw()
data=Path(__file__).resolve().parent.parent/"Daten"
app=Desk(r,data)
app.show(page)
r.overrideredirect(True)
r.minsize(1,1)
r.geometry("1x1-12000-12000")
r.deiconify()
r.update_idletasks()
handle=u.GetParent(r.winfo_id()) or r.winfo_id()
style=u.GetWindowLongW(handle,-16)
u.SetWindowLongW(handle,-16,(style&~(0x80000000|0x00C00000|0x00040000))|0x40000000)
c.set_last_error(0)
if not u.SetParent(handle,parent) and c.get_last_error():raise c.WinError(c.get_last_error())
rect=w.RECT()
if u.GetClientRect(parent,c.byref(rect)):
    u.SetWindowPos(handle,None,0,0,max(1,rect.right),max(1,rect.bottom),0x0040|0x0020|0x0004)
def stay():
    if not u.IsWindow(parent):
        r.destroy();return
    r.after(700,stay)
r.after(700,stay)
r.mainloop()

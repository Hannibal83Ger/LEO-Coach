
"""Progress indicators. All widget operations run on the GUI thread."""
import tkinter as tk
from tkinter import ttk

class Meter:
    def __init__(self,parent,**pack):
        self.frame=ttk.Frame(parent,padding=(10,5,10,5))
        self.label=ttk.Label(self.frame,text="")
        self.label.pack(fill="x",pady=(0,4))
        self.bar=ttk.Progressbar(self.frame,mode="indeterminate",maximum=100)
        self.bar.pack(fill="x")
        self.pack=pack or {"fill":"x"}
        self.spinning=False
    def report(self,label,done=None,total=None):
        self.frame.pack(**self.pack)
        if isinstance(total,int) and total>0 and isinstance(done,int) and 0<=done<=total:
            if self.spinning:self.bar.stop()
            self.spinning=False
            self.bar.configure(mode="determinate",maximum=total,value=done)
            self.label.configure(text=f"{label} · {done:,} / {total:,}".replace(",","."))
        else:
            if not self.spinning:
                self.bar.configure(mode="indeterminate",maximum=100,value=0)
                self.bar.start(14)
                self.spinning=True
            self.label.configure(text=label)
    def finish(self,error=False):
        if self.spinning:self.bar.stop()
        self.spinning=False
        if error:
            self.label.configure(text="Laden abgebrochen. Details stehen in der Statuszeile.")
            self.bar.configure(mode="determinate",maximum=100,value=0)
        else:
            self.frame.pack_forget()

"""A delayed, non-modal hover card without stealing keyboard focus."""
import tkinter as tk

import zipper_theme as z


class Hover:
    def __init__(self,canvas):
        self.c=canvas
        self.summary=""
        self.items={}
        self.pending=None
        self.popup=None
        self.key=None
        canvas.bind("<Motion>", self.move,add="+")
        for event in ("<Leave>","<Button-1>","<Destroy>","<Unmap>"):
            canvas.bind(event,self.clear,add="+")

    def set(self,summary,items=None):
        self.clear()
        self.summary=summary
        self.items=items or {}

    def move(self,event):
        found=self.c.find_overlapping(event.x-3,event.y-3,event.x+3,event.y+3)
        key=next((k for k in reversed(found) if k in self.items),None)
        body=self.items.get(key,self.summary)
        if not body:
            self.clear()
            return
        self.position=event.x_root,event.y_root
        if key==self.key and (self.pending or self.popup):
            return
        self.clear()
        self.key=key
        self.pending=self.c.after(220,self.show,body)

    def show(self,body):
        self.pending=None
        x,y=self.position
        if not self.c.winfo_ismapped():
            return
        w=tk.Toplevel(self.c)
        self.popup=w
        w.withdraw()
        w.overrideredirect(True)
        w.transient(self.c.winfo_toplevel())
        try:w.attributes("-topmost",True)
        except tk.TclError:pass
        label=tk.Label(w,text=body,bg=z.PANEL,fg=z.INK,justify="left",anchor="w",
                       padx=12,pady=8,wraplength=365,font=("Segoe UI",10),
                       highlightbackground=z.TEAL,highlightthickness=1)
        label.pack()
        w.update_idletasks()
        if self.popup!=w:
            return
        # The pointer must stay outside the tooltip so the canvas retains hover.
        ww,hh=w.winfo_reqwidth(),w.winfo_reqheight()
        right=self.c.winfo_vrootx()+self.c.winfo_vrootwidth()
        bottom=self.c.winfo_vrooty()+self.c.winfo_vrootheight()
        left=self.c.winfo_vrootx();top=self.c.winfo_vrooty()
        tx=max(left,x+17 if x+17+ww<=right else x-ww-17)
        ty=max(top,y+19 if y+19+hh<=bottom else y-hh-16)
        w.geometry(f"{tx:+d}{ty:+d}")
        w.deiconify()

    def clear(self,_=None):
        if self.pending is not None:
            self.c.after_cancel(self.pending)
            self.pending=None
        if self.popup is not None:
            w,self.popup=self.popup,None
            if w.winfo_exists():w.destroy()
        self.key=None


def get(canvas):
    if not hasattr(canvas,"leo_map_hover"):
        canvas.leo_map_hover=Hover(canvas)
    return canvas.leo_map_hover

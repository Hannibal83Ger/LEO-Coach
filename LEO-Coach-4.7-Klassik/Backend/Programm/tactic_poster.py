"""Portable SVG whitepaper from verified layout/draft context, never a simulation."""
import math
import textwrap
import xml.etree.ElementTree as ET

import zipper_theme as z

SIZES = {"1920 × 1080": (1920,1080), "2560 × 1440": (2560,1440),
         "3440 × 1440": (3440,1440), "3840 × 2160": (3840,2160)}
PHASES = {"ip": "MIT BALL", "oop": "OHNE BALL"}


def render(context, title, subtitle, size):
    width,height = size
    u = height/1080
    vw = width/u
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 {vw} 1080",
                      width=str(width), height=str(height))
    def node(tag, **attrs):
        return ET.SubElement(root, tag, {k.replace("_","-"):str(v) for k,v in attrs.items()})
    def box(x,y,w,h,fill,stroke="none",rx=0):
        node("rect",x=x,y=y,width=w,height=h,fill=fill,stroke=stroke,rx=rx)
    def line(x1,y1,x2,y2,stroke=z.MARK):
        node("line",x1=x1,y1=y1,x2=x2,y2=y2,stroke=stroke)
    def label(x,y,value,size=26,color=z.FACE,anchor="start",bold=False):
        node("text",x=x,y=y,fill=color,font_size=size,font_family="Segoe UI, sans-serif",
             text_anchor=anchor,font_weight="700" if bold else "400").text=str(value)
    box(0,0,vw,1080,z.BG)
    label(45,53,"LEO FM STUDIO  /  THE ZIPPER WHITEPAPER",20,z.TEAL,bold=True)
    label(45,115,title.strip()[:56] or context["name"],57,bold=True)
    label(45,154,subtitle.strip()[:100],25,z.MUTED)
    line(45,184,vw-45,184,z.LINE)
    panel=(vw-158)*.34
    aside=panel*2+124
    for i,(phase,head) in enumerate(PHASES.items()):
        x=45+i*(panel+20)
        box(x,210,panel,774,z.PANEL,z.LINE,5)
        label(x+23,258,head,27,z.TEAL,bold=True)
        pitch_width=min(panel-56,395)
        px=x+(panel-pitch_width)/2
        py=286
        pitch_height=633
        for stripe in range(8):
            box(px,py+pitch_height*stripe/8,pitch_width,pitch_height/8,z.GRASS if stripe%2 else z.PITCH)
        box(px,py,pitch_width,pitch_height,"none",z.MARK)
        cx=px+pitch_width/2
        cy=py+pitch_height/2
        line(px,cy,px+pitch_width,cy)
        node("circle",cx=cx,cy=cy,r="54",fill="none",stroke=z.MARK)
        for end in (0,1):
            box(cx-pitch_width*.28,py+end*(pitch_height-101),pitch_width*.56,101,"none",z.MARK)
            box(cx-pitch_width*.13,py+end*(pitch_height-34),pitch_width*.26,34,"none",z.MARK)
        for q in context.get("phases",{}).get(phase,[]):
            xy=q.get("xy")
            if not isinstance(xy,(list,tuple)) or len(xy)!=2 or not all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in xy):
                continue
            sx=px+min(.92,max(.08,xy[0]))*pitch_width
            sy=py+min(.93,max(.05,xy[1]))*pitch_height
            pos=q.get("pos") or "?"
            role=q.get("draft_role") or q.get("fm_role") or "Rolle offen"
            fill=z.position_color(pos)
            node("circle",cx=sx,cy=sy,r=18,fill=fill,stroke=z.BG,stroke_width="2")
            label(sx,sy+5,pos,13,z.DARK,"middle",True)
            name=(q.get("name") or "").split()
            label(sx,sy+36,name[-1][:16] if name else f"Slot {q['slot']+1}",16,z.FACE,"middle",True)
            label(sx,sy+55,textwrap.shorten(role,width=26,placeholder="…"),13,z.MUTED,"middle")
    box(aside,210,vw-aside-45,774,z.PANEL,z.LINE,5)
    x=aside+24;y=256;cols=max(22,int((vw-aside-94)/12))
    def para(text,color=z.FACE,max_lines=3):
        nonlocal y
        rows=textwrap.wrap(str(text),width=cols,max_lines=max_lines,placeholder="…")
        for r in rows:
            label(x,y,r,22,color);y+=31
        y+=8
    label(x,y,"TAKTISCHE BASIS",26,z.TEAL,bold=True);y+=42
    para(context.get("club") or "Verein offen")
    para(f"{context.get('source') or 'Quellenstand offen'} · {context.get('date') or 'ohne Datum'}",z.MUTED)
    para("Schematische Formationen; keine gemessenen Laufwege.")
    y+=18;label(x,y,"LOKALER ENTWURF",26,z.AI,bold=True);y+=42
    changes=context.get("changes") or ()
    if not changes:para("Keine Änderungen im Entwurf.")
    for change in changes:
        if y>875:
            para("Weitere Änderungen im Studio.",z.MUTED,1);break
        para("• "+change,max_lines=2)
    label(45,1039,"LEO FM STUDIO  /  FM-STAND UND ENTWURF GETRENNT  /  KEINE FMF-DATEI",19,z.MUTED,bold=True)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def dialog(parent,u,context):
    import tkinter as tk
    from tkinter import filedialog, ttk
    win=tk.Toplevel(parent,bg=u.BG);win.title("LEO · Whitepaper-Export");win.geometry("570x320")
    u.lbl(win,"TAKTIK-WHITEPAPER",17,u.TEAL,bold=True,padx=15,pady=8).pack(fill="x")
    title=tk.StringVar(value=context["name"])
    subtitle=tk.StringVar(value="Formationen und lokaler Entwurf")
    for caption,value in (("Titel",title),("Untertitel",subtitle)):
        u.lbl(win,caption,10,u.MUTED,padx=15).pack(fill="x")
        ttk.Entry(win,textvariable=value).pack(fill="x",padx=15,pady=3)
    size=ttk.Combobox(win,values=list(SIZES),state="readonly")
    size.current(0);size.pack(anchor="w",padx=15,pady=7)
    status=tk.StringVar()
    def save():
        name=filedialog.asksaveasfilename(parent=win,defaultextension=".svg",
                filetypes=[("Skalierbares Whitepaper",".svg")],initialfile="LEO-Taktik-Whitepaper.svg")
        if not name:return
        try:
            from pathlib import Path
            Path(name).write_text(render(context,title.get(),subtitle.get(),SIZES[size.get()]),encoding="utf-8")
        except OSError:
            status.set("Whitepaper konnte nicht geschrieben werden.");return
        status.set("Whitepaper als SVG gespeichert.")
    u.btn(win,"SVG speichern",save,True).pack(anchor="e",padx=15,pady=4)
    u.lbl(win,textvariable=status,size=10,color=u.MUTED,padx=15).pack(fill="x")
    return win

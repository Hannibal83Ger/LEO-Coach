"""Native views for a separately identified fixed archive."""
import tkinter as tk
from tkinter import ttk
from queue import Queue,Empty
import threading
from collections import Counter
import capture_spatial as sp
from data_center_workspace import frame,label,btn,canvas,select,text,OWN,OPP,LEO,RAISED,SIDE,TEXT,SUB

def shape_view(parent,u,c):
    data=c.get("shape",[])
    settings={"side":c.get("own","home"),"period":None,"phase":None}
    bar=frame(parent,SIDE);bar.pack(fill="x",padx=8,pady=8)
    caption=tk.StringVar()
    label(parent,textvariable=caption,size=10,fg=TEXT,padx=10,pady=7,wraplength=920).pack(fill="x")
    cv=canvas(parent)
    status=tk.StringVar()
    label(parent,textvariable=status,size=9,fg=SUB,padx=10,pady=8,wraplength=850).pack(fill="x")
    def paint(*_):
        from analysis_view import pitch
        cv.delete("all")
        w,h=cv.winfo_width(),cv.winfo_height()
        if min(w,h)<50:return
        item=sp.compare(data,**settings)
        if not item:
            caption.set("Keine belegten Frames in dieser Auswahl.");status.set("");return
        frame_count=item["frames"]
        caption.set(f"{item['width_m']:.1f} m Breite    ·    {item['depth_m']:.1f} m Tiefe    ·    {item['dispersion_m']:.1f} m Ø zum Schwerpunkt")
        status.set(f"{frame_count}/{item['total_frames']} Frames mit mindestens acht Feldpunkten der ausgewählten Seite. "
                   "Gemessene Ausdehnung, keine Abwehrlinienhöhe. Raster: Positionen, keine Raumkontrolle.")
        xy,_,_=pitch(cv,w,h,studio=True)
        peak=max(item["occupancy"].values(),default=1)
        for (x,y),n in item["occupancy"].items():
            o=(n/peak)**.55
            color=f"#{int(22+34*o):02x}{int(54+133*o):02x}{int(75+94*o):02x}"
            cv.create_rectangle(*xy(x/6,(8-y)/9),*xy((x+1)/6,(9-y)/9),fill=color,outline="#729993",
                                stipple="gray50",tags=("capture-shape-cell",))
    def change(key,value):settings[key]=value;paint()
    select(bar,("Heim","Gast"),"Heim" if settings["side"]=="home" else "Gast",
           lambda v:change("side","home" if v=="Heim" else "away"),12)
    select(bar,("Alle Phasen","Mit Ball","Ohne Ball","Unbekannt"),"Alle Phasen",
           lambda v:change("phase",{"Mit Ball":"MB","Ohne Ball":"OB","Unbekannt":"unknown"}.get(v)),15)
    select(bar,("Alle Abschnitte","Abschnitt 1","Abschnitt 2"),"Alle Abschnitte",
           lambda v:change("period",int(v[-1]) if v.startswith("Abschnitt") else None),17)
    cv.bind("<Configure>",paint)

def replay(parent,u,c,path,signature):
    from analysis_view import pitch
    shots=[e for e in c["events"] if 1<=e["type"]<=5 and c["firstTick"]<=e["tick"]<=c["lastTick"]]
    if not shots:
        text(parent,["Keine bestätigten Abschlussevents in dieser Aufnahme."]);return
    state={"frames":[],"index":0,"token":0,"timer":None,"fade":None,"selected":None,"playing":False,"ms":80}
    top=frame(parent,SIDE);top.pack(fill="x",padx=8,pady=5)
    names={(p["side"],p["playerId"],p["slot"]):p for p in c["players"] if p["uid"]}
    by_uid={p["uid"]:p for p in c["players"] if p["uid"]}
    options={f'{e["sequence"]} · Tick {e["tick"]} · {"Tor" if e["type"]==1 else "Schuss"} · {by_uid.get(e.get("uid"),{}).get("name") or "Spieler offen"}':e
              for e in shots}
    caption=tk.StringVar()
    label(parent,textvariable=caption,size=10,fg=TEXT,padx=10,pady=4).pack(fill="x")
    cv=canvas(parent)
    q=Queue()
    from analysis_match_acceptance import hoff_reference_selector, scene_worker, open_hoffenheim_evidence
    reference=hoff_reference_selector(c)
    reference_results=Queue()
    scene={"active":False,"window":None}
    def open_reference():
        if not reference or scene["active"]:return
        previous=scene["window"]
        if previous is not None and previous.winfo_exists():
            previous.lift();return
        scene["active"]=True;state["playing"]=False
        reference_button.configure(state="disabled")
        caption.set("Prüfe Originalarchiv und beide exakten Hoffenheim-Frames …")
        # No Tk object, StringVar or callback reaches the worker.
        threading.Thread(target=scene_worker,args=(path,reference,reference_results),daemon=True).start()
    if reference:
        control=frame(parent,SIDE);control.pack(fill="x",padx=8,pady=(0,4),before=cv)
        reference_button=btn(control,"Referenz: drittes Gegentor öffnen",open_reference)
        reference_button.pack(side="left")
        label(control,"Originalarchiv · Ballverlust 20.768 → Tor 20.824",9,SUB,padx=8).pack(side="left")
    def draw(*_):
        cv.delete("all");w,h=cv.winfo_width(),cv.winfo_height()
        if not state["frames"] or min(w,h)<50:return
        f=state["frames"][state["index"]]
        e=state["selected"]
        caption.set(f"Tick {f['tick']} / Schuss bei {e['tick']} · Abschnitt {f['period']} · Ballhöhe {f['ball_height_cm']} cm · Ballort nicht dekodiert")
        xy,_,_=pitch(cv,w,h,studio=True)
        for side,pid,slot,x,y in f["players"]:
            a,b=xy((1+x)/2,(1-y)/2)
            profile=names.get((side,pid,slot),{})
            target=profile.get("uid") and profile["uid"]==e.get("uid")
            r=10 if target else 7
            cv.create_oval(a-r,b-r,a+r,b+r,fill=SIDE,outline=LEO if target else OWN if side=="home" else OPP,width=3 if target else 1,
                           tags=("capture-replay-player",))
            if profile.get("shirtNumber"):cv.create_text(a,b,text=str(profile["shirtNumber"]),fill=TEXT,font=("Segoe UI",8))
            if target and profile.get("name"):
                cv.create_text(a+13,b,anchor="w",text=profile["name"],fill=TEXT,font=("Segoe UI",9))
    def adjust(step):
        if state["frames"]:
            state["index"]=max(0,min(len(state["frames"])-1,state["index"]+step))
            draw()
    def playback():
        state["timer"]=None
        if not state["playing"] or not state["frames"]:return
        if state["index"]>=len(state["frames"])-1:
            state["playing"]=False;return
        adjust(1);state["timer"]=parent.after(state["ms"],playback)
    def toggle():
        if not state["frames"]:return
        if state["playing"]:state["playing"]=False
        else:
            state["playing"]=True
            if state["index"]>=len(state["frames"])-1:state["index"]=0
            if state["timer"] is None:playback()
    def get_selected(option):
        e=options[option];state["selected"]=e;state["token"]+=1
        token=state["token"];state["frames"]=[];state["playing"]=False
        caption.set("Lese gemessene Frames dieser Szene …")
        cv.delete("all")
        def fetch():
            try:
                lo=max(c["firstTick"],e["tick"]-80)
                hi=min(c["lastTick"],e["tick"]+14)
                frames=sp.clip(path,c["matchId"],lo,hi,file_sig=signature)
                q.put((token,frames,None))
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                q.put((token,[],"Szene nicht lesbar oder Aufnahmedatei geändert."))
        threading.Thread(target=fetch,daemon=True).start()
    def poll():
        state["fade"]=None
        try:
            while True:
                token,frames,err=q.get_nowait()
                if token==state["token"]:
                    if err:caption.set(err)
                    else:
                        state["frames"]=frames;state["index"]=0;draw()
        except Empty:pass
        try:
            verified,err=reference_results.get_nowait()
        except Empty:pass
        else:
            scene["active"]=False
            reference_button.configure(state="normal")
            if err:
                caption.set(err)
            else:
                from types import SimpleNamespace
                shell=SimpleNamespace(r=parent.winfo_toplevel())
                scene["window"]=open_hoffenheim_evidence(shell,u,verified)
                caption.set("Original bestätigt · zwei exakte Positionsbilder geöffnet.")
        state["fade"]=parent.after(90,poll)
    def close(e):
        if e.widget!=parent:return
        for key in ("fade","timer"):
            if state[key] is not None:parent.after_cancel(state[key]);state[key]=None
        state["token"]+=1
        previous=scene["window"]
        if previous is not None and previous.winfo_exists():previous.destroy()
        scene["window"]=None
    parent.bind("<Destroy>",close,add="+")
    select(top,tuple(options),next(iter(options)),get_selected,41)
    btn(top,"‹ Frame",lambda:adjust(-1)).pack(side="left")
    btn(top,"Abspielen / Pause",toggle).pack(side="left",padx=3)
    btn(top,"Frame ›",lambda:adjust(1)).pack(side="left")
    select(top,("Langsam","Normal","Schnell"),"Normal",
           lambda v:state.update(ms={"Langsam":160,"Normal":80,"Schnell":40}[v]),10)
    cv.bind("<Configure>",draw)
    label(parent,"Archivachsen · Animationsgeschwindigkeit ist keine Aussage zur Spiel-Sekunde.",9,SUB,padx=10,pady=4).pack(fill="x")
    get_selected(next(iter(options)));poll()

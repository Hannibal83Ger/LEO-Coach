"""Local instruction draft and zonal navigation, not a reconstruction of SI's visualiser."""
import tkinter as tk
import pitch_ui
from tkinter import ttk

UNSET="Nicht gesetzt"
# A small LEO planning vocabulary. These choices do not claim to mirror every FM option.
TEAM={
 "ip":{
  "Aufbaudrittel":(("passing","Passdirektheit",("Kürzer","Gemischt","Direkter")),("tempo","Tempo",("Ruhiger","Ausgewogen","Schneller"))),
  "Übergangsdrittel":(("width","Angriffsbreite",("Enger","Ausgewogen","Breiter")),("focus","Angriffsfokus",("Durch die Mitte","Gemischt","Über die Flügel"))),
  "Angriffsdrittel":(("shoot","Abschlussfokus",("Bessere Chancen suchen","Ausgewogen","Früher abschließen")),)},
 "oop":{
  "Tiefer Block":(("cover","Absicherung",("Ausgewogen","Ein Außenverteidiger bleibt")),),
  "Mittlerer Block":(("line","Pressinghöhe",("Tiefer Block","Mittlerer Block","Hohes Pressing")),),
  "Hohes Pressing":(("press","Pressingintensität",("Seltener","Ausgewogen","Öfter")),)},
}
SLOT={
 "ip":(("move","Laufwege",("Position halten","Räume suchen","In die Tiefe starten")),
       ("shoot","Abschluss",("Weniger Distanzschüsse","Ausgewogen","Früher abschließen")),
       ("passing","Passrisiko",("Sicherer","Ausgewogen","Mehr Risiko"))),
 "oop":(("press","Pressing",("Seltener anlaufen","Ausgewogen","Öfter anlaufen")),
        ("mark","Deckung",("Raum sichern","Enger decken")),
        ("cover","Absicherung",("Position halten","Herausrücken"))),
}
ROLE_MEMBER={"ip":set(k for k,_,_ in SLOT["ip"]),"oop":set(k for k,_,_ in SLOT["oop"])}

def personal_key(phase,slot,player,field):
    return f'person:{phase}:{slot}:{player}:{field}'
def role_key(phase,slot,field):
    return f'instruction:{phase}:{slot}:{field}'

def apply_combo(u,parent,fields,read,write):
    for k,label,opts in fields:
        row=u.frm(parent,u.PANEL);row.pack(fill="x",padx=10,pady=3)
        u.lbl(row,label,8,u.TEAL,bold=True).pack(fill="x")
        box=ttk.Combobox(row,values=(UNSET,*opts),state="readonly",width=24)
        box.set(read(k) or UNSET);box.pack(fill="x")
        def select(_,field=k,pick=box):
            value=pick.get()
            write(field,None if value==UNSET else value)
        box.bind("<<ComboboxSelected>>",select)

def window(d,u,baseline,read,write,save,pitch_background):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO / Mannschaftstaktik")
    w.geometry("960x620");w.minsize(720,520);w.transient(d.r);w.bind("<Escape>",lambda _:w.destroy())
    h=u.frm(w,u.DEEP);h.pack(fill="x",padx=12,pady=10)
    name=u.frm(h,u.DEEP);name.pack(side="left",padx=12,pady=8,fill="x",expand=True)
    u.lbl(name,"Mannschaftstaktik",19,u.FACE,bold=True).pack(fill="x")
    u.lbl(name,"Nur lokaler Entwurf · kein FMF-Export",9,"#cae0c3").pack(fill="x")
    def save_action():
        save();hint.set("Mannschaftsentwurf lokal gespeichert.")
    u.btn(h,"Entwurf speichern",save_action,True).pack(side="right",padx=10)
    bar=u.frm(w);bar.pack(fill="x",padx=12)
    ph="ip";selected=(0,1);buttons={}
    msg=tk.StringVar()
    hint=tk.StringVar(value="Zone wählen. Das Raster wählt eine Anweisungsgruppe, es simuliert keine Spielerwege.")
    u.lbl(w,textvariable=hint,color=u.MUTED,size=9,padx=12,pady=6).pack(side="bottom",fill="x")
    stage=u.frm(w);stage.pack(fill="both",expand=True,padx=12,pady=(5,0))
    stage.columnconfigure(0,weight=1,minsize=280);stage.columnconfigure(1,weight=1,minsize=280);stage.rowconfigure(0,weight=1)
    pitch=tk.Canvas(stage,bg="#204b37",highlightthickness=0,height=260,width=320)
    pitch.grid(row=0,column=0,sticky="nsew",padx=(0,7))
    side=u.frm(stage,u.PANEL);side.grid(row=0,column=1,sticky="nsew")
    def select_phase(p):
        nonlocal ph
        ph=p;show()
    for p,label in (("ip","Mit Ball"),("oop","Ohne Ball")):
        b=u.btn(bar,label,lambda p=p:select_phase(p));b.pack(side="left",padx=(0,4));buttons[p]=b
    u.lbl(bar,textvariable=msg,size=9,color=u.TEAL,padx=8).pack(side="left")
    def draw(_=None):
        ww,hh=pitch.winfo_width(),pitch.winfo_height()
        if ww<10 or hh<10:return
        pitch.delete("all");field=pitch_background(pitch,ww,hh)
        rows=list(reversed(TEAM[ph]))
        for y in range(3):
            for x in range(3):
                x0,y0=field.xy(x/3,y/3)
                x1,y1=field.xy((x+1)/3,(y+1)/3)
                selected_cell=selected==(y,x)
                pitch.create_rectangle(x0,y0,x1,y1,outline="#d6f276" if selected_cell else "#84ae85",
                                       fill="#36684a" if selected_cell else "",width=2 if selected_cell else 1)
                pitch.create_text((x0+x1)/2,(y0+y1)/2,text=("Links","Zentrum","Rechts")[x],
                                  fill="#f7fae8",font=(u.FONT,9,"bold"))
                if x==1:
                    pitch.create_text((x0+x1)/2,(y0+y1)/2+18,text=rows[y],fill="#d2ead5",font=(u.FONT,8))
    def choose(e):
        nonlocal selected
        nx,ny=pitch_ui.fit(pitch.winfo_width(),pitch.winfo_height()).to_norm(e.x,e.y)
        if not (0<=nx<=1 and 0<=ny<=1):return
        x=min(2,int(3*nx));y=min(2,int(3*ny))
        selected=(y,x);show()
    def show():
        for p,b in buttons.items():b.configure(bg=u.ACC if p==ph else u.EDGE,fg=u.DARK if p==ph else u.INK)
        group=list(reversed(TEAM[ph]))[selected[0]]
        msg.set(group+" · "+("Links","Zentrum","Rechts")[selected[1]])
        for ch in side.winfo_children():ch.destroy()
        u.lbl(side,"Mentalität",13,bold=True,padx=10,pady=8).pack(fill="x")
        u.lbl(side,"FM-Ausgangswert: "+(baseline or "nicht ausgelesen"),9,u.MUTED,padx=10).pack(fill="x")
        apply_combo(u,side,[("mentality","Gilt für beide Ballphasen",("Sehr defensiv","Defensiv","Vorsichtig","Ausgewogen",
                         "Positiv","Offensiv","Sehr offensiv"))],lambda _:read("mentality") or baseline,
                    lambda _,v:write("mentality",v if v!=baseline else None))
        u.lbl(side,group,13,bold=True,padx=10,pady=8).pack(fill="x")
        apply_combo(u,side,TEAM[ph][group],lambda k:read(f"team:{ph}:{k}"),
                    lambda k,v:write(f"team:{ph}:{k}",v))
        u.lbl(side,"Die Wahl gilt für die Phase bzw. den Plan, nicht als separater Rollensatz für diese einzelne Zone.",
              9,u.MUTED,padx=10,pady=10,wraplength=275).pack(fill="x")
        draw()
    pitch.bind("<Configure>",draw);pitch.bind("<ButtonRelease-1>",choose);show()
    return w

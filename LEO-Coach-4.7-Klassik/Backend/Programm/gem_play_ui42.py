"""GEM performance chooser and explanation views."""
import tkinter as tk
from tkinter import ttk
from gem_play42 import P,D,C,A

def picker(app):
 from desk import BG,PANEL,INK,MUTED,ACC,frm,lbl,btn
 w=tk.Toplevel(app.r,bg=BG);w.title("LEO · GEM-Leistungsprofile");w.geometry("720x640")
 w.transient(app.r);w.bind("<Escape>",lambda _:w.destroy())
 chosen0,side0,zone0=getattr(app,"gem_play_filter",((),"Egal","Egal"))
 states=dict(chosen0)
 side=tk.StringVar(w,side0);zone=tk.StringVar(w,zone0)
 lbl(w,"GEM · Leistungsprofile",22,bold=True,padx=15,pady=10).pack(fill="x")
 lbl(w,"Muss = alle am selben Spieler. Bonus = zusätzliches Plus.",10,MUTED,padx=15,pady=4).pack(fill="x")
 box=frm(w,PANEL);box.pack(fill="x",padx=15,pady=4)
 for name,v,values in (("Positionsseite",side,("Egal","Links","Rechts","Beidseitig")),
                       ("Halbraum",zone,("Egal","Links","Rechts","Beidseitig"))):
  lbl(box,name,9,INK,padx=6).pack(side="left")
  ttk.Combobox(box,textvariable=v,values=values,state="readonly",width=11).pack(side="left",padx=(0,12))
 tabs=ttk.Notebook(w);tabs.pack(fill="both",expand=True,padx=15,pady=8)
 trees=[]
 for group in (D,C,A):
  frame=frm(tabs,PANEL);tabs.add(frame,text=group)
  tree=ttk.Treeview(frame,columns=("name","state"),show="headings",selectmode="extended")
  tree.heading("name",text="Suchprofil");tree.heading("state",text="Auswahl")
  tree.column("name",width=488);tree.column("state",width=105,stretch=False)
  scroll=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
  tree.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");tree.pack(side="left",fill="both",expand=True)
  def cycle(event,t=tree):
   ident=t.identify_row(event.y)
   if not ident:return
   st={None:"Muss","Muss":"Bonus","Bonus":None}[states.get(ident)]
   if st:states[ident]=st
   else:states.pop(ident,None)
   refresh()
  tree.bind("<Double-1>",cycle)
  for key,p in P.items():
   if p.group==group:tree.insert("","end",iid=key,values=(p.title,""))
  trees.append(tree)
 badge=tk.StringVar(w)
 def refresh():
  for tree in trees:
   for key in tree.get_children():tree.set(key,"state",states.get(key,"—"))
  badge.set("  ·  ".join(P[key].title+" "+st for key,st in states.items()) or "Keine Profile gewählt.")
 def setting(state):
  tree=trees[tabs.index(tabs.select())]
  for ident in tree.selection():
   if state:states[ident]=state
   else:states.pop(ident,None)
  refresh()
 controls=frm(w,PANEL);controls.pack(fill="x",padx=15)
 for caption,state in (("Muss","Muss"),("Bonus","Bonus"),("Abwählen",None)):
  btn(controls,caption,lambda s=state:setting(s)).pack(side="left",padx=(0,8))
 def clear():
  states.clear();side.set("Egal");zone.set("Egal");refresh()
 btn(controls,"Alles zurücksetzen",clear).pack(side="right")
 lbl(w,textvariable=badge,size=9,color=ACC,wraplength=665,padx=15,pady=8).pack(fill="x")
 def submit():
  app.gem_play_filter=(tuple(sorted(states.items())),side.get(),zone.get())
  app.gem_play_show="⚑ Prüfen" if zone.get()!="Egal" else "Treffer"
  app.gem_play_mode.set(app.gem_play_show)
  w.destroy();app.gems()
 btn(w,"Übernehmen und Gems finden",submit,True).pack(anchor="e",padx=15,pady=(0,14))
 refresh()
 return w

def report(parent,name,e,critical=None):
 from desk import BG,PANEL,INK,MUTED,ACC,frm,lbl
 w=tk.Toplevel(parent,bg=BG);w.title("LEO · GEM-Belege · "+name);w.geometry("760x610")
 w.transient(parent);w.bind("<Escape>",lambda _:w.destroy())
 lbl(w,name,23,bold=True,padx=14,pady=10).pack(fill="x")
 badge="Ausgeschlossen durch kritische Grenzen" if e["status"]=="ausgeschlossen" else "Passende Saisonleistung und kritische Grenzen" if e["status"]=="passt" else "? Prüfen"
 lbl(w,f'{badge} · {e["minutes"]} Min. · {e["comp"]}',11,ACC,padx=14,pady=4).pack(fill="x")
 lbl(w,"Vergleich: Positionsgruppe im Save, Ligastärke nicht bereinigt. Leistung ist keine beobachtete Rollenaufgabe.",9,MUTED,padx=14,pady=4,wraplength=700).pack(fill="x")
 side,zone=e["side"],e["zone"]
 if side!="Egal":lbl(w,"Positionsseite: "+side,9,INK,padx=14).pack(fill="x")
 if zone!="Egal":lbl(w,"⚑ Halbraum "+zone+" nicht durch Saisonwerte belegt.",9,ACC,padx=14).pack(fill="x")
 cols=("profile","status","measure","rank")
 body=frm(w,PANEL);body.pack(fill="both",expand=True,padx=14,pady=12)
 t=ttk.Treeview(body,columns=cols,show="tree headings")
 t.heading("#0",text="Suchprofil / Messwert");t.column("#0",width=300)
 for k,c,p in (("profile","Auswahl",65),("status","Befund",75),("measure","Messwert",70),("rank","Perzentil (n)",100)):
  t.heading(k,text=c);t.column(k,width=p,stretch=False)
 scroll=ttk.Scrollbar(body,orient="vertical",command=t.yview);t.configure(yscrollcommand=scroll.set)
 scroll.pack(side="right",fill="y");t.pack(side="left",fill="both",expand=True)
 if critical:
  parentnode=t.insert("","end",text="TEST / "+critical["level"],values=("","Grenzen","",""),open=True)
  for item in critical["checks"]:
   v=item["value"];q=item.get("good")
   t.insert(parentnode,"end",text=item["title"]+" · "+item["label"],values=("Muss" if item["required"] else "Bonus",item["status"],f"{v if v is not None else '-'} / ≥{item['min']}",(f"gut ≥{q}, " if q is not None else "")+str(item.get("basis","TEST"))))
  for warning in critical["warnings"]:t.insert(parentnode,"end",text=warning)
 for title,req,state,samples,reason in e["lines"]:
  node=t.insert("","end",text=title,values=(req,state,"",""),open=True)
  for label,x,r,n in samples:
   t.insert(node,"end",text=label,values=("","",f"{x:.2f}".replace(".",",") if x is not None else "—",f"{r} ({n})" if r is not None else "—"))
  for why in reason:t.insert(node,"end",text="⚑ "+why)
 return w


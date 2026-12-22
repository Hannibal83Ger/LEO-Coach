"""Loss-aware handoff: validated LEO plan and ordered in-game application checklist."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import fm_instruction_catalog as real
import role_panel as roles

PHASE={"ip":"Mit Ball","oop":"Ohne Ball"}
LEVEL={"team":"Mannschaft","slot":"Position / Rolle","personal":"Spieler"}
MENTAL={"Sehr defensiv","Defensiv","Vorsichtig","Ausgewogen","Positiv","Offensiv","Sehr offensiv"}

def prepare(doc,draft):
    out={"schema":"leo.fm27.tactic-handoff.v1","tactic":doc["name"],"club":doc["club"],"date":doc["date"],
         "base_source":doc["source"],"formation":{},"changes":[],"omitted":[],
         "format_notice":"LEO-Übergabedaten, keine importierbare FMF. Keine Änderung wurde in FM angewendet."}
    identity={}
    for ph,slots in doc["phases"].items():
        out["formation"][ph]=[]
        for row in slots:
            k=row["key"];identity[(ph,k)]=row
            out["formation"][ph].append({f:row.get(f) for f in ("slot","pair","pos","player","fm_role")})
    for key,value in draft.items():
        if key=="mentality" and value in MENTAL:
            out["changes"].append({"scope":"mentality","title":"Mentalität","value":value})
            continue
        chunk=key.split(":")
        if chunk[0]=="catalog" and len(chunk)>=4 and chunk[1] in LEVEL and chunk[2] in PHASE:
            level,ph,group=chunk[1],chunk[2],chunk[-1]
            g=next((x for x in real.groups("team" if level=="team" else "player",ph) if x["group"]==group),None)
            option=next((x for x in g["choices"] if x["id"]==value),None) if g else None
            if option:
                change={"scope":level,"phase":ph,"group":group,"option_id":value,"title":g["title"],"value":option["title"]}
                if level!="team":
                    keypieces=chunk[3:-1] if level=="slot" else chunk[3:-2]
                    row=identity.get((ph,":".join(keypieces)))
                    if row is None or level=="personal" and str(row.get("tag"))!=chunk[-2]:
                        out["omitted"].append("Spieler oder Position für "+g["title"]+" nicht mehr eindeutig.");continue
                    change.update({f:row.get(f) for f in ("slot","pair","pos","player")})
                out["changes"].append(change)
                continue
        ph=chunk[0]
        if (row:=identity.get((ph,key))) is not None:
            definition=roles.catalog().get((ph,value))
            if definition:
                out["changes"].append({"scope":"role","phase":ph,"title":"Spielerrolle","role_id":value,
                    "value":roles.label(definition),**{f:row.get(f) for f in ("slot","pair","pos","player")}})
                continue
        out["omitted"].append("Alte Leo-Schnelleinstellung oder unbekannter Wert; nicht als FM-Anweisung übernommen.")
    order={"mentality":0,"role":1,"team":2,"slot":3,"personal":4}
    out["changes"].sort(key=lambda x:(order[x["scope"]],0 if x.get("phase")!="oop" else 1,x.get("slot") or 0))
    return out

def checklist(plan):
    lines=[f'{plan["club"]} · {plan["tactic"]}',"FM → Taktik öffnen. Änderungen unten auf derselben Formation nachstellen.",
           "Der Plan ist kein FMF-Import. Unbestätigte Einstellungen nicht als FM-Iststand lesen.",""]
    for i,c in enumerate(plan["changes"],1):
        ph=PHASE.get(c.get("phase"),"Beide Phasen")
        scope=LEVEL.get(c["scope"],"Mannschaft" if c["scope"]=="mentality" else "Position / Rolle")
        loc=" / ".join(str(x) for x in (c.get("pos"),c.get("player")) if x)
        if c.get("slot") is not None:loc+=f" · Position {c['slot']+1}"
        lines.append(f'{i:02d}. {ph} › {scope}'+(f' › {loc}' if loc else "")+f' › {c["title"]}: {c["value"]}')
    if not plan["changes"]:lines.append("Noch keine konkreten FM-Änderungen im Entwurf.")
    if plan["omitted"]:
        lines += ["",f'{len(plan["omitted"])} nicht eindeutig übertragbare Einträge.']+sorted(set(plan["omitted"]))
    return "\n".join(lines)

def show(d,u,plan):
    w=tk.Toplevel(d.r,bg=u.BG);w.title("LEO · In FM übertragen");w.geometry("780x580")
    w.bind("<Escape>",lambda _:w.destroy())
    h=u.frm(w,u.DEEP);h.pack(fill="x",padx=10,pady=9)
    u.lbl(h,"In FM übertragen",19,u.FACE,bold=True,padx=10,pady=6).pack(fill="x")
    u.lbl(h,"Schritt für Schritt · Rollen vor Anweisungen · kein Eingriff in FM",9,"#cae0c3",padx=10,pady=5).pack(fill="x")
    body=tk.Text(w,wrap="word",bg=u.PANEL,fg=u.INK,borderwidth=0,font=(u.FONT,10),padx=12,pady=9)
    body.pack(fill="both",expand=True,padx=10)
    wording=checklist(plan)
    body.insert("1.0",wording);body.configure(state="disabled")
    actions=u.frm(w);actions.pack(fill="x",padx=10,pady=8)
    def copy():
        w.clipboard_clear();w.clipboard_append(wording);copy_btn.config(text="Liste kopiert")
    def write():
        name=filedialog.asksaveasfilename(parent=w,defaultextension=".json",initialfile="LEO-FM27-Taktik.json",
                                          filetypes=[("LEO-Übergabedatei","*.json")])
        if not name:return
        try:Path(name).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        except OSError:messagebox.showerror("Export fehlgeschlagen","Die Datei konnte nicht geschrieben werden.",parent=w)
    copy_btn=u.btn(actions,"Liste kopieren",copy,True);copy_btn.pack(side="right",padx=3)
    u.btn(actions,"LEO-Plan speichern",write).pack(side="right",padx=3)
    u.lbl(actions,"FMF-Export für diesen Build noch nicht verifiziert.",8,u.MUTED).pack(side="left")

"""Offline LEO LAB. Logical records only; no file offsets or protected payload access."""
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,os,re,sqlite3,sys,time,uuid,zipfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/"vendor")]
DOMAINS=("Positionen","Spielerrollen","Mentalitäten","Mannschaftsanweisungen","Spieleranweisungen","Aktive Taktik","Aufstellung und Ersatzbank")
PHASES=("beide","mb","ob")
STAGES=("A","B","A2")
ABSENT={"nicht_vorhanden":True}
SCHEMA="""
create table if not exists trial(id text primary key, scope text not null, created text not null, parent text, profile text not null);
create table if not exists measurement(trial text not null references trial(id), stage integer not null check(stage between 0 and 2),
  captured text not null, hash text not null, signal text not null, value text not null,
  primary key(trial,stage));
create table if not exists dictionary_batch(id text primary key, created text not null, value text not null, active integer not null);
"""
def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")
def enc(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))
def digest(x):return hashlib.sha256(enc(x).encode("utf-8")).hexdigest()
def db_open(root):
    db=sqlite3.connect(Path(root)/"LEO-Lab.sqlite",timeout=8)
    db.execute("pragma foreign_keys=on")
    db.execute("pragma trusted_schema=off")
    db.executescript(SCHEMA)
    return db
def scope_doc(root):
    from source_plan341 import team_archive_context
    return team_archive_context(root)
def require_profile(p):
    domain=p.get("domain"); phase=p.get("phase"); slot=p.get("slot"); tactic=p.get("tactic")
    if domain not in DOMAINS or phase not in PHASES: raise ValueError("Lernbereich oder Spielphase fehlt.")
    if type(slot) is not int or not -1<=slot<=10 or type(tactic) is not int or not 0<=tactic<=8:
        raise ValueError("Bitte einen gültigen Taktikindex und Slot wählen.")
    return dict(domain=domain,phase=phase,slot=slot,tactic=tactic,control=bool(p.get("control")),
                **{k:str(p.get(k,""))[:160] for k in ("setting","before","after","position")})
def new_trial(db,scope,profile,parent=None):
    ident=uuid.uuid4().hex
    with db:db.execute("insert into trial values(?,?,?,?,?)",(ident,scope,now(),parent,enc(require_profile(profile))))
    return ident
def load_trial(db,tid):
    r=db.execute("select scope,created,parent,profile from trial where id=?",(tid,)).fetchone()
    if not r:raise ValueError("Lernversuch nicht vorhanden.")
    ms=[dict(stage=i,captured=at,digest=h,signal=signal,value=json.loads(v))
        for i,at,h,signal,v in db.execute("select stage,captured,hash,signal,value from measurement where trial=? order by stage",(tid,))]
    return dict(id=tid,scope=r[0],created=r[1],parent=r[2],profile=json.loads(r[3]),measurements=ms)
def choose_tactic(doc,index):
    opts=[t for t in doc["tactics"] if t["identity"]["stored_index"]==index]
    if len(opts)!=1:raise ValueError("Die gewählte gespeicherte Taktik ist nicht eindeutig vorhanden.")
    return opts[0]
def numeric(x,depth=0):
    # Preserve open structured unknown scalars/records; no opaque file data.
    if depth>9:return None
    if type(x) in (int,bool,float) or x is None:return x
    if isinstance(x,list):return [numeric(v,depth+1) for v in x[:200]]
    if isinstance(x,dict):
        return {k:numeric(v,depth+1) for k,v in x.items() if isinstance(k,str)
                and re.fullmatch(r"[a-zA-Z0-9_]{1,60}",k)
                and not ("uid" in k.lower() or any(n in k.lower() for n in ("secret","token","path","password","api_key")))}
    return None
def project(doc,profile):
    from astra_roles.adapter import individual_candidates
    t=choose_tactic(doc,profile["tactic"])
    display=t["display"]; raw=t["native_record"]; source=doc["source"]
    decoded=individual_candidates(t,source,doc["team"])
    derived={(r["mb"],r["phase"]):r for r in decoded["slots"]}
    slots={}
    for pair in display["slots_by_mb_identity"]:
        idx=pair["mb_slot"]; bundle={}
        for phase in ("mb","ob"):
            x=pair[phase]; r=derived.get((idx,phase),{})
            bundle[phase]={"position_mask":x["position_mask_raw"],"role_bits":x["role_raw"],"trail":x["trail_raw"],
                 "physical_slot":x["physical_slot"],"blocks":numeric(x["individual_instruction_units_raw"]),
                 "duty":r.get("duty"),"role_key":r.get("key"),"name_available":bool(x.get("role_upstream_name")),
                 "match_block":r.get("block_ab_0")}
        slots[str(idx)]=bundle
    selection=doc["stored_selection"]
    picks={k:{str(x["slot"]):x.get("player_uid") for x in selection[k]} for k in ("starters","substitutes")}
    parent_mentor=raw.get("unknown",{})
    team={str(x["offset"]):x["value"] for x in display["team_instruction_values_by_offset"]}
    flags=int.from_bytes(bytes(team[str(i)] for i in range(6,17)),"little")
    native={str(i):numeric(v) for i,v in enumerate(raw.get("slots",[]))}
    return dict(build=source.get("build"),reader=source.get("reader"),date=source.get("game_date"),
                team_id=doc["team"]["team_id"],index=profile["tactic"],fields=dict(
                slots=slots,mapping=display["slot_mapping_mb_to_ob"],team_bytes=team,
                mentality_byte=team["2"],team_flags=flags,raw_unknown=numeric(parent_mentor),
                native_slots=native,selection=picks,standards=numeric(t.get("team_standards",{}))))
def origin_for_run(root,scope):
    _,anchor,active=scope_doc(root)
    if scope!=active:raise ValueError("Dieser Lernversuch gehört zu einer anderen Karriere.")
    accepted,_,_=scope_doc(root)
    from shadow_save4 import original,candidates,read_json
    state=read_json(Path(root)/"save-shadows"/"watch.json",{})
    anchor=Path(state.get("active") or original(anchor)).resolve()
    found=candidates(anchor)
    if not found:raise ValueError("Kein erreichbarer, gespeicherter FM-Stand dieser Karriere gefunden.")
    return found[0],accepted
def capture(root,db,tid,stage,*,pause=4,hooks=None):
    from shadow_save4 import mark,stable_copy
    import saved_tactics_snapshot as reader
    t=load_trial(db,tid); done=t["measurements"]
    if type(stage) is not int or stage!=len(done) or not 0<=stage<=2:
        raise ValueError("A, B und A2 müssen nacheinander erfasst werden.")
    source,accepted=origin_for_run(root,t["scope"]) if hooks is None else hooks[0](root,t["scope"])
    stamp=mark(source)
    signal=digest([str(source.resolve()),stamp])
    if done and (signal in {r["signal"] for r in done} or stamp[1]<=done[-1]["value"]["mtime"]):
        raise ValueError("Kein neuer vollständiger FM-Speichervorgang seit der letzten Messung.")
    if pause:time.sleep(pause)
    if mark(source)!=stamp:raise ValueError("FM schreibt noch. Messung bitte nach dem Speichern wiederholen.")
    work=(Path(root)/"LEO-Lab-Arbeit").resolve()
    if work.parent!=Path(root).resolve():raise ValueError("Ungültiger lokaler LAB-Ordner.")
    work.mkdir(exist_ok=True)
    file=work/("lab-"+uuid.uuid4().hex+".fm")
    try:
        # The hash may be identical; unlike the everyday importer, LAB always records a new measurement.
        save_hash=stable_copy(source,file,stamp)
        read=reader.read if hooks is None else hooks[1]
        doc=read(file,accepted["team"]["club_uid"])
        val=project(doc,t["profile"])
        if val["team_id"]!=accepted["team"]["team_id"]:raise ValueError("Falsche Mannschaft in der Lesekopie.")
        if done and (val["build"]!=done[0]["value"]["build"] or val["team_id"]!=done[0]["value"]["team_id"]):
            raise ValueError("Build oder Mannschaft hat sich während des Lernversuchs geändert.")
        val["mtime"]=stamp[1]
        with db:
            db.execute("insert into measurement values(?,?,?,?,?,?)",(tid,stage,now(),save_hash,signal,enc(val)))
    finally:
        if file.is_file():file.unlink()
    return load_trial(db,tid)
def leaves(obj,parts=()):
    if isinstance(obj,dict) and obj:
        for k,v in obj.items():yield from leaves(v,parts+(k,))
    elif isinstance(obj,list) and obj:
        for i,v in enumerate(obj):yield from leaves(v,parts+(str(i),))
    else:yield parts,obj
def relevant(path,p):
    head=path[0]; dom=p["domain"]; ph=p["phase"]; slot=p["slot"]
    if dom=="Mentalitäten":return path in (("mentalität",),("mentality_byte",),("team_bytes","2"))
    if dom=="Mannschaftsanweisungen":return head in ("team_bytes","team_flags","raw_unknown") and path!=("team_bytes","2")
    if dom=="Aufstellung und Ersatzbank":return head=="selection"
    if dom=="Aktive Taktik":return False # no confirmed save field
    if head not in ("slots","mapping","native_slots"):return False
    if head!="slots":return slot<0 and ph=="beide"
    if len(path)<4 or (slot>=0 and path[1]!=str(slot)) or (ph!="beide" and path[2]!=ph):return False
    field=path[3]
    return (field in {"position_mask","physical_slot"} if dom=="Positionen" else
            field in {"role_bits","trail","role_key","duty","blocks","match_block"} if dom=="Spielerrollen" else
            field in {"blocks","match_block"} if dom=="Spieleranweisungen" else False)
def comparison(t):
    m=t["measurements"]; flat=[dict(leaves(x["value"]["fields"])) for x in m]
    if len(flat)<2:return [],[]
    changes=[]; cand=[]; cf=t["profile"]["control"]
    for path in sorted(set().union(*(set(x) for x in flat))):
        a,b=[f.get(path,ABSENT) for f in flat[:2]]
        c=flat[2].get(path,ABSENT) if len(flat)==3 else None
        if a==b and (len(flat)==2 or a==c):continue
        row=dict(path="/".join(path),before=a,after=b,reverted=c,
                 in_focus=relevant(path,t["profile"]),returns_to_a=len(flat)==3 and a==c and a!=b)
        if type(a) is int and type(b) is int and a>=0 and b>=0 and path[0]!="selection":
            row["xor"]=hex(a^b)
        changes.append(row)
        if row["returns_to_a"] and row["in_focus"] and not cf:
            cand.append(dict(row,status="Kandidat",unabhängig_verifiziert=0))
    return changes,cand


def export_field(s):
    # Lab descriptions are free text. Strip likely sensitive data from portable handoff.
    s=str(s)
    if re.search(r"[A-Za-z]:[\\/]|\\\\|(?:file|https?|smb)://|/Users/|/home/|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|(?:api.?key|password|passwort|bearer|token|secret|zugangsdaten)",s,re.I):
        return "[entfernt]"
    if re.search(r"[A-Za-z0-9_-]{32,}",s):return "[entfernt]"
    return s[:160]
def pseudonyms(t):
    ids=set()
    for m in t["measurements"]:
        for side in m["value"]["fields"]["selection"].values():
            ids.update(x for x in side.values() if type(x) is int)
    return {uid:f"P{i+1:02d}" for i,uid in enumerate(sorted(ids))}
def redact_value(t,vals):
    safe=json.loads(enc(vals))
    ids=pseudonyms(t)
    for row in safe["fields"]["selection"].values():
        for k,v in row.items():
            row[k]=ids.get(v) if type(v) is int else None
    safe.pop("mtime",None)
    safe.pop("team_id",None)
    return safe
def redact_changes(t,rows):
    ids=pseudonyms(t);out=json.loads(enc(rows))
    for row in out:
        if row["path"].startswith("selection/"):
            for name in ("before","after","reverted"):
                x=row.get(name)
                if type(x) is int:row[name]=ids.get(x)
    return out
def render(t,diffs,claims,tech=False):
    p=t["profile"];tags=", ".join(STAGES[m["stage"]] for m in t["measurements"]) or "keine"
    lead=[f"LEO LAB · Versuch {t['id']}  |  {p['domain']}  |  {p['phase']} / Slot {p['slot']}",
          f"Taktikspeicherplatz {p['tactic']+1} · {'Kontrolllauf ohne Soll-Änderung' if p['control'] else 'A/B/A2'}",
          f"Einstellung {export_field(p['setting'])}: {export_field(p['before'])} → {export_field(p['after'])}",
          f"Messungen: {tags} · {len(diffs)} logische Unterschiede · {len(claims)} Kandidaten",
          "Eine Rückkehr zu A bestätigt ein Muster, nicht die fachliche Bedeutung. Swing-Felder: separat prüfen."]
    if p["domain"]=="Aktive Taktik":
        lead.append("Aktive Taktik: kein bestätigtes Save-Feld. Lokaler Nutzerhaken ist kein FM-Beleg.")
    if not t["measurements"]:lead.append("Nächster Schritt: Ausgangszustand erfassen.")
    elif len(t["measurements"])<3:lead.append("Nächster Schritt: FM speichern, dann "+STAGES[len(t["measurements"])]+" erfassen.")
    else:lead.append("Nächster Schritt: zweite unabhängige Messung, möglichst mit umgekehrter Änderung oder einem Kontrolllauf.")
    if tech:lead.extend(["Module: Backend/Programm/leo_lab4.py · shadow_save4.py · saved_tactics_snapshot.py",
                          "Referenzspeicher: Backend/Daten/LEO-Lab.sqlite",
                          "Nur zugängliche strukturierte Rohfelder. Keine Dateioffsets, keine Originalspielstände."])
    for row in (claims if not tech else diffs)[:(18 if not tech else 70)]:
        def short(x):
            z=enc(x)
            return z if len(z)<90 else z[:87]+"..."
        lead.append(f"{row['path']}: {short(row['before'])} → {short(row['after'])} → {short(row['reverted'])}"
                    +(" (XOR "+row["xor"]+")" if row.get("xor") else ""))
    return "\n".join(lead)
def candidate_keys(rows):
    for row in rows:
        yield (row["path"],enc(row["before"]),enc(row["after"]))
def status_claims(db,t,rows):
    # Named evidence groups separated by build, phase, starting setting and target setting.
    expected=t["profile"]; checks={k:set() for k in candidate_keys(rows)}
    matches=db.execute("select id from trial where scope=? order by rowid desc limit 200",(t["scope"],)).fetchall()
    for (tid,) in matches:
        other=load_trial(db,tid); m=other["measurements"]
        if len(m)!=3 or any(other["profile"][k]!=expected[k] for k in ("domain","phase","slot","tactic","setting","before","after","control","position")):
            continue
        if not t["measurements"] or m[0]["value"]["build"]!=t["measurements"][0]["value"]["build"]:continue
        fingerprint=tuple(x["digest"] for x in m)
        for k in candidate_keys(comparison(other)[1]):
            if k in checks:checks[k].add(fingerprint)
    out=[]
    for row,k in zip(rows,candidate_keys(rows)):
        n=len(checks[k])
        out.append(dict(row,wiederholungen_mit_eigenem_save_triplet=n,
                        status="Reproduzierbar" if n>=2 else "Kandidat",unabhängig_verifiziert=0))
    return out
def write_archive(db,t,dest):
    """Write the sanitized LAB exchange format to a trusted path or binary stream."""
    d,c=comparison(t); c=status_claims(db,t,c)
    differences=redact_changes(t,d); candidates=redact_changes(t,c)
    p=t["profile"]; m=t["measurements"]
    manifest=dict(schema="leo.lab.exchange.v1",trial_id=t["id"],repeated_from=t["parent"],created=t["created"],stages=[STAGES[x["stage"]] for x in m],
         profile={k:(export_field(v) if isinstance(v,str) else v) for k,v in p.items()})
    with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_DEFLATED) as z:
        def add(name,obj):z.writestr(name,json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2))
        add("manifest.json",manifest)
        for x in m:add(("before.json","after.json","reverted.json")[x["stage"]],redact_value(t,x["value"]))
        add("differences.json",differences);add("candidates.json",candidates)
        add("evidence.json",dict(source="verified offline save copies",
            stages=[dict(stage=STAGES[x["stage"]],captured=x["captured"],build=x["value"]["build"],
            byte_identical_to=[STAGES[y["stage"]] for y in m if y is not x and y["digest"]==x["digest"]]) for x in m],
            independent_confirmation=0))
        z.writestr("report.md",render(t,differences,candidates,tech=True))

def export(db,t,dest):
    path=Path(dest)
    if path.suffix.casefold()!=".zip" or path.exists():raise ValueError("Bitte einen neuen .zip-Dateinamen wählen.")
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".part")
    try:
        with tmp.open("xb") as stream:
            write_archive(db,t,stream)
        os.link(tmp,path)
    finally:
        if tmp.is_file():tmp.unlink()
    return path.name
def dict_entries(path):
    path=Path(path)
    if path.suffix.casefold()!=".json" or path.stat().st_size>256000:
        raise ValueError("Nur Wörterbuch-JSON bis 256 KB.")
    obj=json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj,dict) or obj.get("schema")!="leo.lab.dictionary.v1" or set(obj)!={"schema","entries"}:
        raise ValueError("Wörterbuchversion oder Felder stimmen nicht.")
    rows=obj.get("entries")
    if not isinstance(rows,list) or not 1<=len(rows)<=500:raise ValueError("1 bis 500 Einträge je Import.")
    out=[]
    for r in rows:
        if not isinstance(r,dict) or set(r)-{"build","domain","phase","slot","field","raw","label","claimed_status","proof"}:
            raise ValueError("Unzulässige Wörterbuchfelder.")
        if r.get("domain") not in DOMAINS or r.get("phase") not in PHASES or type(r.get("slot")) is not int or not -1<=r["slot"]<=10:
            raise ValueError("Ungültiger Lernbereich, Phase oder Slot.")
        if not isinstance(r.get("build"),str) or not re.fullmatch(r"27\.\d+\.\d+\+\d{5,12}",r["build"]):
            raise ValueError("Eine eindeutige FM27-Buildnummer ist erforderlich.")
        if not isinstance(r.get("field"),str) or not re.fullmatch(r"[a-zA-Z0-9_/]{1,120}",r["field"]):
            raise ValueError("Ungültiger logischer Feldpfad.")
        raw=r.get("raw")
        if not (type(raw) is int and 0<=raw<2**128 or isinstance(raw,str) and re.fullmatch(r"0x[0-9a-fA-F]{1,32}",raw)):
            raise ValueError("Rohwert muss eine nichtnegative Zahl oder Hexzahl sein.")
        label=r.get("label")
        if not isinstance(label,str) or not re.fullmatch(r"[\w .?()&+,/%\-]{1,90}",label) or export_field(label)!=label:
            raise ValueError("Ungültige Beschriftung.")
        key=dict(build=r["build"],domain=r["domain"],phase=r["phase"],slot=r["slot"],field=r["field"],
                 raw=hex(raw if type(raw) is int else int(raw,16)))
        out.append(dict(key=key,label=label,status="Kandidat",claimed_status=export_field(r.get("claimed_status","")),
                        proof=export_field(r.get("proof",""))))
    return out
def active_dict(db):
    return [r for (j,) in db.execute("select value from dictionary_batch where active=1 order by rowid") for r in json.loads(j)]
def conflicts(rows):
    labels={}
    for r in rows:labels.setdefault(enc(r["key"]),set()).add(r["label"])
    return [dict(key=json.loads(k),labels=sorted(v),status="Widersprüchlich") for k,v in labels.items() if len(v)>1]
def dict_preview(db,path):
    rows=dict_entries(path);cl=conflicts(active_dict(db)+rows)
    return dict(preview_hash=digest(rows),preview_text="\n".join(
        [f"{len(rows)} Vorschläge, {len(cl)} Konflikte. Keine automatische Übernahme in die Taktikanzeige."]+
        [f"{r['key']['field']} {r['key']['raw']} → {r['label']}" for r in rows[:25]]+
        [f"Widerspruch: {r['key']['field']} → {', '.join(r['labels'])}" for r in cl[:18]]))
def overview(db,scope,filter_text=""):
    rs=db.execute("select id,profile from trial where scope=? order by rowid desc limit 100",(scope,)).fetchall()
    lines=[]
    for dom in DOMAINS:
        picks=[load_trial(db,i) for i,p in rs if json.loads(p)["domain"]==dom]
        n=sum(len(t["measurements"])==3 for t in picks)
        lines.append(f"{dom}: {n}/{len(picks)} Versuche mit A/B/A2")
    for tid,profile in rs:
        t=load_trial(db,tid); c,d=comparison(t)
        line=f"{tid[:8]} · {t['profile']['domain']} · {len(t['measurements'])}/3 · {len(d)} Kandidaten"
        if not filter_text or filter_text.casefold() in (line+profile).casefold():lines.append(line)
    drows=active_dict(db);cl=conflicts(drows)
    lines += [f"Wörterbuch: {len(drows)} Vorschläge, {len(cl)} Konflikte. Unbekannte Werte: siehe technische Messliste."]
    for r in cl[:25]:lines.append(f"{r['key']['build']} · {r['key']['field']} {r['key']['raw']} → {', '.join(r['labels'])}")
    return "\n".join(lines)
def run(root,command,arg):
    _,_,scope=scope_doc(root)
    with closing(db_open(root)) as db:
        tid=arg.get("id")
        extra={}
        if command=="new":tid=new_trial(db,scope,arg["profile"])
        if command=="list":return dict(status="ok",overview=overview(db,scope,str(arg.get("filter",""))[:80]))
        if command=="dict_preview":return dict(status="ok",**dict_preview(db,arg["file"]))
        if command=="dict_apply":
            rows=dict_entries(arg["file"])
            if arg.get("preview_hash")!=digest(rows):raise ValueError("Datei hat sich seit der Vorschau geändert.")
            with db:db.execute("insert into dictionary_batch values(?,?,?,1)",(uuid.uuid4().hex,now(),enc(rows)))
            return dict(status="ok",message="Wörterbuchvorschläge gespeichert; die Produktionsrollen bleiben unverändert.",overview=overview(db,scope))
        if command=="dict_undo":
            with db:
                row=db.execute("select id from dictionary_batch where active=1 order by rowid desc limit 1").fetchone()
                if row:db.execute("update dictionary_batch set active=0 where id=?",row)
            return dict(status="ok",message="Letzter Wörterbuchimport zurückgenommen." if row else "Kein Import zum Rückgängigmachen.",overview=overview(db,scope))
        if command=="open":
            hits=[i for (i,) in db.execute("select id from trial where scope=?",(scope,)) if i.startswith(str(tid or ""))]
            if len(hits)!=1 or len(str(tid or ""))<6:raise ValueError("Bitte eine eindeutige Versuch-ID angeben.")
            tid=hits[0]
        if command=="last":
            row=db.execute("select id from trial where scope=? order by rowid desc limit 1",(scope,)).fetchone()
            if not row:return dict(status="ok",overview=overview(db,scope))
            tid=row[0]
        t=load_trial(db,tid)
        if t["scope"]!=scope:raise ValueError("Der Versuch gehört zu einer anderen Karriere.")
        if command=="repeat":
            tid=new_trial(db,scope,t["profile"],t["id"]);t=load_trial(db,tid)
        if command=="capture":
            t=capture(root,db,tid,arg.get("stage"))
        if command=="export":
            label=export(db,t,arg["file"]);extra["message"]="Analysepaket gespeichert: "+label
        diff,cl=comparison(t); cl=status_claims(db,t,cl)
        d=redact_changes(t,diff); c=redact_changes(t,cl)
        unknown=[]
        if t["measurements"]:
            last=t["measurements"][-1]
            for slot,phases in last["value"]["fields"]["slots"].items():
                for ph,x in phases.items():
                    if x["role_key"] is None:unknown.append("Slot "+str(int(slot)+1)+" "+ph.upper()+": Rollenkennung nicht aufgelöst")
                    elif not x.get("name_available"):unknown.append("Slot "+str(int(slot)+1)+" "+ph.upper()+": Rollenname im Reader nicht belegt")
                    if x["position_mask"] in (32,64):unknown.append("Slot "+str(int(slot)+1)+" "+ph.upper()+": Außenposition vorläufig ("+str(x["position_mask"])+")")
        return dict(status="ok",id=t["id"],stage=len(t["measurements"]),profile=t["profile"],
                    report=render(t,d,c),technical=render(t,d,c,True),
                    overview=overview(db,scope)+"\n"+"\n".join(unknown),**extra)
if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(1_000_001)
        if len(raw)>1_000_000:raise ValueError("Zu große LAB-Anfrage.")
        arg=json.loads((raw or b"{}").decode("utf-8-sig"))
        command=sys.argv[2]
        if command not in {"new","last","open","repeat","capture","export","list","dict_preview","dict_apply","dict_undo"}:
            raise ValueError("Unbekannte LAB-Funktion.")
        result=run(Path(sys.argv[1]),command,arg)
    except Exception as e:
        result=dict(status="error",message=str(e)[:250] or type(e).__name__)
    print(json.dumps(result,ensure_ascii=True,allow_nan=False))

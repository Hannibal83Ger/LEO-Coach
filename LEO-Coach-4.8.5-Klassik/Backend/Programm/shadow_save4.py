"""4.0: verified offline shadow copies of a selected FM career. No FM process access."""
from contextlib import closing,contextmanager
from pathlib import Path
import hashlib,json,os,re,sqlite3,sys,time,uuid,warnings

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import save_source as save
import scouting
import saved_tactics_snapshot as tactics
from shadow_retention45 import family, same_family, sort_candidates, prune_completed
BLOCK=2*1024*1024

def locations(root):
    base=(Path(root)/"save-shadows").resolve()
    base.mkdir(exist_ok=True)
    return base,base/"watch.json"

def read_json(p,default=None):
    if not p.is_file():return default
    if p.stat().st_size>256000:raise ValueError("Schattenkopie-Metadaten zu groß.")
    return json.loads(p.read_bytes())

def atomic_json(path,obj):
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".part")
    try:
        with tmp.open("xb") as f:
            f.write(json.dumps(obj,ensure_ascii=False,allow_nan=False).encode("utf-8"))
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.is_file():tmp.unlink()

@contextmanager
def lock(base):
    import msvcrt
    with (base/"worker.lock").open("a+b") as f:
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise BlockingIOError("Ein weiterer Offline-Import läuft.")
        try:yield
        finally:
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def original(p):
    p=Path(p)
    # Only use sidecars that live in the app's managed shadow directory.
    p=p.resolve()
    data=HERE.parent/"Daten"
    # 4.4 copied existing offline indexes; their previously accepted shadow remains
    # read-only in the prior installation. Never accept arbitrary sidecar directories.
    inherited=(HERE.parents[2]/"LEO-Coach-4.2-Woelkchen-Design"/"Backend"/"Daten"/"save-shadows").resolve()
    allowed={(data/"save-shadows").resolve(),inherited}
    if p.parent.parent.resolve() not in allowed:
        # A copied, explicit test-root watch may point at one existing accepted
        # shadow. Read only that file; never switch roots or infer other saves.
        try:
            watch=read_json(data/"save-shadows"/"watch.json",{})
            anchor=Path(watch.get("active",""))
            if not anchor.is_absolute():return p
            key=hashlib.sha256(os.path.normcase(str(anchor.resolve())).encode("utf-8")).hexdigest()[:24]
            entry=watch.get("careers",{}).get(key,{})
            if not entry.get("working") or Path(entry["working"]).resolve()!=p or p.parent.name!=key:return p
            origin=read_json(p.with_suffix(".origin.json"),{})
            if not origin.get("anchor") or Path(origin["anchor"]).resolve()!=anchor.resolve():return p
            return anchor
        except (OSError,ValueError,TypeError,KeyError):return p
    if not re.fullmatch(r"[a-f0-9]{24}",p.parent.name):return p
    entry=read_json(p.with_suffix(".origin.json"),{})
    return Path(entry["anchor"]) if entry.get("anchor") else p

def mark(p):
    if p.is_symlink() or p.suffix.casefold()!=".fm" or not p.is_file():
        raise ValueError("Keine lokal lesbare FM-Spielstanddatei.")
    st=p.stat()
    if st.st_size<1024 or getattr(st,"st_file_attributes",0)&0x1000:
        raise ValueError("Datei ist zu klein oder nur online vorhanden.")
    return list(identity(st))

def identity(st):
    return st.st_size,st.st_mtime_ns,st.st_dev,st.st_ino

def candidates(anchor):
    a=Path(anchor)
    picks=[]
    for p in save.discover([a.parent]):
        if same_family(p,a):
            try:picks.append((mark(p)[1],p))
            except (ValueError,OSError):pass
    return sort_candidates(picks)

def latest_origin(root):
    with closing(scouting.open_db(root)) as db:
        p=save.setting(db,"fm_path")
    if p:
        q=original(p)
        if q.is_file():return str(q)
    from source_plan341 import accepted
    try:return str(original(accepted(root)["source"]["file"]))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):return None

def stable_copy(source,temp,before):
    h=hashlib.sha256();size=0
    with source.open("rb") as f,temp.open("xb") as out:
        if list(identity(os.fstat(f.fileno())))!=before:raise ValueError("FM schreibt noch.")
        while True:
            block=f.read(BLOCK)
            if not block:break
            out.write(block);h.update(block);size+=len(block)
        out.flush();os.fsync(out.fileno())
        if list(identity(os.fstat(f.fileno())))!=before:raise ValueError("FM hat beim Kopieren gespeichert.")
    if size!=before[0] or mark(source)!=before:raise ValueError("FM hat beim Kopieren gespeichert.")
    os.utime(temp,ns=(before[1],before[1]))
    with temp.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=h.hexdigest():
            raise ValueError("Kopie hat eine andere Prüfsumme.")
    return h.hexdigest()

def validate(path):
    sys.path.insert(0,str(HERE/"vendor")) if str(HERE/"vendor") not in sys.path else None
    import fmsave
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with fmsave.open(path) as fm:
            if not str(fm.info.build).startswith("27."):raise ValueError("Dieser Schattenimport unterstützt FM27-PC-Saves.")
            clubs=list(fm.managed_clubs())
            man=sorted([x.club_uid,x.manager_staff_uid] for x in clubs if type(x.club_uid) is int and type(x.manager_staff_uid) is int)
            if not man:raise ValueError("Keine belastbare Karriereidentität im Spielstand gefunden.")
            if not fm.info.game_date:raise ValueError("Kein lesbares Spielstandsdatum.")
            return man,str(fm.info.game_date)


def complete_consumers(root,anchor,managers,final,sid,result):
    """Retryable existing readers: does not publish or prune unless all consumers agree."""
    result.pop("archive_error",None)
    try:
        if len({x[0] for x in managers})!=1:raise ValueError("Verein nicht eindeutig.")
        tactics.accept(root,anchor,managers[0][0],final)
        result["tactics"]="ok"
    except Exception as e:
        result["tactics"]="old_or_missing"
        result["message"]+=" Taktik-Puffer noch nicht übernommen: "+type(e).__name__+"."
    try:
        import analysis_data,post_match_archive
        from source_plan341 import accepted
        current=accepted(root)
        if Path(current["source"]["file"]).resolve()!=Path(final).resolve():raise ValueError("Kein Taktikbezug zum neuen Stand.")
        team=current["team"]["team_id"]
        doc=analysis_data.collect(root,sid,team,final)
        result["archive"]=post_match_archive.import_after_save(root,doc,final,team,uuid.uuid4().hex,
           expected_sig=save.sig(final),reader_version="fmsave:0.20.0",schema_version="studio-analysis:8")
    except Exception as e:result["archive_error"]=type(e).__name__
    result["complete"]=result.get("tactics")=="ok" and isinstance(result.get("archive"),dict) and "archive_error" not in result
    if result.get("complete"):
        try:
            from datawatch49 import refresh
            result["datawatch"]=refresh(root).get("result")
        except Exception as e:result["datawatch"]="unavailable:"+type(e).__name__
    return result

def finish_consumers(root,base,statepath,bucket,anchor,final,state,key,result):
    """Persist partial status before retry; prune only after all consumers commit."""
    entry=state["careers"][key]
    entry["complete"]=bool(result.get("complete"))
    entry["last_completion_error"]=result.get("archive_error") or (None if result.get("tactics")=="ok" else result.get("tactics"))
    atomic_json(statepath,state)
    if not entry["complete"]:
        result["message"]+=" Teilübernahme; nächster Durchlauf versucht die fehlenden Verbraucher erneut."
        return result
    try:
        removed=prune_completed(root,base,bucket,anchor,final,state,result,read_json)
        if removed:
            if entry.get("previous") and not Path(entry["previous"]).is_file():entry["previous"]=None
            atomic_json(statepath,state)
            result["retired_shadow_count"]=len(removed)
            result["retired_shadow_bytes"]=sum(x["bytes"] for x in removed)
            result["message"]+=" Ältere Lesekopien entfernt."
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
        result["message"]+=" Alte Lesekopie bleibt vorsichtshalber erhalten."
    return result

def retry_pending(root,base,statepath,anchor,state,key,prev):
    """Never reimport scouting, and never retry against a different committed revision."""
    from module_sync import committed
    final=Path(prev["working"]).resolve()
    bucket=(base/key).resolve()
    if not final.is_file() or final.parent!=bucket or bucket.parent!=base.resolve():
        return {"state":"rejected","message":"Ausstehende Lesekopie fehlt oder hat falschen Pfad; sichere Neuübernahme erforderlich."}
    current=committed(root)
    if not current or current[0]!=prev.get("src") or Path(current[1]).resolve()!=final:
        return {"state":"rejected","message":"Ausstehende Revision stimmt nicht mit dem Scouting-Puffer überein; keine Bereinigung."}
    result=dict(state="ok",source=prev["src"],working=str(final),day=prev.get("day"),message="Ausstehenden Abschluss der Lesekopie prüfen.")
    complete_consumers(root,anchor,prev["managers"],final,prev["src"],result)
    return finish_consumers(root,base,statepath,bucket,anchor,final,state,key,result)

def run(root,mode="tick",selection=None,progress=lambda _:None,on_rows=None,sink=None):
    """Automatic mode only follows the chosen filename family and confirmed managers."""
    root=Path(root).resolve(strict=True)
    base,statepath=locations(root)
    with lock(base):
        state=read_json(statepath,{"careers":{}})
        anchor=Path(selection or state.get("active") or latest_origin(root) or ".").resolve()
        if anchor.suffix.casefold()!=".fm":
            return {"state":"unconfigured","message":"Spielstand einmal über „Spielstand wechseln“ auswählen."}
        if selection and mode!="choose":raise ValueError("Karrierewechsel erfordert eine Auswahl.")
        key=hashlib.sha256(os.path.normcase(str(anchor)).encode()).hexdigest()[:24]
        prev=state["careers"].get(key,{})
        if sink is None and not selection and prev.get("complete") is False and prev.get("working"):
            return retry_pending(root,base,statepath,anchor,state,key,prev)
        if mode=="choose":source=anchor
        else:
            picks=candidates(anchor)
            if not picks:return {"state":"missing","message":"Kein lokaler Save dieser Karriere verfügbar."}
            source=picks[0]
        if not same_family(source,anchor):raise ValueError("Datei gehört nicht zur ausgewählten Save-Familie.")
        sign=mark(source)
        sigkey=[str(source),sign]
        if not selection and prev.get("observed")==sigkey and prev.get("working") and Path(prev["working"]).is_file():
            try:
                from datawatch49 import active,refresh_if_due
                if active(root) is None:refresh_if_due(root)
            except Exception:pass
            return {"state":"unchanged","working":prev["working"],"day":prev.get("day"),"source":prev.get("src"),"message":"Kein neuer Spielstand; letzter guter Stand bleibt aktiv."}
        if mode=="tick":
            seen=state.get("observe")
            now=time.time()
            if not seen or seen.get("file")!=sigkey or now-float(seen.get("time",0))<0:
                state["observe"]={"file":sigkey,"time":now}
                atomic_json(statepath,state)
                return {"state":"waiting","message":"Warte auf einen stabilen Spielstand."}
            if now-float(seen["time"])<4:
                return {"state":"waiting","message":"FM könnte noch schreiben."}
            if prev.get("rejected")==sigkey:
                return {"state":"rejected","message":"Dieser Stand war nicht lesbar; letzter guter Stand bleibt aktiv."}
        else:
            progress("Warte auf stabile Größe und Änderungszeit")
            time.sleep(4)
            if mark(source)!=sign:raise ValueError("Der Spielstand ändert sich noch. Bitte nach dem Speichern erneut versuchen.")
        bucket=base/key;bucket.mkdir(exist_ok=True)
        if bucket.resolve().parent!=base:raise ValueError("Ungültiger Schattenkopie-Ordner.")
        temp=bucket/("checking-"+uuid.uuid4().hex+".fm")
        try:
            progress("Spielstand als Lesekopie sichern und prüfen")
            digest=stable_copy(source,temp,sign)
            if mode!="choose" and digest in {prev.get("digest"),*prev.get("seen_digests",[])} and prev.get("working") and Path(prev["working"]).is_file():
                prev["observed"]=sigkey;state["observe"]=None;atomic_json(statepath,state)
                return {"state":"duplicate","working":prev["working"],"day":prev.get("day"),"source":prev.get("src"),"message":"Inhaltsgleich mit der vorhandenen Kopie; kein doppelter Import."}
            managers,day=validate(temp)
            if prev.get("managers") and prev["managers"]!=managers:
                raise ValueError("Manager/Verein weicht ab. Bitte die andere Karriere in FM unter einem eigenen Namen speichern und dann auswählen.")
            if not prev and not selection:
                from source_plan341 import accepted
                try:old=accepted(root)
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):old=None
                if old and original(old["source"]["file"])==anchor and old["team"]["club_uid"] not in [x[0] for x in managers]:
                    raise ValueError("Verein stimmt nicht mit dem bestätigten Puffer überein.")
                if source!=anchor and old and day<old["source"]["game_date"]:
                    raise ValueError("Dieser Rotationsstand ist im Spiel älter als der aktive Stand.")
            if mode!="choose" and prev.get("day") and day<prev["day"]:
                raise ValueError("Dieser Rotationsstand ist im Spiel älter als der aktive Stand.")
            final=bucket/(digest[:24]+"-"+str(sign[1])+".fm")
            meta=final.with_suffix(".origin.json")
            if final.exists():
                with final.open("rb") as f:known=hashlib.file_digest(f,"sha256").hexdigest()
                if known!=digest:raise ValueError("Vorhandene Lesekopie stimmt nicht überein.")
            else:os.replace(temp,final)
            atomic_json(meta,dict(anchor=str(anchor),source=str(source),digest=digest,stamp=sign,game_date=day))
            # Existing scouting transaction publishes its active revision only after successful validation.
            put=sink or save.import_save
            sid=put(root,final,progress,on_rows=on_rows)
            if not isinstance(sid,str) or not sid.startswith("fm27:"):raise ValueError("Der Import hat keine gültige Revision geliefert.")
            prev_input=prev.get("working")
            state["active"]=str(anchor)
            state["careers"][key]=dict(observed=sigkey,working=str(final),digest=digest,day=day,
                                      managers=managers,src=sid,previous=prev_input,complete=False,
                                      seen_digests=list(dict.fromkeys([*prev.get("seen_digests",[]),prev.get("digest"),digest]))[-64:])
            state["observe"]=None
            atomic_json(statepath,state)
            result=dict(state="ok",source=sid,working=str(final),day=day,message="Geprüfte Lesekopie übernommen.")
            if sink is None:
                complete_consumers(root,anchor,managers,final,sid,result)
                return finish_consumers(root,base,statepath,bucket,anchor,final,state,key,result)
            return result
        except Exception as e:
            if mode=="tick" and prev:
                prev["rejected"]=sigkey
                atomic_json(statepath,state)
            return {"state":"rejected","message":str(e)[:230]}
        finally:
            if temp.is_file():temp.unlink()

if __name__=="__main__":
    try:out=run(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else "tick",sys.argv[3] if len(sys.argv)>3 else None)
    except BlockingIOError as e:out={"state":"busy","message":str(e)}
    except (ValueError,OSError,TypeError,sqlite3.Error,KeyError,RuntimeError) as e:out={"state":"rejected","message":str(e)[:230]}
    print(json.dumps(out,ensure_ascii=True,allow_nan=False))

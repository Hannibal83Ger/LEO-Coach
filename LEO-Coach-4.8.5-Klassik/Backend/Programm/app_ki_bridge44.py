"""LEO app adapter, test and integration copy only: read-only loopback."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from contextlib import ExitStack

PG = Path(__file__).resolve().parent
sys.path.insert(0, str(PG))
import training44
from local_api import API

FOCUS = {"Kader ausbalancieren":"balance","Taktisches Zusammenspiel":"tactics","Spielerentwicklung":"development","Belastung reduzieren":"load"}

def run(root, mode, raw):
    req = training44.strict_json(raw)
    if set(req)!={"team","fixtures","recovery","focus"}:
        raise ValueError("Invalid training request")
    training44.guards(req["fixtures"], req["recovery"])
    if req["team"] != "Erste":
        raise ValueError("Standalone pilot only supports first team")
    from source_plan341 import accepted
    from manual_tactics import snapshot_id
    before=accepted(root)
    date=dt.date.fromisoformat(before["source"]["game_date"])
    monday=date+dt.timedelta(days=(-date.weekday())%7)
    spec=None
    if mode=="model" and req["focus"] != "Belastung reduzieren":
        try: spec=training44.config(root)
        except (ValueError,OSError): pass
    module=Path(__file__).resolve().parents[3] / "Leo_KI_Modul"
    pack=module/"dist"/"Leo_KI_Modul.pyz"
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    with ExitStack() as stack:
        if mode=="model" and spec is None and req["focus"] != "Belastung reduzieren":
            sys.path.insert(0,str(module))
            from local_model_host import local_runtime
            spec=stack.enter_context(local_runtime(module))
        directory=stack.enter_context(tempfile.TemporaryDirectory(prefix="leo-ki-app-"))
        lease=Path(directory)/"read-only.json"
        api=API(root,port=0,discovery_file=lease,enable_lab_write=False)
        try:
            cmd=[sys.executable,"-B",str(pack),"--discovery",str(lease),"--week",monday.isoformat(),"--focus",FOCUS[req["focus"]],
                 "--marked-only","--json","--match",*[str(i+1) for i,x in enumerate(req["fixtures"]) if x]]
            if req["recovery"]: cmd.append("--prior-sunday-match")
            if spec: cmd.extend(("--model-port",str(spec[0]),"--model-name",spec[1]))
            p=subprocess.run(cmd,capture_output=True,check=True,timeout=46,creationflags=flags)
            result=training44.strict_json(p.stdout)
        finally: api.close()
    if result["revision"]!=snapshot_id(before) or snapshot_id(accepted(root))!=result["revision"]:
        raise ValueError("Revision changed")
    if mode=="model" and spec is None and req["focus"]!="Belastung reduzieren":
        result["model_error"]="Kein lokales Modell konfiguriert. Regelbasierte Vorschau angezeigt."
    return result

def main():
    root=Path(sys.argv[1])
    raw=sys.stdin.buffer.read(16385)
    try:
        try: result=run(root,sys.argv[2],raw)
        except (OSError,ValueError,TypeError,KeyError,ImportError,subprocess.SubprocessError):
            req=training44.strict_json(raw)
            from source_plan341 import accepted
            from manual_tactics import snapshot_id
            doc=accepted(root)
            c=training44.build_context(root,req["team"],doc=doc)
            packet=training44.request_packet(c,req["fixtures"],req["recovery"],req["focus"])
            result=training44.validate(training44.fallback(packet),packet,"evidence_rules")
            result["revision"]=snapshot_id(doc)
            if snapshot_id(accepted(root))!=result["revision"]: raise ValueError("Revision changed")
            if sys.argv[2]=="model": result["model_error"]="Separates KI-Modul nicht verfuegbar. Regelbasierte Vorschau angezeigt."
        print(json.dumps(result,ensure_ascii=True,allow_nan=False))
        return 0
    except (ValueError,OSError,KeyError,TypeError):
        print('{"error":"Kein belastbarer Trainingsentwurf."}')
        return 2

if __name__=="__main__": raise SystemExit(main())

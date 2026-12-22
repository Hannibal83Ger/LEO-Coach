from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PG=Path(__file__).resolve().parent
sys.path.insert(0,str(PG))
import training44
from local_api import API

def main():
    data=Path(sys.argv[1])
    if sys.argv[2]!="scout":return 2
    req=training44.strict_json(sys.stdin.buffer.read(2048))
    if type(req) is not dict or set(req)!={"model","position","ceiling","age","query"} or type(req["model"]) is not bool:
        return 2
    from source_plan341 import accepted
    from manual_tactics import snapshot_id
    before=snapshot_id(accepted(data))
    module=PG.parents[2]/"Leo_KI_Modul"
    artifact=module/"dist-phase3"/"Leo_KI_Modul.pyz"
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    with ExitStack() as stack:
        spec=None
        if req["model"]:
            try: spec=training44.config(data)
            except (ValueError,OSError):
                sys.path.insert(0,str(module))
                from local_model_host import local_runtime
                spec=stack.enter_context(local_runtime(module))
        lease=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="leo-ki-scout-")))/"read-only.json"
        api=API(data,port=0,discovery_file=lease,enable_lab_write=False)
        stack.callback(api.close)
        cmd=[sys.executable,"-B",str(artifact),"scout","--discovery",str(lease),"--position",req["position"],
             "--market-ceiling",str(req["ceiling"]),"--max-age",str(req["age"]),"--query="+req["query"]]
        if spec: cmd.extend(("--model-port",str(spec[0]),"--model-name",spec[1]))
        proc=subprocess.run(cmd,capture_output=True,check=True,timeout=44,creationflags=flags)
        packet=training44.strict_json(proc.stdout)
        if packet.get("revision")!=before or snapshot_id(accepted(data))!=before:return 2
        if req["model"] and spec is None:
            packet["model_error"]="Kein lokales Modell bereit. Regelbasierter Einkaufskritiker angezeigt."
        print(json.dumps(packet,ensure_ascii=True,allow_nan=False))
        return 0
if __name__=="__main__":
    try: raise SystemExit(main())
    except (ValueError,TypeError,OSError,KeyError,ImportError,subprocess.SubprocessError): raise SystemExit(2)

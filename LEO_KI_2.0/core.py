from pathlib import Path
import contextlib, http.client, json, os, re, socket, subprocess, sys, tempfile, time, uuid
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
PG=Path(os.environ.get("LEO_KI_API_BACKEND",str(BASE/"LEO-Coach-4.7-Klassik"/"Backend"/"Programm")))
OLD=BASE/"Leo_KI_Modul"
SYSTEM=BASE/"System"
SYSTEM_RUNTIME=SYSTEM/"Runtime"
sys.path.insert(0,str(PG))
from leo_dev_client import DeveloperAPIClient
from leo_dev_mcp import TOOLS as CATALOG, _inputs
from leo_dev_server import probe
FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)
def dumps(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"),default=str)
@contextlib.contextmanager
def data_source():
    with tempfile.TemporaryDirectory(prefix="leo2-api-",dir=ROOT) as folder:
        lease=Path(folder)/"read.json"
        p=subprocess.Popen([sys.executable,"-B",str(PG/"leo_dev_server.py"),"serve","--read-only","--port","0","--discovery",str(lease),"--stdin-stop"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)
        try:
            for _ in range(100):
                try:
                    probe(lease)
                    break
                except (OSError,ValueError,TypeError,KeyError):
                    if p.poll() is not None: raise RuntimeError("LEO-Datenservice beendet.")
                    time.sleep(.15)
            else: raise RuntimeError("LEO-Datenservice nicht erreichbar.")
            client=DeveloperAPIClient(lease,timeout=90)
            if client.request("GET","/capabilities").get("scopes")!=["READ"]: raise RuntimeError("Nur READ erlaubt.")
            yield client
        finally:
            p.stdin.close()
            try:p.wait(timeout=8)
            except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)
def request(port,path,body=None,token=None,timeout=120):
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        headers={"Content-Type":"application/json"}
        if token: headers["Authorization"]="Bearer "+token
        c.request("POST" if body is not None else "GET",path,body=None if body is None else dumps(body).encode("utf-8"),headers=headers)
        r=c.getresponse()
        raw=r.read(8*1024*1024+1)
        if r.status!=200: raise RuntimeError(f"Modell HTTP {r.status}: "+raw[:400].decode(errors="replace"))
        if len(raw)>8*1024*1024: raise RuntimeError("Antwort zu gross.")
        return json.loads(raw)
    finally:c.close()
@contextlib.contextmanager
def model_source(deep=False,model=None,context=None,allow_partial=False):
    server=SYSTEM_RUNTIME/"Llama-Vulkan"/"llama-server.exe"
    weights=Path(model) if model else SYSTEM_RUNTIME/"Modelle"/"KI-1"/"Qwen3.5-4B-Q4_K_M.gguf"
    if not weights.is_file() or weights.suffix.lower()!=".gguf": raise RuntimeError("GGUF fehlt.")
    gpu=False; gpu_layers=99
    try:
        rows=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.free,utilization.gpu","--format=csv,noheader,nounits"],creationflags=FLAGS,timeout=3).decode().strip().splitlines()
        name,free,util=rows[0].rsplit(",",2)
        devices=subprocess.run([str(server),"--list-devices"],capture_output=True,timeout=4,creationflags=FLAGS)
        gpu="RTX 3080" in name and int(util)<=45 and int(free)*1048576>=weights.stat().st_size+3*1024**3 and b"Vulkan0: NVIDIA GeForce RTX 3080" in devices.stdout+devices.stderr
        if not gpu and allow_partial and "RTX 3080" in name and int(util)<=20 and int(free)>=8500 and b"Vulkan0: NVIDIA GeForce RTX 3080" in devices.stdout+devices.stderr:
            gpu=True;gpu_layers=30
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):pass
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    key=uuid.uuid4().hex
    ctx=context or (16384 if gpu else 8192)
    args=[str(server),"-m",str(weights),"--host","127.0.0.1","--port",str(port),"--alias","leo2","--api-key",key,"--ctx-size",str(ctx),"--parallel","1","--jinja","--reasoning","on" if deep else "off","--reasoning-format","deepseek","--reasoning-budget","2048","--no-webui","--device","Vulkan0" if gpu else "none","--n-gpu-layers",str(gpu_layers) if gpu else "0","--threads","5","--threads-batch","5"]
    p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS|getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0))
    try:
        for _ in range(150):
            try:
                if request(port,"/health",token=key,timeout=.5).get("status")=="ok":break
            except (OSError,RuntimeError,ValueError,http.client.HTTPException):pass
            if p.poll() is not None:raise RuntimeError("Modellstart fehlgeschlagen.")
            time.sleep(.2)
        else:raise RuntimeError("Modellstart Zeitlimit.")
        yield port,key,ctx,("RTX 3080" if gpu_layers==99 else "RTX 3080 + CPU (30 layers)") if gpu else "CPU"
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.wait()
def call(client,name,args):
    if name not in CATALOG:raise ValueError("Unbekanntes Werkzeug")
    route,query=_inputs(CATALOG[name],args)
    return client.request("GET",route,query=query)
def probe_shapes():
    with data_source() as c:
        for name,args in [("leo_status",{}),("leo_tactics",{}),("leo_lineup",{}),("leo_archive_matches",{"limit":5}),("leo_defensive_review",{"limit":5}),("leo_training_context",{}),("leo_club_dashboard",{}),("leo_scouting_players",{"q":""}),("leo_squad_atmosphere",{"limit":5}),("leo_coverage",{}),("leo_archive_status",{})]:
            try:
                d=call(c,name,args); print(name,len(dumps(d)),dumps(d)[:1800])
            except Exception as e: print(name,type(e).__name__,str(e))
if __name__=="__main__":probe_shapes()

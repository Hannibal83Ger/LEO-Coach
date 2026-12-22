"""Own only the private loopback inference process for a single UI request."""
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import socket
import subprocess
import time

FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)
NAME="leo-qwen4b"

def suitable_gpu():
    try:
        p = subprocess.run(["nvidia-smi","--query-gpu=name,memory.free,utilization.gpu","--format=csv,noheader,nounits"],
                           timeout=3,capture_output=True,check=True,creationflags=FLAGS)
        rows=p.stdout.decode(errors="replace").strip().splitlines()
        name, free, util = rows[0].rsplit(",",2)
        return len(rows)==1 and "RTX 3080" in name and int(free)>=6500 and int(util)<=45
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):
        return False

@contextmanager
def local_runtime(root):
    root=Path(root)
    server=root/"runtime-b13579-vulkan"/"llama-server.exe"
    weights=root/"models"/"Qwen3.5-4B-Q4_K_M.gguf"
    try:
        files_ready=server.is_file() and weights.stat().st_size==3032091584
    except OSError:
        files_ready=False
    if not files_ready:
        yield None
        return
    gpu=suitable_gpu()
    if gpu:
        # Vulkan indexes can shift; use the GPU only when actually enumerated as Vulkan0.
        try:
            enumeration=subprocess.run([str(server),"--list-devices"],timeout=4,capture_output=True,check=True,creationflags=FLAGS)
            gpu=b"Vulkan0: NVIDIA GeForce RTX 3080" in enumeration.stdout+enumeration.stderr
        except (OSError,subprocess.SubprocessError):
            gpu=False
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        args=[str(server),"-m",str(weights),"--host","127.0.0.1","--port",str(port),"--alias",NAME,
              "--ctx-size","6144","--parallel","1","--device","Vulkan0" if gpu else "none","--n-gpu-layers","99" if gpu else "0",
              "--reasoning","off","--no-webui","--threads","5","--threads-batch","5"]
        p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           creationflags=FLAGS|getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0))
    except OSError:
        yield None
        return
    try:
        alive=False
        deadline=time.monotonic()+14
        while p.poll() is None and time.monotonic()<deadline:
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=.55)
            try:
                conn.request("GET","/health")
                response=conn.getresponse()
                alive=response.status==200 and json.loads(response.read(4096)).get("status")=="ok" and p.poll() is None
            except (OSError,ValueError,AttributeError,http.client.HTTPException):
                pass
            finally:
                conn.close()
            if alive: break
            time.sleep(.2)
        yield (port,NAME) if alive else None
    finally:
        if p.poll() is None:
            p.terminate()
            try: p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


"""Local Astra MCP handshake. Never emits credentials, data responses, or paths."""
import json
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from leo_dev_server import default_discovery

def probe():
    lease=default_discovery().with_name("LEO-Astra-READ.json")
    out=dict(handshake=False,data=False,tools=0)
    for _ in range(12):
        if lease.is_file():break
        time.sleep(.20)
    if not lease.is_file():return out
    def req(n,m,params=None):
        d=dict(jsonrpc="2.0",id=n,method=m)
        d["params"]=params or {}
        return json.dumps(d).encode()+b"\n"
    try:
        rpc=req(1,"initialize",{"protocolVersion":"2025-11-25"})+req(2,"tools/list")+req(3,"tools/call",{"name":"leo_health","arguments":{}})+req(4,"tools/call",{"name":"leo_lineup","arguments":{}})
        reply=subprocess.run([sys.executable,"-B",str(Path(__file__).with_name("leo_dev_mcp.py")),"--astra","--discovery",str(lease)],
              input=rpc,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        a,b,c,d=[json.loads(line) for line in reply.stdout.splitlines()]
        tools=b["result"]["tools"]
        clean=all(t.get("annotations",{}).get("readOnlyHint") is True for t in tools)
        h=c.get("result",{})
        out["handshake"]=bool(a.get("result") and clean and tools and h and not h.get("isError"))
        out["tools"]=len(tools) if out["handshake"] else 0
        data=d.get("result",{})
        if out["handshake"] and data and not data.get("isError"):
            payload=json.loads(data["content"][0]["text"])
            out["data"]=payload.get("state")=="available" and bool(payload.get("selection",{}).get("starters"))
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:out["error_type"]=type(exc).__name__
    return out

if __name__=="__main__":print(json.dumps(probe()))

"""Reproducibly vendor only existing LEO boundaries; never write into 4.4."""
import ast
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "LEO-Coach-4.4-Woelkchen-Design" / "Backend" / "Programm"

def extract(source_name, target_name, wanted, imports, update=lambda s: s):
    source = OLD / source_name
    raw = source.read_bytes()
    code = raw.decode("utf-8-sig")
    parts = {}
    for node in ast.parse(code).body:
        if isinstance(node, ast.FunctionDef):
            parts[node.name] = ast.get_source_segment(code, node)
        elif isinstance(node, ast.ClassDef):
            parts[node.name] = ast.get_source_segment(code, node)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            parts[node.targets[0].id] = ast.get_source_segment(code, node)
    text = "# Reused from LEO Coach 4.4: " + source_name + "\n# Source SHA-256: " + hashlib.sha256(raw).hexdigest() + "\n\n"
    text += imports + "\n\n" + update("\n\n\n".join(parts[name] for name in wanted)) + "\n"
    with (HERE / target_name).open("x", encoding="utf-8") as out:
        out.write(text)

if __name__ == "__main__":
    extract("training44.py", "training_rules44.py",
            ("METRICS", "QUALITY", "SESSIONS", "guards", "_session_choices", "request_packet", "_unique_pairs",
             "strict_json", "validate", "fallback", "model_request"),
            "import json\nimport http.client",
            lambda t: t.replace('def model_request(packet,port,name):','def model_request(packet,port,name,brief_override=None,token_limit=1600,response_format=None):').replace('    body=dict(model=name,stream=False,temperature=0,messages=','    brief=brief_override or brief\n    body=dict(model=name,stream=False,temperature=0,max_tokens=token_limit,messages=').replace('response_format={"type":"json_object"})','response_format=response_format or {"type":"json_object"})'))
    extract("leo_dev_client.py", "leo_read44.py", ("PREFIX", "LIMIT", "DeveloperAPIError", "_endpoint", "DeveloperAPIClient"),
            "import http.client\nimport json\nfrom pathlib import Path\nimport re\nfrom urllib.parse import urlencode, urlsplit",
            lambda t: t.replace("Path(discovery) if discovery is not None else default_discovery()", "Path(discovery)")
                       .replace('if method not in {"GET", "POST"}:', 'if method != "GET":')
                       .replace('Only GET and POST are supported.', 'Read-only adapter: GET required.'))

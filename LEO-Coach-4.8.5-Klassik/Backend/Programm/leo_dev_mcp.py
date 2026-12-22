"""Read-only, local stdio MCP bridge for LEO Coach Developer API."""
import argparse
import json
from pathlib import Path
import sys

from dataclasses import dataclass
import re
from leo_dev_client import DeveloperAPIClient, DeveloperAPIError, READ_ROUTES

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

@dataclass(frozen=True)
class Tool:
    route: str
    description: str
    props: dict
    required: tuple = ()
    query: tuple = ()

def i(lo,hi): return {"type":"integer","minimum":lo,"maximum":hi}
def s(n): return {"type":"string","maxLength":n}
def e(*opts): return {"type":"string","enum":list(opts)}
PAGE = {"offset":i(0,500000),"limit":i(1,100)}
ID = i(1,9999999999999999)
UID = i(1,4294967294)
TACTIC = i(0,999999)
SIDE = e("own","other")
DESCRIPTIONS = {
    "status": "Read the local LEO service status.",
    "version": "Read the LEO and Developer API versions.",
    "health": "Read process health only; does not prove that data or AI is connected.",
    "modules": "List LEO modules and their offline availability.",
    "capabilities": "Read access scopes and supported data sources.",
    "reader": "Read the existing offline reader metadata, not live game memory.",
    "coverage": "Read observed source and field coverage; distinguish missing from zero.",
    "tactics": "Read stored tactical records with both phases from the accepted save.",
    "lineup": "Read the saved team selection and substitutes.",
    "roles": "Read verified and unknown role mappings.",
    "lab-status": "Read LAB status without write access.",
    "lab-experiments": "List bounded LAB experiment metadata without write access.",
}
TOOLS = {"leo_"+name.replace("-","_"):Tool(READ_ROUTES[name],desc,{})
         for name,desc in DESCRIPTIONS.items()}

def register(name, route, desc, props=None, required=(), query=()):
    TOOLS["leo_"+name] = Tool(route,desc,props or {},required,query)

register("club_dashboard","/club/dashboard","Read the accepted-career club and finance catalogue.")
register("career_snapshots","/career/snapshots","Read dated snapshot history for the selected career.")
register("mystic_status","/mystic/status","Read completed match archive summaries and coverage.")
register("database_status","/database/status","Read known offline store readability and schema versions; not filesystem paths.")
register("diagnostics","/diagnostics","Read the offline API diagnostic summary without credentials, raw files or live state.")
register("archive_status","/archive/status","Read the active career archive and branch inventory.")
register("archive_matches","/archive/matches","List completed matches on a scoped career branch (newest first).",
         {**PAGE,"branch":i(1,10**15)},query=("branch","offset","limit"))
register("archive_match","/archive/matches/{match_id}","Read the archive revisions for a match returned by leo_archive_matches.",
         {"match_id":ID},("match_id",))
register("match_reports","/archive/matches/{match_id}/{kind}","Read verified summary, team, or player reports for one match.",
         {"match_id":ID,"kind":e("summary","teams","players"),**PAGE},("match_id","kind"),("offset","limit"))
register("match_events","/archive/matches/{match_id}/{kind}","Read recorded match events. Path category is inventory only.",
         {"match_id":ID,"kind":e("passes","shots","actions","crosses","paths"),"side":SIDE,**PAGE},
         ("match_id","kind"),("side","offset","limit"))
register("match_evidence","/archive/matches/{match_id}/evidence",
         "Read coverage, normalized events, proven pass chains, goal contexts or explicit losses for one archived match. No blame or causal inference.",
         {"match_id":ID,"side":SIDE,"kind":e("coverage","events","sequences","goals","losses"),**PAGE},
         ("match_id",),("side","kind","offset","limit"))
register("defensive_review","/defensive/review",
         "Read evidence-informed defense review over recent archived matches, gaps and hypotheses.",
         {"limit":i(1,5)},query=("limit",))
register("scouting_status","/scouting","Read availability and coverage of the scoped scouting index.")
register("scouting_players","/scouting/players","Search the active index, not the live game or an AI ranking.",
         {"page":i(0,5000),"q":s(128),"pos":s(64),"sort":e("pa","ca","age","price","name","club","pos")},
         query=("page","q","pos","sort"))
register("scouting_player","/scouting/players/{row_id}","Read a source-local scouting row by ID, including known attributes.",
         {"row_id":ID},("row_id",))
register("player_dossier","/players/{uid}/dossier","Read an exact dated dossier by native player UID, not scouting row number.",
         {"uid":UID},("uid",))
register("gem_status","/gem/status","Read GEM input coverage; no UI ranking or new inference.")
register("tactic","/tactics/{tactic_id}","Read a tactical record by stored index from leo_tactics.",
         {"tactic_id":TACTIC},("tactic_id",))
register("tactic_section","/tactics/{tactic_id}/{section}",
         "Read the requested tactic phase, roles, instructions, uncertain mappings or synergy evidence.",
         {"tactic_id":TACTIC,"section":e("formation","in-possession","out-of-possession","roles","instructions",
          "player-instructions","unknown","synergy")},("tactic_id","section"))
register("roles_review","/roles/{section}","Read the dictionary, unknowns, conflicts, evidence or role coverage.",
         {"section":e("dictionary","unknown","conflicts","evidence","coverage")},("section",))
register("training","/training","Read calendar cache or locally saved training drafts/templates.",
         {"kind":e("saved","draft","templates","native_drafts"),**PAGE},query=("kind","offset","limit"))
register("training_sessions","/training/sessions","Read the installed FM27 training session catalogue.")
register("training_context","/training/context","Read locally prepared training evidence and data gaps; never invokes a model.")
register("standards","/standards","Read recorded set-piece routines or local workshop drafts; no writeback.",
         {"kind":e("saved","drafts"),**PAGE},query=("kind","offset","limit"))
register("penalties","/standards/penalties","Read scoped saved penalty attributes and local draft, never active FM instructions.",
         PAGE,query=("offset","limit"))
register("squad_atmosphere","/squad/atmosphere","Read dated selected-squad morale, minutes and contractual status. Not verified cohesion or complaints.",
         PAGE,query=("offset","limit"))

def _inputs(tool, args):
    if (not isinstance(args,dict) or set(args)-set(tool.props)
        or any(k not in args for k in tool.required)):
        raise RPCError(-32602, "Missing or unexpected tool arguments")
    for k,data in args.items():
        spec=tool.props[k]
        if spec["type"]=="integer":
            if type(data) is not int or not spec["minimum"]<=data<=spec["maximum"]:
                raise RPCError(-32602, "Invalid integer argument")
        elif (not isinstance(data,str) or len(data)>spec.get("maxLength",128)
              or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in data)
              or ("enum" in spec and data not in spec["enum"])):
            raise RPCError(-32602, "Invalid text argument")
    path=tool.route.format(**{k:args[k] for k in tool.required})
    q={k:args[k] for k in tool.query if k in args}
    if "side" in q and args.get("kind")=="paths":
        raise RPCError(-32602, "The paths inventory has no side option")
    return path,q


class RPCError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def _dispatch(client, method, params):
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            raise RPCError(-32602, "Missing protocolVersion")
        return {
            "protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
            "serverInfo": {"name": "leo-coach-developer", "version": "1.1.0"},
            "capabilities": {"tools": {"listChanged": False}},
            "instructions": "Local LEO Coach evidence only; tools are read-only and cannot change saves, transfer data automatically or invoke a model.",
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [
            {
                "name": name, "description": tool.description,
                "inputSchema": {"type": "object", "properties": tool.props, "required": list(tool.required), "additionalProperties": False},
                "annotations": {"readOnlyHint": True, "openWorldHint": False},
            }
            for name, tool in TOOLS.items()
        ]}
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or name not in TOOLS:
            raise RPCError(-32602, "Unknown tool or invalid tool arguments")
        route, query = _inputs(TOOLS[name], arguments)
        try:
            result = client.request("GET", route, query=query) if query else client.request("GET", route)
        except DeveloperAPIError as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=True)}]}
    raise RPCError(-32601, "Method not found")


def respond(client, message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _error(None, -32600, "Invalid Request")
    if "id" not in message:
        # MCP notifications must not generate a response or mutate state.
        return None
    request_id = message["id"]
    if isinstance(request_id, bool) or not isinstance(request_id, (str, int)):
        return _error(None, -32600, "Invalid Request")
    try:
        params = message.get("params", {})
        if not isinstance(params, dict):
            raise RPCError(-32602, "Invalid params")
        result = _dispatch(client, message["method"], params)
    except RPCError as exc:
        return _error(request_id, exc.code, exc.message)
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def serve(client, source, target):
    limit = 1024 * 1024
    while True:
        line = source.readline(limit + 1)
        if not line:
            return
        if len(line) > limit:
            while line and not line.endswith(b"\n"):
                line = source.readline(limit + 1)
            result = _error(None, -32700, "Request exceeds size limit")
        else:
            try:
                result = respond(client, json.loads(line.decode("utf-8")))
            except (ValueError, UnicodeError, RecursionError):
                result = _error(None, -32700, "Parse error")
        if result is not None:
            target.write(json.dumps(result, ensure_ascii=True).encode("ascii") + b"\n")
            target.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, default=None)
    parser.add_argument("--astra", action="store_true", help="Require a separately provisioned read-only discovery lease.")
    args = parser.parse_args(argv)
    if args.astra:
        if args.discovery is None:
            parser.error("--astra requires a separate --discovery file")
        try:
            with args.discovery.open("rb") as f:
                lease=json.loads(f.read(16385))
            if not isinstance(lease,dict) or "lab_bearer_token" in lease or not lease.get("bearer_token"):
                raise ValueError()
        except (OSError,ValueError,TypeError):
            parser.error("--astra requires a valid read-only discovery lease without LAB credentials")
    serve(DeveloperAPIClient(args.discovery), sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()

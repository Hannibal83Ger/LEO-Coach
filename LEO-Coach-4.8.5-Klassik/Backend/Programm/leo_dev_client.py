import argparse
import http.client
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode, urlsplit

PREFIX = "/api/v1"
LIMIT = 16 * 1024 * 1024
READ_ROUTES = {
    "status": "/status", "version": "/version", "health": "/health",
    "modules": "/modules", "capabilities": "/capabilities",
    "reader": "/reader", "coverage": "/coverage", "tactics": "/tactics",
    "lineup": "/lineup", "roles": "/roles", "openapi": "/openapi.json",
    "lab-status": "/lab/status", "lab-experiments": "/lab/experiments",
}


class DeveloperAPIError(RuntimeError):
    """Sanitized client error; never contains credentials or remote text."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def default_discovery():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path.home() / ".local" / "state"
    return base / "LEO-Coach-4.5-KI" / "LEO-Developer-API.json"


def _endpoint(config):
    if not isinstance(config, dict):
        raise DeveloperAPIError("Developer API discovery is not a JSON object.")
    value = config.get("developer_base_url") or config.get("base_url")
    if not isinstance(value, str) or not re.fullmatch(
        r"http://127\.0\.0\.1:[0-9]{1,5}(?:/api/v1/?|/v1/?|/)?", value
    ):
        raise DeveloperAPIError("Developer API endpoint must be HTTP on 127.0.0.1 with an explicit port.")
    parsed = urlsplit(value)
    try:
        port = parsed.port
    except ValueError:
        port = None
    if not port:
        raise DeveloperAPIError("Developer API port is invalid.")
    return port


class DeveloperAPIClient:
    """Loopback-only JSON client. Reads discovery again for every call."""

    def __init__(self, discovery=None, timeout=30):
        self.discovery = Path(discovery) if discovery is not None else default_discovery()
        self.timeout = timeout

    def request(self, method, route, *, query=None, body=None):
        method = method.upper()
        if method not in {"GET", "POST"}:
            raise DeveloperAPIError("Only GET and POST are supported.")
        if route.startswith(PREFIX + "/"):
            route = route[len(PREFIX):]
        if not re.fullmatch(r"(?:/[A-Za-z0-9_.-]+)+", route) or any(
            x in {".", ".."} for x in route.split("/")
        ):
            raise DeveloperAPIError("Invalid Developer API route.")
        if method == "POST" and not route.startswith("/lab/"):
            raise DeveloperAPIError("Only scoped LAB POST requests are supported.")
        if method == "GET" and body is not None:
            raise DeveloperAPIError("GET cannot carry a JSON body.")
        try:
            with self.discovery.open("rb") as stream:
                raw = stream.read(16385)
            if len(raw) > 16384:
                raise ValueError
            config = json.loads(raw.decode("utf-8-sig"))
        except (OSError, UnicodeError, ValueError, RecursionError):
            raise DeveloperAPIError("Cannot read Developer API discovery; check that it is enabled and running.") from None
        port = _endpoint(config)
        key = "bearer_token" if method == "GET" else "lab_bearer_token"
        token = config.get(key)
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            raise DeveloperAPIError("Read credentials are unavailable." if method == "GET" else "LAB write access is not enabled.")
        url = PREFIX + route
        if query:
            url += "?" + urlencode(query, doseq=True)
        headers = {"Accept": "application/json", "Authorization": "Bearer " + token}
        if method == "POST":
            try:
                payload = json.dumps({} if body is None else body, allow_nan=False).encode("utf-8")
            except (TypeError, ValueError, RecursionError):
                raise DeveloperAPIError("Invalid JSON request body.") from None
            if len(payload) > LIMIT:
                raise DeveloperAPIError("Request body exceeds the client size limit.")
            headers["Content-Type"] = "application/json"
        else:
            payload = None
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=self.timeout)
        try:
            connection.request(method, url, body=payload, headers=headers)
            response = connection.getresponse()
            if response.status >= 300:
                raise DeveloperAPIError("Developer API returned HTTP %d." % response.status, response.status)
            raw = response.read(LIMIT + 1)
        except (OSError, http.client.HTTPException, UnicodeError):
            raise DeveloperAPIError("Developer API connection failed or timed out.") from None
        finally:
            connection.close()
        if len(raw) > LIMIT:
            raise DeveloperAPIError("Developer API response exceeds the client size limit.")
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            raise DeveloperAPIError("Developer API returned invalid JSON.") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description="LEO Coach local Developer API client")
    parser.add_argument("--discovery", type=Path, default=None)
    parser.add_argument("command", choices=[*READ_ROUTES, "get", "post"])
    parser.add_argument("route", nargs="?")
    parser.add_argument("--query", metavar="KEY=VALUE", action="append", default=[])
    args = parser.parse_args(argv)
    pairs = [item.partition("=") for item in args.query]
    if any(not key or not sep for key, sep, _ in pairs):
        parser.error("--query requires KEY=VALUE")
    if (args.command in {"get", "post"}) != bool(args.route):
        parser.error("Provide a route only for get/post, e.g. get /status")
    body = None
    if args.command == "post":
        try:
            raw = sys.stdin.buffer.read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise ValueError
            body = json.loads(raw) if raw.strip() else {}
        except (ValueError, UnicodeError, RecursionError):
            parser.error("stdin must contain a JSON body within the size limit")
    try:
        result = DeveloperAPIClient(args.discovery).request(
            "POST" if args.command == "post" else "GET",
            args.route or READ_ROUTES[args.command],
            query=[(key, value) for key, _, value in pairs], body=body,
        )
    except DeveloperAPIError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

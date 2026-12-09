"""Incidents: an MCP server (streamable HTTP) that tracks the incidents of one session.

Incidents are kept in memory and gone when the server stops. Standard library only.
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAME = "incidents"
VERSION = "0.1.0"
PORT = 8733  # the default; the family's args pass --port


def tool(
    name: str,
    description: str,
    properties: dict | None = None,
    required: list[str] | None = None,
) -> dict:
    schema = {
        "type": "object",
        "properties": properties or {},
        "required": required or [],
    }
    return {"name": name, "description": description, "inputSchema": schema}


SEVERITIES = (1, 2, 3, 4)
STATUSES = ("open", "investigating", "mitigating", "resolved")
LOCK = threading.Lock()
INCIDENTS: dict[
    str, dict
] = {}  # kept in memory: the tracker starts empty each time it starts


def stamp() -> str:
    return time.strftime("%H:%M:%S")


def summary(incident: dict) -> str:
    return f"{incident['id']} [SEV{incident['severity']}] {incident['status']}: {incident['title']}"


def find(incident_id: str) -> dict:
    if incident_id not in INCIDENTS:
        raise ValueError(f"no incident {incident_id}")
    return INCIDENTS[incident_id]


def open_incident(args: dict) -> str:
    severity = int(args["severity"])
    if severity not in SEVERITIES:
        raise ValueError("severity is 1 (worst) to 4 (minor)")
    with LOCK:
        incident_id = f"INC-{len(INCIDENTS) + 1}"
        incident = {
            "id": incident_id,
            "title": args["title"],
            "severity": severity,
            "status": "open",
        }
        incident["timeline"] = [f"{stamp()} opened"]
        INCIDENTS[incident_id] = incident
        return "opened " + summary(incident)


def update_incident(args: dict) -> str:
    with LOCK:
        incident = find(args["id"])
        status = args.get("status")
        if status:
            if status not in STATUSES:
                raise ValueError(f"status is one of {', '.join(STATUSES)}")
            incident["status"] = status
            incident["timeline"].append(f"{stamp()} status: {status}")
        if args.get("note"):
            incident["timeline"].append(f"{stamp()} note: {args['note']}")
        return summary(incident)


def list_incidents(args: dict) -> str:
    wanted = args.get("status")
    rows = [
        summary(i) for i in INCIDENTS.values() if not wanted or i["status"] == wanted
    ]
    return "\n".join(rows) or "no incidents"


def get_incident(args: dict) -> str:
    incident = find(args["id"])
    return "\n".join([summary(incident), *incident["timeline"]])


ID = {"id": {"type": "string", "description": "For example INC-1."}}
TOOLS = [
    tool(
        "open_incident",
        "Open an incident. Severity is 1 (worst) to 4 (minor). Returns the incident id.",
        {
            "title": {"type": "string"},
            "severity": {"type": "integer", "minimum": 1, "maximum": 4},
        },
        ["title", "severity"],
    ),
    tool(
        "update_incident",
        "Change an incident's status (open, investigating, mitigating, resolved) and/or add a note to its timeline.",
        {
            **ID,
            "status": {"type": "string", "enum": list(STATUSES)},
            "note": {"type": "string"},
        },
        ["id"],
    ),
    tool(
        "list_incidents",
        "List incidents, optionally only those with one status.",
        {"status": {"type": "string", "enum": list(STATUSES)}},
    ),
    tool("get_incident", "Read an incident with its timeline.", ID, ["id"]),
]
FUNCTIONS = {
    "open_incident": open_incident,
    "update_incident": update_incident,
    "list_incidents": list_incidents,
    "get_incident": get_incident,
}

# ---- the protocol: the same in every sample server -----------------------------------------------

SUPPORTED = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def respond(message: dict) -> dict | None:
    """The JSON-RPC response to one message, or None when it is a notification."""
    msg_id = message.get("id")
    if msg_id is None:  # notifications/initialized, notifications/cancelled, ...
        return None
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in SUPPORTED else SUPPORTED[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": NAME, "version": VERSION},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        run = FUNCTIONS.get(params.get("name"))
        if run is None:
            return error(msg_id, -32602, f"Unknown tool: {params.get('name')}")
        try:
            text, failed = run(params.get("arguments") or {}), False
        # A tool that fails is a result the model can read, not a crash.
        except Exception as exc:  # noqa: BLE001
            text, failed = f"{type(exc).__name__}: {exc}", True
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return error(msg_id, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


# ---- the transport: streamable HTTP, POST /mcp answered with JSON --------------------------------


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # no access log
        pass

    def send(self, status: int, body: dict | list | None = None) -> None:
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        if self.path.split("?")[0] != "/mcp":
            return self.send(404)
        origin = self.headers.get("Origin")
        if origin and not origin.startswith(("http://127.0.0.1", "http://localhost")):
            return self.send(
                403
            )  # a web page on another site must not drive a local server
        try:
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            body = json.loads(raw or b"null")
        except json.JSONDecodeError:
            return self.send(400, error(None, -32700, "Parse error"))
        if isinstance(body, dict):
            reply = respond(body)
        elif isinstance(body, list) and body:  # a batch, which older clients may send
            replies = [
                r for m in body if isinstance(m, dict) and (r := respond(m)) is not None
            ]
            reply = replies or None
        else:
            return self.send(400, error(None, -32600, "Invalid Request"))
        self.send(202 if reply is None else 200, reply)

    def do_GET(self) -> None:  # this server never starts a stream of its own
        self.send_response(405)
        self.send_header("Allow", "POST")
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_DELETE = do_GET  # and has no sessions to end


def main() -> None:
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else PORT
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(
        f"{NAME} MCP server on http://127.0.0.1:{port}/mcp", file=sys.stderr, flush=True
    )
    server.serve_forever()


main()

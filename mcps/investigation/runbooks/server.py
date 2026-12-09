"""Runbooks: an MCP server (stdio) with the team's runbooks, searchable by symptom.

The runbooks are in this file, so the server needs no files or network. Standard library only.
"""

import json
import re
import sys

NAME = "runbooks"
VERSION = "0.1.0"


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


RUNBOOKS: dict[str, dict] = {
    "high-latency": {
        "title": "High latency on a service",
        "symptoms": ["p99 latency up", "timeouts", "requests queueing"],
        "steps": [
            "Check deploys and flag changes in the last hour.",
            "Compare the service's latency with its dependencies to find the slow hop.",
            "Look at saturation: CPU, connection pool, thread pool, queue depth.",
            "If a deploy lines up with the start, roll it back first and investigate after.",
            "Write the slow hop and the evidence into the incident.",
        ],
    },
    "db-connections": {
        "title": "Database connections exhausted",
        "symptoms": [
            "too many connections",
            "connection pool timeouts",
            "errors from the database driver",
        ],
        "steps": [
            "Check the active and idle connection counts against the pool limit.",
            "Find the client with the most connections (a leak shows as steady growth).",
            "Kill idle-in-transaction sessions older than five minutes.",
            "Restart the leaking service only after capturing a heap or thread dump.",
        ],
    },
    "disk-full": {
        "title": "Disk almost full",
        "symptoms": ["no space left on device", "write errors", "log rotation failing"],
        "steps": [
            "Find the biggest directories: du -xh --max-depth=2 / | sort -h | tail.",
            "Check for runaway logs and core dumps before deleting anything else.",
            "Truncate (do not delete) a log that a process still holds open.",
            "Add the cause to the incident and open a ticket for the retention policy.",
        ],
    },
    "certificate-expiry": {
        "title": "TLS certificate expired or about to",
        "symptoms": [
            "certificate has expired",
            "handshake failures",
            "browsers warn about the connection",
        ],
        "steps": [
            "Confirm the expiry date with openssl s_client -connect host:443.",
            "Renew through the normal pipeline; if it is broken, issue manually and note it.",
            "Reload every terminator that serves the name, including the ones behind the CDN.",
            "Check monitoring for the other certificates that expire this month.",
        ],
    },
    "queue-backlog": {
        "title": "Queue backlog growing",
        "symptoms": ["queue depth rising", "consumers lagging", "jobs delayed"],
        "steps": [
            "Compare the arrival rate with the processing rate.",
            "Check consumers for crash loops and for one slow message that blocks the rest.",
            "Scale consumers up if they are healthy; move poison messages to a dead-letter queue.",
            "Tell the owners of anything time-sensitive in the queue.",
        ],
    },
    "bad-deploy": {
        "title": "Bad deploy",
        "symptoms": [
            "errors started right after a release",
            "error rate up",
            "new exceptions",
        ],
        "steps": [
            "Name the release and the time it reached production.",
            "Roll back or turn off the feature flag; do not wait for a fix.",
            "Confirm the error rate returns to its baseline.",
            "Keep the failing build for the post-mortem.",
        ],
    },
}


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def book(runbook_id: str) -> dict:
    if runbook_id not in RUNBOOKS:
        raise ValueError(f"no runbook '{runbook_id}'; try list_runbooks")
    return RUNBOOKS[runbook_id]


def list_runbooks(args: dict) -> str:
    return "\n".join(f"{key}: {value['title']}" for key, value in RUNBOOKS.items())


def search_runbooks(args: dict) -> str:
    wanted = words(args["query"])
    scored = []
    for key, value in RUNBOOKS.items():
        found = words(" ".join([value["title"], *value["symptoms"], *value["steps"]]))
        scored.append((len(wanted & found), key))
    best = [(score, key) for score, key in sorted(scored, reverse=True) if score][:3]
    return (
        "\n".join(
            f"{key}: {RUNBOOKS[key]['title']} ({score} matching words)"
            for score, key in best
        )
        or "no runbook matches"
    )


def get_runbook(args: dict) -> str:
    value = book(args["id"])
    steps = [f"{n}. {step}" for n, step in enumerate(value["steps"], 1)]
    return "\n".join(
        [value["title"], "Symptoms: " + "; ".join(value["symptoms"]), "Steps:", *steps]
    )


TOOLS = [
    tool("list_runbooks", "List every runbook with its id and title."),
    tool(
        "search_runbooks",
        "Find the runbooks that match a description of the problem.",
        {"query": {"type": "string"}},
        ["query"],
    ),
    tool(
        "get_runbook",
        "Read one runbook: its symptoms and steps.",
        {"id": {"type": "string"}},
        ["id"],
    ),
]
FUNCTIONS = {
    "list_runbooks": list_runbooks,
    "search_runbooks": search_runbooks,
    "get_runbook": get_runbook,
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


# ---- the transport: one JSON message per line on stdin and stdout --------------------------------


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            reply = error(None, -32700, "Parse error")
        else:
            if isinstance(message, dict):
                reply = respond(message)
            else:
                reply = error(None, -32600, "Invalid Request")
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


main()

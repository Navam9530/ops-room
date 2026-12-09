"""Writes what compaction did to compaction.jsonl: the tokens before and after, and how long it took.

Run as `python3 compact.py pre` for preCompact and `python3 compact.py post` for postCompact.
"""

import json
import sys
import time

phase = sys.argv[1] if len(sys.argv) > 1 else "event"
event = json.load(sys.stdin)
row = {
    "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "phase": phase,
    "agent": event.get("agentId"),
    "reason": event.get("reason"),
    "tokensBefore": event.get("tokensBefore"),
}
if phase == "post":
    before, after = event.get("tokensBefore"), event.get("tokensAfter")
    row |= {
        "tokensAfter": after,
        "success": event.get("success"),
        "ms": event.get("durationMs"),
    }
    if isinstance(before, int) and isinstance(after, int) and before:
        row["savedPercent"] = round(100 * (before - after) / before, 1)
with open("compaction.jsonl", "a", encoding="utf-8") as out:
    out.write(json.dumps(row) + "\n")

---
name: log-grep
description: Searches a log file for a pattern and shows the lines around each match. Use it to find the first and the common errors.
---

# Log grep

    bash scripts/loggrep.sh PATTERN FILE [CONTEXT_LINES]

Prints up to 200 matching lines, numbered, case-insensitive, with CONTEXT_LINES (default 2) before and after each. Start with a narrow pattern such as `ERROR` or the name of the service, then widen it.

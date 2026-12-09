#!/usr/bin/env bash
# Usage: loggrep.sh PATTERN FILE [CONTEXT_LINES]
set -eu
pattern="${1:?usage: loggrep.sh PATTERN FILE [CONTEXT_LINES]}"
file="${2:?usage: loggrep.sh PATTERN FILE [CONTEXT_LINES]}"
context="${3:-2}"
grep -n -i -C "$context" -- "$pattern" "$file" | head -200

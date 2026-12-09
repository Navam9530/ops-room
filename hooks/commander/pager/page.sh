#!/usr/bin/env bash
# Pages the on-call channel when a turn ends badly (the provider stopped it, or it failed).
# A PAGER_URL that is not https is only printed, so the sample runs without a real pager.
set -eu
body=$(cat)
if echo "$body" | grep -Eq '"reason"[[:space:]]*:[[:space:]]*"(failed|providerStop)"'; then
  case "${PAGER_URL:-}" in
    https://*) curl -fsS -X POST -H 'Content-Type: application/json' -d "$body" "$PAGER_URL" > /dev/null && echo "paged" ;;
    *) echo "not sent, PAGER_URL is not an https URL: $body" ;;
  esac
fi

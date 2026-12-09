---
name: severity-matrix
description: Computes the severity (SEV1 to SEV4) of an incident from its impact, users and revenue risk. Use it for every new incident.
---

# Severity matrix

    python3 scripts/severity.py --impact outage --users 12000 --revenue

`--impact` is none, degraded or outage. `--users` is how many users are affected. Add `--revenue` when money is at risk: it raises the severity by one level. The script prints the severity and the rule that gave it.

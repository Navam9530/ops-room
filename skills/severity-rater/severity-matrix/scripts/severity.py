"""Compute an incident's severity from impact, users and revenue risk."""

import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--impact", choices=["none", "degraded", "outage"], required=True)
parser.add_argument("--users", type=int, default=0)
parser.add_argument("--revenue", action="store_true")
args = parser.parse_args()

if args.impact == "outage" and args.users >= 10_000:
    level, rule = 1, "an outage for 10,000 or more users"
elif args.impact == "outage" or (args.impact == "degraded" and args.users >= 10_000):
    level, rule = 2, "an outage, or a degraded service for 10,000 or more users"
elif args.impact == "degraded":
    level, rule = 3, "a degraded service for fewer than 10,000 users"
else:
    level, rule = 4, "no visible impact"
if args.revenue and level > 1:
    level -= 1
    rule += ", raised one level because revenue is at risk"
print(f"SEV{level}: {rule}")

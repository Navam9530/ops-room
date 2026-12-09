---
name: trend-check
description: Tells whether a series of metric values is rising, falling or flat. Use it on the recent values of one metric.
---

# Trend check

    printf '410\n420\n415\n900\n2400\n' | python3 scripts/trend.py

One number per line, oldest first. It prints the direction, the change per step (a least-squares slope), the mean and the last value. A series of fewer than 3 values is too short to call.

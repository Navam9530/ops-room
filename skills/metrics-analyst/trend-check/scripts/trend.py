"""Direction and slope of the numbers on stdin, one per line, oldest first."""

import sys

values = [float(line) for line in sys.stdin if line.strip()]
if len(values) < 3:
    sys.exit("need at least 3 values")
n = len(values)
xs = range(n)
mean_x, mean_y = (n - 1) / 2, sum(values) / n
slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values)) / sum(
    (x - mean_x) ** 2 for x in xs
)
relative = abs(slope) * (n - 1) / mean_y if mean_y else 0
direction = "flat" if relative < 0.05 else "rising" if slope > 0 else "falling"
print(f"{direction}: {slope:+.2f} per step, mean {mean_y:.2f}, last {values[-1]:g}")

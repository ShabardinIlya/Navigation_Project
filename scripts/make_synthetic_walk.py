#!/usr/bin/env python3
"""Generate a deterministic synthetic walk CSV (usable without a phone).

30 steps north at 1.5 Hz, 100 Hz IMU, Weinberg amplitude tuned for ~0.70 m
per step.  Columns match the websocket sample fields; ``t`` is in ms.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

GRAVITY = 9.80665


def generate(path: Path, steps: int, step_hz: float, rate_hz: float, amplitude: float) -> None:
    duration = steps / step_hz
    rows = []
    count = int(round(duration * rate_hz))
    for i in range(count + 1):
        t_ms = int(round(i * 1000.0 / rate_hz))
        t = i / rate_hz
        az = GRAVITY + amplitude * math.sin(2.0 * math.pi * step_hz * t)
        rows.append((t_ms, 0.0, 0.0, az, 0.0, 0.0, 0.0))

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["t", "ax", "ay", "az", "gx", "gy", "gz"])
        writer.writerows(rows)
    print(f"written {len(rows)} samples to {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="walk_north_30_steps.csv")
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--step-hz", type=float, default=1.5)
    parser.add_argument("--rate", type=float, default=100.0)
    parser.add_argument("--amplitude", type=float, default=2.9, help="m/s^2, peak amplitude")
    args = parser.parse_args()
    generate(Path(args.out), args.steps, args.step_hz, args.rate, args.amplitude)

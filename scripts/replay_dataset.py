#!/usr/bin/env python3
"""Replay an IMU CSV through the real PDR pipeline (no server needed).

The CSV must contain: t,ax,ay,az,gx,gy,gz (t in milliseconds, SI units).
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(SERVER_DIR))

from app.config import Config  # noqa: E402
from app.pdr import GeodeticAnchor, PDRSession  # noqa: E402


@dataclass
class Sample:
    t: int
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float


def read_samples(path: Path) -> list[Sample]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"t", "ax", "ay", "az", "gx", "gy", "gz"} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"CSV is missing columns: {', '.join(sorted(missing))}")
        return [
            Sample(
                t=int(float(row["t"])),
                ax=float(row["ax"]),
                ay=float(row["ay"]),
                az=float(row["az"]),
                gx=float(row["gx"]),
                gy=float(row["gy"]),
                gz=float(row["gz"]),
            )
            for row in reader
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--lat", type=float, default=55.7522, help="anchor latitude")
    parser.add_argument("--lon", type=float, default=37.6156, help="anchor longitude")
    parser.add_argument("--alt", type=float, default=150.0, help="anchor altitude, m")
    parser.add_argument("--batch", type=int, default=20, help="samples per batch")
    args = parser.parse_args()

    samples = read_samples(args.csv)
    cfg = Config()
    session = PDRSession(cfg)
    session.init(GeodeticAnchor(args.lat, args.lon, args.alt))

    position = None
    for start in range(0, len(samples), args.batch):
        position = session.process_batch(samples[start : start + args.batch]) or position

    if position is None:
        print("no steps detected")
        return 1

    print(f"steps       : {position.steps}")
    print(f"X (east)    : {position.x:8.2f} m")
    print(f"Y (north)   : {position.y:8.2f} m")
    print(f"lat, lon    : {position.lat:.7f}, {position.lon:.7f}")
    print(f"heading     : {position.heading:.3f} rad")
    print(f"step length : {position.step_length:.2f} m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

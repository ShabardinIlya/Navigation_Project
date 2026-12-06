"""Local ENU position and conversion to WGS84.

X = east (m), Y = north (m), origin = anchor.  Conversion uses
``pymap3d.enu2geodetic`` — no Web/GPS involvement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pymap3d


@dataclass(frozen=True, slots=True)
class GeodeticAnchor:
    lat: float
    lon: float
    alt: float = 0.0


@dataclass(frozen=True, slots=True)
class Position:
    x: float
    y: float
    lat: float
    lon: float
    heading: float
    steps: int
    step_length: float


def advance(x: float, y: float, heading: float, length: float) -> tuple[float, float]:
    """Move ``length`` metres along ``heading`` (0 = north, clockwise)."""

    return x + length * math.sin(heading), y + length * math.cos(heading)


def enu_to_geodetic(x: float, y: float, anchor: GeodeticAnchor) -> tuple[float, float, float]:
    """Convert local ENU offset (metres) to geodetic coordinates."""

    lat, lon, alt = pymap3d.enu2geodetic(
        x, y, 0.0, anchor.lat, anchor.lon, anchor.alt
    )
    return float(lat), float(lon), float(alt)

from __future__ import annotations

import math

import pymap3d
import pytest

from app.config import Config
from app.pdr.position import GeodeticAnchor, advance, enu_to_geodetic
from app.pdr.step_length import step_length_from_amplitude, weinberg_length


def test_advance_north() -> None:
    x, y = advance(0.0, 0.0, 0.0, 0.7)
    assert x == pytest.approx(0.0, abs=1e-12)
    assert y == pytest.approx(0.7)


def test_advance_east() -> None:
    x, y = advance(0.0, 0.0, math.pi / 2, 0.7)
    assert x == pytest.approx(0.7)
    assert y == pytest.approx(0.0, abs=1e-12)


def test_weinberg_known_values() -> None:
    # 4 ** 0.25 = sqrt(2) -> 0.45 * 1.4142
    assert weinberg_length(4.0, 0.0, 0.45) == pytest.approx(0.6364, rel=1e-3)
    assert weinberg_length(0.0, 0.0, 0.45) == 0.0
    assert weinberg_length(float("nan"), 0.0, 0.45) == 0.0


def test_step_length_is_clamped() -> None:
    cfg = Config()
    assert step_length_from_amplitude(cfg, 0.0001) == cfg.min_step_length_m
    assert step_length_from_amplitude(cfg, 1e6) == cfg.max_step_length_m


def test_enu_wgs84_round_trip_cm_accuracy() -> None:
    anchor = GeodeticAnchor(lat=55.7522, lon=37.6156, alt=150.0)
    offset_e, offset_n = 100.0, 0.0
    lat, lon, alt = enu_to_geodetic(offset_e, offset_n, anchor)
    e, n, u = pymap3d.geodetic2enu(lat, lon, alt, anchor.lat, anchor.lon, anchor.alt)
    assert e == pytest.approx(offset_e, abs=0.01)
    assert n == pytest.approx(offset_n, abs=0.01)
    assert u == pytest.approx(0.0, abs=0.01)


def test_anchor_maps_to_itself() -> None:
    anchor = GeodeticAnchor(lat=59.94, lon=30.31, alt=12.0)
    lat, lon, alt = enu_to_geodetic(0.0, 0.0, anchor)
    assert lat == pytest.approx(anchor.lat, abs=1e-10)
    assert lon == pytest.approx(anchor.lon, abs=1e-10)
    assert alt == pytest.approx(anchor.alt, abs=1e-6)

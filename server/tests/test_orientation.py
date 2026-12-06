from __future__ import annotations

import math

import numpy as np
import pytest

from app.config import Config
from app.pdr.orientation import HeadingEstimator


def _feed_rest(estimator: HeadingEstimator, seconds: float, dt: float, gyro: tuple[float, float, float]) -> None:
    samples = int(round(seconds / dt))
    for _ in range(samples):
        estimator.update(dt, gyro[0], gyro[1], gyro[2], 0.0, 0.0, 9.80665)


def test_heading_drift_after_30s_rest_is_below_5_degrees() -> None:
    cfg = Config()
    estimator = HeadingEstimator(cfg)
    # Real gyros have a constant bias; calibration must remove it.
    bias = (0.01, -0.02, 0.03)
    _feed_rest(estimator, 30.0, 0.01, bias)
    drift = abs(math.degrees(estimator.heading))
    assert drift <= 5.0, f"heading drift {drift:.2f} deg exceeds 5 deg"


def test_bias_is_estimated_from_rest() -> None:
    cfg = Config()
    estimator = HeadingEstimator(cfg)
    _feed_rest(estimator, 30.0, 0.01, (0.0, 0.0, 0.05))
    assert np.allclose(estimator.bias, np.array([0.0, 0.0, 0.05]), atol=1e-6)


def test_clockwise_turn_is_positive_90_degrees() -> None:
    cfg = Config()
    estimator = HeadingEstimator(cfg)
    _feed_rest(estimator, 1.0, 0.01, (0.0, 0.0, 0.0))
    # Right-hand rule around Z-up: a clockwise turn is a negative gz.
    for _ in range(100):
        estimator.update(0.01, 0.0, 0.0, -math.pi / 2.0, 0.0, 0.0, 9.80665)
    heading_deg = math.degrees(estimator.heading)
    assert abs(heading_deg - 90.0) < 3.0, f"got {heading_deg:.2f} deg"


def test_quaternion_is_unit_length() -> None:
    cfg = Config()
    estimator = HeadingEstimator(cfg)
    state = estimator.update(0.01, 0.0, 0.0, 0.0, 0.0, 0.0, 9.80665)
    norm = math.sqrt(sum(component * component for component in state.quaternion))
    assert abs(norm - 1.0) < 1e-9

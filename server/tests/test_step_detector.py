from __future__ import annotations

import math

import numpy as np

from app.config import Config
from app.pdr.step_detector import StepDetector


def _synthetic_walk(
    seconds: float = 30.0,
    step_hz: float = 1.5,
    amplitude: float = 2.0,
    noise: float = 0.3,
    rate_hz: float = 100.0,
    seed: int = 7,
) -> list[tuple[float, float]]:
    rng = np.random.default_rng(seed)
    times = np.arange(0.0, seconds, 1.0 / rate_hz)
    signal = amplitude * np.sin(2 * math.pi * step_hz * times) + rng.normal(0, noise, times.size)
    return list(zip(times, signal))


def test_step_count_on_synthetic_sine() -> None:
    cfg = Config()
    detector = StepDetector(cfg)
    events = []
    for time_s, vertical in _synthetic_walk():
        events.extend(detector.process(time_s, vertical))

    expected = int(30.0 * 1.5)  # 45 steps
    assert abs(len(events) - expected) <= max(1, int(expected * 0.05)), (
        f"detected {len(events)} steps, expected ~{expected}"
    )


def test_no_steps_when_stationary() -> None:
    cfg = Config()
    detector = StepDetector(cfg)
    events = []
    for i in range(1000):
        events.extend(detector.process(i / 100.0, 0.0))
    assert events == []


def test_batches_do_not_duplicate_steps() -> None:
    cfg = Config()
    detector = StepDetector(cfg)
    data = _synthetic_walk(seconds=10.0, noise=0.0)
    events = []
    # Feed uneven batches, mimicking websocket jitter.
    index = 0
    for size in (13, 7, 30, 1, 49):
        for time_s, vertical in data[index : index + size]:
            events.extend(detector.process(time_s, vertical))
        index += size
    for time_s, vertical in data[index:]:
        events.extend(detector.process(time_s, vertical))
    assert len(events) == len({round(event.time, 6) for event in events})

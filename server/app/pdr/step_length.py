"""Weinberg step-length model: L = K * (a_max - a_min) ** 0.25."""

from __future__ import annotations

import math

from ..config import Config


def weinberg_length(a_max: float, a_min: float, k: float) -> float:
    """Estimate step length in metres.

    ``a_max``/``a_min`` are the extrema of the vertical acceleration within
    one step (m/s^2).  Non-finite or non-positive amplitudes yield ``0.0``.
    """

    if not (math.isfinite(a_max) and math.isfinite(a_min) and math.isfinite(k)):
        return 0.0
    amplitude = abs(a_max - a_min)
    if amplitude <= 0.0 or k <= 0.0:
        return 0.0
    return k * amplitude ** 0.25


def step_length_from_amplitude(cfg: Config, amplitude: float) -> float:
    """Apply the model and clamp to physiologically plausible bounds."""

    length = weinberg_length(amplitude, 0.0, cfg.step_length_k)
    return min(cfg.max_step_length_m, max(cfg.min_step_length_m, length))

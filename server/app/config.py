"""Application configuration: environment + PDR tuning constants.

Every tunable lives here with a comment.  ``load_config`` is the only entry
point and raises :class:`ConfigurationError` for bad values so that
``main.py`` can exit with a clear message.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

from .errors import ConfigurationError

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass(frozen=True, slots=True)
class Config:
    # ---- server (environment driven) -------------------------------------
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    # ---- PDR pipeline ----------------------------------------------------
    gravity: float = 9.80665
    # Weinberg step-length coefficient. Calibrate per user/device; see README.
    step_length_k: float = 0.45
    # Plausibility clamp for a single step (metres).
    min_step_length_m: float = 0.25
    max_step_length_m: float = 1.30
    # Peak detector: minimum height of the band-passed vertical acceleration.
    step_threshold: float = 0.8
    # Refractory period (minimum time between steps).
    min_step_interval_s: float = 0.25
    # Band-pass applied to vertical acceleration before peak picking.
    step_band_low_hz: float = 0.5
    step_band_high_hz: float = 3.5
    step_filter_order: int = 2
    # Assumed IMU rate, used only to convert time to sample distance for the
    # peak detector and to size its ring buffer.
    imu_sample_rate_hz: float = 100.0
    # Peak amplitude is measured in a +/- window around the peak.  A window
    # of 0.4 s covers a full gait cycle down to ~1.25 Hz.
    step_amplitude_window_s: float = 0.4
    # Detector keeps this much history (seconds).
    detector_buffer_s: float = 6.0
    # Gyro bias is averaged over this much stationary time at session start.
    gyro_calibration_s: float = 1.0
    # Samples are ignored for bias averaging if |a| deviates more than this.
    gyro_calibration_accel_tolerance: float = 0.5
    # Low-pass coefficient for the gravity (up) vector estimate (per sample).
    gravity_lowpass_alpha: float = 0.02
    # Guard against absurd dt after a reconnect / suspended tab.
    max_dt_s: float = 0.5

    @property
    def detector_maxlen(self) -> int:
        return max(32, int(self.detector_buffer_s * self.imu_sample_rate_hz))


# Hard protocol limit: maximum samples in one imu_batch message.
MAX_BATCH_SAMPLES = 512


def _parse_port(raw: str) -> int:
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"PORT must be an integer, got {raw!r}") from exc
    if not 1 <= port <= 65535:
        raise ConfigurationError(f"PORT must be in 1..65535, got {port}")
    return port


def load_config(env: Mapping[str, str] | None = None) -> Config:
    """Build a validated :class:`Config` from environment variables."""

    source = os.environ if env is None else env
    port = _parse_port(source.get("PORT", "8000"))
    host = (source.get("HOST", "0.0.0.0") or "").strip()
    if not host:
        raise ConfigurationError("HOST must not be empty")
    log_level = (source.get("LOG_LEVEL", "INFO") or "").strip().upper()
    if log_level not in LOG_LEVELS:
        raise ConfigurationError(
            f"LOG_LEVEL must be one of {', '.join(LOG_LEVELS)}, got {log_level!r}"
        )
    return Config(host=host, port=port, log_level=log_level)

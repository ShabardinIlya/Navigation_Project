"""Streaming step detector.

Vertical acceleration is band-pass filtered (0.5-3.5 Hz), then peaks are
picked with :func:`scipy.signal.find_peaks`.  Detection is incremental: a
sliding buffer is re-analysed and only peaks newer than the last emitted one
are returned, so batch boundaries do not matter.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, find_peaks, sosfilt

from ..config import Config


@dataclass(frozen=True, slots=True)
class StepEvent:
    """A detected step.

    Attributes:
        time: sample timestamp in seconds.
        amplitude: peak-to-peak vertical acceleration around the step (m/s^2).
    """

    time: float
    amplitude: float


class StepDetector:
    """Online step detector with an internal band-pass filter."""

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        nyquist = cfg.imu_sample_rate_hz / 2.0
        low = max(0.1, cfg.step_band_low_hz) / nyquist
        high = min(nyquist * 0.95, cfg.step_band_high_hz) / nyquist
        self._sos = butter(
            cfg.step_filter_order, [low, high], btype="bandpass", output="sos"
        )
        self._zi = np.zeros((self._sos.shape[0], 2))
        self._buffer: deque[tuple[float, float]] = deque(maxlen=cfg.detector_maxlen)
        self._last_peak_time = -np.inf
        self._min_distance = max(1, int(cfg.min_step_interval_s * cfg.imu_sample_rate_hz))

    def reset(self) -> None:
        self.__init__(self._cfg)  # type: ignore[misc]

    def process(self, time_s: float, vertical_accel: float) -> list[StepEvent]:
        """Feed one vertical-acceleration sample, return newly found steps."""

        if not np.isfinite(vertical_accel) or not np.isfinite(time_s):
            return []

        filtered, self._zi = sosfilt(self._sos, [vertical_accel], zi=self._zi)
        value = float(filtered[0])
        self._buffer.append((float(time_s), value))

        if len(self._buffer) < max(10, self._min_distance):
            return []

        times = np.fromiter((t for t, _ in self._buffer), dtype=float, count=len(self._buffer))
        values = np.fromiter((v for _, v in self._buffer), dtype=float, count=len(self._buffer))

        peak_indices, _ = find_peaks(
            values,
            height=self._cfg.step_threshold,
            distance=self._min_distance,
            prominence=self._cfg.step_threshold * 0.5,
        )

        events: list[StepEvent] = []
        half_window = self._cfg.step_amplitude_window_s
        for idx in peak_indices:
            peak_time = float(times[idx])
            if peak_time <= self._last_peak_time:
                continue
            # Ignore peaks that are not separated enough in time, even if the
            # sample-based `distance` allowed them (simulates irregular rates).
            if self._last_peak_time > -np.inf and peak_time - self._last_peak_time < self._cfg.min_step_interval_s:
                continue
            mask = np.abs(times - peak_time) <= half_window
            window = values[mask]
            amplitude = float(window.max() - window.min()) if window.size else 0.0
            events.append(StepEvent(time=peak_time, amplitude=amplitude))
            self._last_peak_time = peak_time

        return events

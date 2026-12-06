"""PDR session state machine.

Pure logic: no FastAPI, no websocket, no JSON.  The websocket layer converts
incoming DTOs into these calls and serialises the returned ``Position``.
"""

from __future__ import annotations

import logging
from typing import Protocol, Sequence

from ..config import Config
from .orientation import HeadingEstimator
from .position import GeodeticAnchor, Position, advance, enu_to_geodetic
from .step_detector import StepDetector
from .step_length import step_length_from_amplitude

logger = logging.getLogger(__name__)


class SampleLike(Protocol):
    t: int
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float


class PDRSession:
    """Holds the whole PDR state for one websocket connection."""

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        self._anchor: GeodeticAnchor | None = None
        self._orientation = HeadingEstimator(cfg)
        self._detector = StepDetector(cfg)
        self._running = False
        self._x = 0.0
        self._y = 0.0
        self._lat = 0.0
        self._lon = 0.0
        self._heading = 0.0
        self._steps = 0
        self._step_length = 0.0
        self._prev_t_ms: int | None = None

    # ------------------------------------------------------------------ API
    @property
    def initialized(self) -> bool:
        return self._anchor is not None

    @property
    def running(self) -> bool:
        return self._running

    @property
    def anchor(self) -> GeodeticAnchor | None:
        return self._anchor

    @property
    def current(self) -> Position | None:
        if not self.initialized:
            return None
        return Position(
            x=self._x,
            y=self._y,
            lat=self._lat,
            lon=self._lon,
            heading=self._heading,
            steps=self._steps,
            step_length=self._step_length,
        )

    def init(self, anchor: GeodeticAnchor) -> Position:
        """Attach an anchor and reset all motion state. Walking starts at once."""
        self._reset_motion()
        self._anchor = anchor
        self._lat, self._lon, _ = enu_to_geodetic(0.0, 0.0, anchor)
        self._running = True
        return self.current  # type: ignore[return-value]

    def start(self) -> Position | None:
        if not self.initialized:
            return None
        self._running = True
        self._prev_t_ms = None
        return self.current

    def stop(self) -> None:
        self._running = False

    def reset(self) -> None:
        self._reset_motion()
        self._anchor = None
        self._running = False

    # -------------------------------------------------------------- pipeline
    def process_batch(self, samples: Sequence[SampleLike]) -> Position | None:
        """Feed an IMU batch. Returns a new position only when a step landed."""

        if not self.initialized or not self._running:
            return None

        stepped = False
        for sample in samples:
            dt = self._dt_from(sample.t)
            orientation = self._orientation.update(
                dt, sample.gx, sample.gy, sample.gz, sample.ax, sample.ay, sample.az
            )
            self._heading = orientation.heading

            accel = (sample.ax, sample.ay, sample.az)
            up = orientation.up_body
            vertical = (
                accel[0] * float(up[0])
                + accel[1] * float(up[1])
                + accel[2] * float(up[2])
                - self._cfg.gravity
            )

            for step in self._detector.process(sample.t / 1000.0, vertical):
                length = step_length_from_amplitude(self._cfg, step.amplitude)
                self._x, self._y = advance(self._x, self._y, self._heading, length)
                self._steps += 1
                self._step_length = length
                stepped = True
                logger.info(
                    "step #%d at t=%.2fs: L=%.2fm heading=%.1fdeg",
                    self._steps,
                    step.time,
                    length,
                    self._heading * 180.0 / 3.141592653589793,
                )

            self._prev_t_ms = sample.t

        if not stepped or self._anchor is None:
            return None

        self._lat, self._lon, _ = enu_to_geodetic(self._x, self._y, self._anchor)
        return self.current

    # ---------------------------------------------------------------- helpers
    def _dt_from(self, t_ms: int) -> float:
        if self._prev_t_ms is None:
            return 1.0 / self._cfg.imu_sample_rate_hz
        dt = (t_ms - self._prev_t_ms) / 1000.0
        if dt <= 0.0:
            return 1.0 / self._cfg.imu_sample_rate_hz
        return min(dt, self._cfg.max_dt_s)

    def _reset_motion(self) -> None:
        self._orientation = HeadingEstimator(self._cfg)
        self._detector = StepDetector(self._cfg)
        self._x = 0.0
        self._y = 0.0
        self._heading = 0.0
        self._steps = 0
        self._step_length = 0.0
        self._prev_t_ms = None

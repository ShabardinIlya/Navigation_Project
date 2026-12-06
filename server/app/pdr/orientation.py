"""Tilt-compensated heading estimation (gyroscope + accelerometer).

Why not RTIMU / ahrs-py?
------------------------
* **RTIMU** is a C++ driver stack that expects direct access to a physical
  IMU (I2C/SPI).  Our sensor data arrives asynchronously over a WebSocket,
  so RTIMU would only add a native build dependency and a hardware
  abstraction we cannot use.
* **ahrs-py** is a pure-Python Madgwick/Mahony implementation.  It is a good
  choice, but it solves full 9-DOF attitude, while PDR only needs the
  *heading rate around the gravity axis*.  Pulling in another dependency
  (and its quaternion conventions) for that single number is unnecessary.

This module therefore implements the same sensor-fusion idea in ~100 lines:
accelerometer gives the gravity ("up") direction in the body frame, the gyro
is projected onto that direction and integrated into a relative heading.
Roll/pitch are derived from the same gravity vector and exposed together with
a quaternion for diagnostics/visualisation.

Heading convention: radians, ``0`` = initial facing direction (treated as
north), positive clockwise.  Without a magnetometer the absolute heading is
unknown, hence "relative heading" — documented as a limitation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..config import Config

_EPS = 1e-9


def _normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    if norm < _EPS:
        return vec
    return vec / norm


def _wrap_angle(angle: float) -> float:
    """Wrap to [-pi, pi)."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def _euler_to_quaternion(roll: float, pitch: float, heading: float) -> tuple[float, float, float, float]:
    """ZYX Euler (roll about X, pitch about Y, yaw about Z) -> (w, x, y, z)."""

    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(heading / 2), math.sin(heading / 2)
    w = cr * cp * cy + sr * sp * sy
    x = sr * cp * cy - cr * sp * sy
    y = cr * sp * cy + sr * cp * sy
    z = cr * cp * sy - sr * sp * cy
    return (w, x, y, z)


@dataclass(frozen=True, slots=True)
class OrientationState:
    quaternion: tuple[float, float, float, float]
    heading: float
    roll: float
    pitch: float
    up_body: np.ndarray
    bias: np.ndarray


class HeadingEstimator:
    """Streaming tilt-compensated heading integrator."""

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        self._up = np.array([0.0, 0.0, 1.0])
        self._bias = np.zeros(3)
        self._heading = 0.0
        self._roll = 0.0
        self._pitch = 0.0
        self._bias_sum = np.zeros(3)
        self._bias_count = 0
        self._calibrated = False
        self._calibration_samples = max(
            1, int(cfg.gyro_calibration_s * cfg.imu_sample_rate_hz)
        )

    @property
    def heading(self) -> float:
        return self._heading

    @property
    def bias(self) -> np.ndarray:
        return self._bias.copy()

    @property
    def state(self) -> OrientationState:
        return OrientationState(
            quaternion=_euler_to_quaternion(self._roll, self._pitch, -self._heading),
            heading=self._heading,
            roll=self._roll,
            pitch=self._pitch,
            up_body=self._up.copy(),
            bias=self._bias.copy(),
        )

    def reset(self) -> None:
        self.__init__(self._cfg)  # type: ignore[misc]

    def update(
        self,
        dt: float,
        gx: float,
        gy: float,
        gz: float,
        ax: float,
        ay: float,
        az: float,
    ) -> OrientationState:
        """Consume one sample and return the updated orientation."""

        accel = np.array([ax, ay, az], dtype=float)
        gyro = np.array([gx, gy, gz], dtype=float)
        if not np.all(np.isfinite(accel)) or not np.all(np.isfinite(gyro)):
            return self.state

        accel_norm = float(np.linalg.norm(accel))
        if accel_norm > _EPS:
            up_measured = accel / accel_norm
            # The client guarantees "Z up" at rest; keep the estimate on that
            # hemisphere so a device-coordinate sign flip cannot invert heading.
            if up_measured[2] < 0:
                up_measured = -up_measured
            alpha = self._cfg.gravity_lowpass_alpha
            self._up = _normalize((1.0 - alpha) * self._up + alpha * up_measured)

        # ---- gyro bias calibration over the first stationary samples -----
        if not self._calibrated:
            stationary = abs(accel_norm - self._cfg.gravity) <= self._cfg.gyro_calibration_accel_tolerance
            if stationary:
                self._bias_sum += gyro
                self._bias_count += 1
            if self._bias_count >= self._calibration_samples:
                self._bias = self._bias_sum / self._bias_count
                self._calibrated = True

        corrected = gyro - self._bias

        # ---- tilt (roll/pitch) from the gravity vector -------------------
        ux, uy, uz = (float(v) for v in self._up)
        self._roll = math.atan2(-uy, uz)
        self._pitch = math.atan2(ux, max(uz, _EPS))

        # Do not integrate during the calibration window: the user has just
        # pressed "Start" and is normally still.  This removes the initial
        # bias-induced yaw jump entirely.
        if not self._calibrated:
            return self.state

        # ---- heading: project gyro on gravity, clockwise positive --------
        omega_vertical = float(np.dot(corrected, self._up))
        self._heading = _wrap_angle(self._heading - omega_vertical * dt)

        return self.state

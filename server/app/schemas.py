"""Pydantic DTOs and the single packet parser.

The parser converts untrusted JSON into typed messages and raises
``InvalidPacketError`` for anything malformed.  Transport layers never see
raw dictionaries past this point.
"""

from __future__ import annotations

import json
import math
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .config import MAX_BATCH_SAMPLES
from .errors import InvalidPacketError


def _finite(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("must be a finite number")
    return value


class Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    alt: float = Field(default=0.0, ge=-500.0, le=10000.0)


class IMUSample(BaseModel):
    """One IMU sample. SI units: m/s^2 and rad/s.

    Axis convention after client normalisation: X east, Y north, Z up.
    ``t`` is a UNIX timestamp in milliseconds.
    """

    model_config = ConfigDict(extra="forbid")

    t: Annotated[int, Field(ge=0)]
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float

    _check_finite = field_validator("ax", "ay", "az", "gx", "gy", "gz")(_finite)


class InitMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["init"]
    session_id: str = Field(..., min_length=1, max_length=128)
    anchor: Anchor


class IMUBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["imu_batch"]
    samples: list[IMUSample] = Field(..., min_length=1, max_length=MAX_BATCH_SAMPLES)


class ControlMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["start", "stop", "reset"]


class PositionOut(BaseModel):
    type: Literal["position"] = "position"
    x: float
    y: float
    lat: float
    lon: float
    heading: float
    steps: int
    step_length: float


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str


IncomingMessage = Union[InitMessage, IMUBatch, ControlMessage]


def _short_validation_error(exc: ValidationError) -> str:
    first = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(part) for part in first.get("loc", ()))
    reason = first.get("msg", "invalid value")
    return f"{location}: {reason}" if location else str(reason)


def parse_message(raw: str | dict) -> IncomingMessage:
    """Parse a raw websocket payload into a typed message.

    Raises:
        InvalidPacketError: for bad JSON, a non-object payload, an unknown
            ``type`` or any field-level validation problem.
    """

    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="strict")

    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise InvalidPacketError(f"Malformed JSON: {exc}") from exc
    else:
        data = raw

    if not isinstance(data, dict):
        raise InvalidPacketError("Packet must be a JSON object")

    message_type = data.get("type")
    if message_type == "init":
        model = InitMessage
    elif message_type == "imu_batch":
        model = IMUBatch
    elif message_type in ("start", "stop", "reset"):
        model = ControlMessage
    else:
        raise InvalidPacketError(f"Unknown or missing message type: {message_type!r}")

    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise InvalidPacketError(_short_validation_error(exc)) from exc

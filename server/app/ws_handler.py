"""WebSocket endpoint: receive -> parse -> delegate -> send.

No PDR logic lives here.  Any failure in the PDR pipeline is turned into an
error frame and the session keeps running (unless it is truly unexpected).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .errors import InvalidPacketError
from .pdr import GeodeticAnchor, PDRSession, Position
from .schemas import ControlMessage, IMUBatch, IncomingMessage, InitMessage, PositionOut, parse_message

logger = logging.getLogger(__name__)
router = APIRouter()


def _to_position_out(position: Position) -> PositionOut:
    return PositionOut(
        x=position.x,
        y=position.y,
        lat=position.lat,
        lon=position.lon,
        heading=position.heading,
        steps=position.steps,
        step_length=position.step_length,
    )


def dispatch(session: PDRSession, message: IncomingMessage) -> PositionOut | None:
    """Apply a parsed message to the session. Returns a reply if any."""

    if isinstance(message, InitMessage):
        logger.info("Session init: anchor=(%.6f, %.6f, %.1f)", message.anchor.lat, message.anchor.lon, message.anchor.alt)
        position = session.init(
            GeodeticAnchor(lat=message.anchor.lat, lon=message.anchor.lon, alt=message.anchor.alt)
        )
        return _to_position_out(position)

    if isinstance(message, IMUBatch):
        logger.debug("IMU batch: %d samples", len(message.samples))
        position = session.process_batch(message.samples)
        return _to_position_out(position) if position is not None else None

    if isinstance(message, ControlMessage):
        if message.type == "start":
            position = session.start()
            return _to_position_out(position) if position is not None else None
        if message.type == "stop":
            session.stop()
            return None
        # reset
        session.reset()
        return None

    return None


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str) -> None:
    cfg = websocket.app.state.cfg
    registry: dict[str, PDRSession] = websocket.app.state.sessions
    await websocket.accept()

    session = PDRSession(cfg)
    registry[session_id] = session
    logger.info("WS connected: session=%s", session_id)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = parse_message(raw)
                reply = dispatch(session, message)
                if reply is not None:
                    await websocket.send_json(reply.model_dump())
            except InvalidPacketError as exc:
                # Expected: tell the client, keep the connection alive.
                logger.info("Bad packet in session %s: %s", session_id, exc.message)
                await websocket.send_json(
                    {"type": "error", "code": "BAD_INPUT", "message": exc.message}
                )
    except WebSocketDisconnect:
        logger.info("WS disconnected: session=%s", session_id)
    except Exception:
        logger.exception("Unhandled WS error in session %s", session_id)
        try:
            await websocket.send_json(
                {"type": "error", "code": "INTERNAL", "message": "Internal error"}
            )
        except Exception:
            logger.debug("Could not send INTERNAL error to closed socket", exc_info=True)
    finally:
        registry.pop(session_id, None)
        logger.info("Session cleaned up: %s", session_id)

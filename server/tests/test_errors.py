from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import main as server_main
from app.config import Config, load_config
from app.create_app import create_app
from app.errors import AppError, ConfigurationError, UnhandledExceptionMiddleware


# --------------------------------------------------------------------- config
def test_port_out_of_range_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        load_config({"PORT": "99999"})


def test_non_numeric_port_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        load_config({"PORT": "abc"})


def test_bad_log_level_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        load_config({"PORT": "8000", "LOG_LEVEL": "LOUD"})


def test_main_exits_with_2_on_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "99999")
    # Must not raise (no uvicorn run, no traceback escape).
    assert server_main.main() == 2


def test_main_exits_with_2_on_bad_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "8000")
    monkeypatch.setenv("LOG_LEVEL", "NOPE")
    assert server_main.main() == 2


# ----------------------------------------------------------------- middleware
def _app_with_boom() -> FastAPI:
    # Build a minimal app: create_app() mounts client/dist at "/", and routes
    # registered afterwards would be shadowed by that mount.
    app = FastAPI()
    app.add_middleware(UnhandledExceptionMiddleware)

    @app.get("/boom")
    async def boom() -> None:  # pragma: no cover - always raises
        raise RuntimeError("secret internal detail: kaboom")

    @app.get("/domain-error")
    async def domain_error() -> None:  # pragma: no cover - always raises
        raise AppError("expected problem")

    return app


def test_unexpected_error_returns_500_without_leaking_traceback() -> None:
    client = TestClient(_app_with_boom(), raise_server_exceptions=False)
    response = client.get("/boom")
    assert response.status_code == 500
    body = response.text
    assert "Internal error" in body
    assert "kaboom" not in body
    assert "RuntimeError" not in body
    assert "Traceback" not in body


def test_domain_error_returns_4xx_message() -> None:
    client = TestClient(_app_with_boom(), raise_server_exceptions=False)
    response = client.get("/domain-error")
    assert response.status_code == 400
    assert response.json()["error"] == "expected problem"


# ---------------------------------------------------------------- websocket
def _init_packet(anchor: dict | None = None) -> dict:
    return {
        "type": "init",
        "session_id": "test-session",
        "anchor": anchor or {"lat": 55.7522, "lon": 37.6156, "alt": 150.0},
    }


def test_broken_packet_returns_error_and_session_survives() -> None:
    app = create_app(Config())
    client = TestClient(app)
    with client.websocket_connect("/ws/test-session") as ws:
        ws.send_text("{not json")
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "BAD_INPUT"

        # The connection is still alive: init must be processed.
        ws.send_json(_init_packet())
        position = ws.receive_json()
        assert position["type"] == "position"
        assert position["lat"] == pytest.approx(55.7522, abs=1e-9)
        assert position["lon"] == pytest.approx(37.6156, abs=1e-9)
        assert position["steps"] == 0

        # ...and another bad packet still only produces an error frame.
        ws.send_json({"type": "imu_batch", "samples": [{"t": 1}]})
        error = ws.receive_json()
        assert error["code"] == "BAD_INPUT"


def test_init_with_invalid_anchor_is_rejected() -> None:
    app = create_app(Config())
    client = TestClient(app)
    with client.websocket_connect("/ws/test-session") as ws:
        ws.send_json(_init_packet({"lat": 123.0, "lon": 0.0, "alt": 0.0}))
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "BAD_INPUT"


def test_health_endpoint() -> None:
    client = TestClient(create_app(Config()))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

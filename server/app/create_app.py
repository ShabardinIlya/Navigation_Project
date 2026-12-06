"""FastAPI application factory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import routes, ws_handler
from .config import Config
from .errors import UnhandledExceptionMiddleware

_CLIENT_DIST = Path(__file__).resolve().parents[2] / "client" / "dist"


def create_app(cfg: Config) -> FastAPI:
    app = FastAPI(title="PDR Web", version="1.0.0", docs_url=None, redoc_url=None)

    # Dependency injection: handlers read config via app.state.
    app.state.cfg = cfg
    app.state.sessions = {}

    app.add_middleware(UnhandledExceptionMiddleware)
    app.include_router(routes.router)
    app.include_router(ws_handler.router)

    if (_CLIENT_DIST / "index.html").is_file():
        # Mounted last so /health and /ws keep priority.
        app.mount("/", StaticFiles(directory=_CLIENT_DIST, html=True), name="client")
    else:

        @app.get("/", include_in_schema=False)
        async def client_not_built() -> JSONResponse:
            return JSONResponse(
                {
                    "status": "ok",
                    "message": "PDR server is running, but client/dist is missing.",
                    "hint": "Run scripts/dev.sh (or build the client) to serve the UI.",
                }
            )

    return app

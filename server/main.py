"""Entry point and orchestrator.

Reads configuration, sets up logging, creates the app and runs uvicorn.
All of it is wrapped in a top-level try/except: a safety net for failures
during *start-up* only.  Errors while the server is running are handled by
the middleware / websocket handler.
"""

from __future__ import annotations

import logging
import sys

import uvicorn

from app.config import load_config
from app.create_app import create_app
from app.errors import ConfigurationError
from app.logging_setup import setup as setup_logging


def main() -> int:
    try:
        cfg = load_config()
        setup_logging(cfg.log_level)
        app = create_app(cfg)
        uvicorn.run(app, host=cfg.host, port=cfg.port, log_config=None)
        return 0
    except ConfigurationError as exc:
        print(f"[FATAL] Configuration error: {exc}", file=sys.stderr)
        return 2
    except Exception:
        logging.getLogger("main").exception(
            "Unhandled exception at top level — server cannot start"
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())

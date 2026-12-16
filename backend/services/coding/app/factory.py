from __future__ import annotations

import os

from flask import jsonify, request

from lare_common.app_factory import create_app
from lare_common.db import Database
from lare_common.internal import verify_service_token
from lare_common.responses import error_payload

from .config import CodingConfig
from .executor import build_executor
from .routes import bp
from .service import CodingService


def build_app():
    cfg = CodingConfig()
    db = Database(cfg.DATABASE_URL, echo=cfg.SQL_ECHO, schema=cfg.DB_SCHEMA)
    executor = build_executor(cfg.EXEC_MODE if cfg.EXEC_ENABLED else "disabled")

    def ready() -> bool:
        try:
            with db.engine.connect() as c:
                c.exec_driver_sql("SELECT 1")
            return True
        except Exception:  # noqa: BLE001
            return False

    app = create_app(cfg, blueprints=[(bp, "")], ready_check=ready)

    if os.getenv("REQUIRE_INTERNAL_TOKEN") == "1":
        # A runner on its own servers listens on the network and trusts the
        # identity headers it receives, so it must only accept requests the
        # gateway or another LARE service signed. (Health checks stay open.)
        @app.before_request
        def _only_from_lare():
            if request.path in ("/health", "/ready"):
                return None
            try:
                verify_service_token(request.headers.get("X-Internal-Token", ""))
            except Exception:  # noqa: BLE001
                return jsonify(error_payload("unauthorized", "internal callers only")), 401
            return None
    app.extensions["db"] = db
    app.extensions["svc"] = CodingService(executor, timeout_sec=cfg.EXEC_TIMEOUT_SEC)
    return app

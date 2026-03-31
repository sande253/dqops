from __future__ import annotations

import os
from flask import Flask

from .config import Config
from .blueprints.ui import ui_bp
from .blueprints.api import api_bp
from .blueprints.api_extended import ext_bp
from .blueprints.api_full import full_bp
from .blueprints.api_checks import checks_bp
from .blueprints.auth_api import auth_bp
from .db import init_db
from .services.scheduler import SchedulerService
from .auth import register_api_auth


def create_app(config: type[Config] | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Load configuration
    cfg = config or Config.from_env()
    app.config.from_mapping(cfg.as_flask_mapping())

    # Initialize database
    init_db()

    # Optional API key auth for API endpoints
    register_api_auth(app)

    # Register all blueprints
    app.register_blueprint(ui_bp)
    app.register_blueprint(auth_bp, url_prefix="/api/v1")
    app.register_blueprint(api_bp, url_prefix="/api/v1")
    app.register_blueprint(ext_bp, url_prefix="/api/v1")
    app.register_blueprint(full_bp, url_prefix="/api/v1")
    app.register_blueprint(checks_bp, url_prefix="/api/v1")

    # Secret key for sessions
    app.secret_key = app.config.get("SECRET_KEY", os.urandom(24))

    # Start background scheduler (reads schedules.yaml if present)
    try:
        scheduler = SchedulerService()
        scheduler.start()

        @app.teardown_appcontext
        def _shutdown_scheduler(exc):  # noqa: ARG001
            try:
                scheduler.shutdown()
            except Exception:
                pass
    except Exception:
        # Do not fail app startup if scheduler cannot be initialized
        pass

    return app

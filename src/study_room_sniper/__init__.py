"""Study Room Sniper local prototype application."""

from __future__ import annotations

import os
from pathlib import Path
import json

from flask import Flask


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SRS_SECRET_KEY", "local-prototype-only-change-me"),
        DATABASE=os.environ.get("SRS_DATABASE", str(Path(app.instance_path) / "study-room-sniper.sqlite")),
        DEBUG=os.environ.get("SRS_DEBUG", "1") == "1",
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    from .db import init_app as init_db_app

    init_db_app(app)

    from .web import bp as web_bp

    app.register_blueprint(web_bp)

    from .health import bp as health_bp

    app.register_blueprint(health_bp)

    from .cycles import run_fixture_cycle

    @app.cli.command("fixture-cycle")
    def fixture_cycle_command() -> None:
        """Run one synthetic availability cycle; do not contact providers."""
        print(json.dumps(run_fixture_cycle(app.extensions["db"]), indent=2))

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "local-prototype"}

    return app

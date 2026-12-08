"""Prototype-only operator health page."""

from __future__ import annotations

from flask import Blueprint, abort, render_template, session

from .db import get_db


bp = Blueprint("health", __name__)


@bp.get("/operator/health")
def operator_health():
    """Show read-cycle health to a local demo operator only.

    The session role is a prototype convenience, not production operator
    authentication. Production must replace it with an approved role check.
    """
    if session.get("demo_role") != "operator":
        abort(403)

    summary = get_db().health_summary()
    return render_template(
        "health.html",
        last_success_at=summary.get("last_success_at"),
        failed_last_hour=summary.get("failed_last_hour", 0),
        total_cycles_last_hour=summary.get("total_cycles_last_hour", 0),
    )

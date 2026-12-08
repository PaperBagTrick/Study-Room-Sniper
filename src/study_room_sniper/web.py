"""Student-facing prototype routes.

The demo sign-in is for local development only. It is not UTD NetID SSO and
must not be enabled as an authentication method in a deployed service.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from functools import wraps
import re
import secrets
from typing import Any, Callable, Protocol

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .db import ActiveWatchLimitReached


class WatchLimitReached(Exception):
    """Raised by the repository when a student already has five Active watches."""


class WatchRepository(Protocol):
    """Persistence contract used by the student routes."""

    def get_or_create_student(self, netid: str, email: str) -> Any: ...

    def list_watches(self, student_id: int) -> list[Any]: ...

    def create_watch(
        self,
        student_id: int,
        target_date: str,
        start_time: str,
        end_time: str,
        min_group_size: int,
    ) -> Any: ...

    def cancel_watch(self, student_id: int, watch_id: int) -> bool: ...


def _get_repository() -> WatchRepository:
    """Resolve the adapter installed by the app factory."""
    repository = current_app.extensions.get("watch_repository") or current_app.extensions.get("db")
    if repository is None:
        try:
            from .db import get_db

            repository = get_db()
        except (ImportError, RuntimeError):
            repository = None
    if repository is None:
        raise RuntimeError("The app factory must register a database or watch_repository extension")
    return repository


def _value(row: Any, key: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(key, default)
    try:
        return row[key]
    except (TypeError, KeyError, IndexError):
        return getattr(row, key, default)


def _csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def _verify_csrf() -> None:
    supplied = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not supplied or not expected or not secrets.compare_digest(supplied, expected):
        abort(400, description="Invalid form token. Reload the page and try again.")


def _student_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not session.get("student_id"):
            flash("Sign in with the local demo identity to continue.", "info")
            return redirect(url_for("web.demo_sign_in", next=request.path))
        g.student_id = int(session["student_id"])
        g.student_netid = session.get("student_netid", "")
        g.student_email = session.get("student_email", "")
        return view(*args, **kwargs)

    return wrapped


def create_web_blueprint(repository: WatchRepository | None = None) -> Blueprint:
    """Create the student web blueprint; an optional repository aids integration."""
    bp = Blueprint(
        "web",
        __name__,
        template_folder="templates",
        static_folder="static",
    )

    if repository is not None:
        @bp.record_once
        def _register_repository(state: Any) -> None:
            state.app.extensions["watch_repository"] = repository

    @bp.context_processor
    def _template_context() -> dict[str, Any]:
        return {
            "csrf_token": _csrf_token,
            "current_netid": session.get("student_netid"),
            "demo_role": session.get("demo_role"),
            "_value": _value,
        }

    @bp.get("/")
    def index() -> Any:
        if session.get("student_id"):
            return redirect(url_for("web.my_watches"))
        return redirect(url_for("web.demo_sign_in"))

    @bp.route("/demo/sign-in", methods=["GET", "POST"])
    def demo_sign_in() -> Any:
        if request.method == "POST":
            _verify_csrf()
            netid = request.form.get("netid", "").strip().lower()
            email = request.form.get("email", "").strip().lower()
            if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", netid):
                flash("Enter a simple demo NetID using letters, numbers, dots, underscores, or hyphens.", "error")
                return render_template("sign_in.html", netid=netid, email=email), 400
            if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                flash("Enter a valid email address for the local demo profile.", "error")
                return render_template("sign_in.html", netid=netid, email=email), 400

            student = _get_repository().get_or_create_student(netid, email)
            session.clear()
            session["student_id"] = int(_value(student, "id"))
            session["student_netid"] = netid
            session["student_email"] = email
            _csrf_token()
            flash("Local demo sign-in succeeded. This is not UTD NetID authentication.", "success")
            return redirect(url_for("web.my_watches"))

        return render_template("sign_in.html", netid="", email="")

    @bp.post("/demo/operator")
    def demo_operator_sign_in() -> Any:
        _verify_csrf()
        session.clear()
        session["demo_role"] = "operator"
        _csrf_token()
        flash("Local operator demo enabled. This does not authenticate a real operator.", "info")
        return redirect("/operator/health")

    @bp.post("/demo/sign-out")
    def demo_sign_out() -> Any:
        _verify_csrf()
        session.clear()
        flash("You signed out of the local demo.", "info")
        return redirect(url_for("web.demo_sign_in"))

    @bp.get("/watches")
    @_student_required
    def my_watches() -> Any:
        watches = _get_repository().list_watches(g.student_id)
        return render_template("watches.html", watches=watches)

    @bp.route("/watches/new", methods=["GET", "POST"])
    @_student_required
    def new_watch() -> Any:
        today = date.today()
        values = {
            "target_date": request.form.get("target_date", ""),
            "start_time": request.form.get("start_time", ""),
            "end_time": request.form.get("end_time", ""),
            "min_group_size": request.form.get("min_group_size", "1"),
        }
        if request.method == "POST":
            _verify_csrf()
            errors: list[str] = []
            try:
                target = date.fromisoformat(values["target_date"])
                if target < today or target > today + timedelta(days=7):
                    errors.append("Choose a date from today through the next seven days.")
            except ValueError:
                errors.append("Enter a valid date.")
                target = None
            try:
                start = time.fromisoformat(values["start_time"])
                end = time.fromisoformat(values["end_time"])
                if start >= end:
                    errors.append("End time must be later than start time on the same date.")
            except ValueError:
                errors.append("Enter valid start and end times.")
                start = end = None
            try:
                group_size = int(values["min_group_size"])
                if group_size <= 0:
                    errors.append("Group size must be a positive whole number.")
            except ValueError:
                errors.append("Group size must be a positive whole number.")
                group_size = 0

            if errors:
                for message in errors:
                    flash(message, "error")
                return render_template("watch_form.html", values=values, min_date=today.isoformat(), max_date=(today + timedelta(days=7)).isoformat()), 400

            try:
                _get_repository().create_watch(
                    g.student_id,
                    target.isoformat(),
                    start.strftime("%H:%M"),
                    end.strftime("%H:%M"),
                    group_size,
                )
            except (WatchLimitReached, ActiveWatchLimitReached):
                flash("You already have five Active watches. Cancel one before adding another.", "error")
                return render_template("watch_form.html", values=values, min_date=today.isoformat(), max_date=(today + timedelta(days=7)).isoformat()), 409
            flash("Watch saved. This prototype uses sample availability only.", "success")
            return redirect(url_for("web.my_watches"))

        return render_template(
            "watch_form.html",
            values=values,
            min_date=today.isoformat(),
            max_date=(today + timedelta(days=7)).isoformat(),
        )

    @bp.route("/watches/<int:watch_id>/cancel", methods=["GET", "POST"])
    @_student_required
    def cancel_watch(watch_id: int) -> Any:
        if request.method == "POST":
            _verify_csrf()
            changed = _get_repository().cancel_watch(g.student_id, watch_id)
            if changed:
                flash("Watch cancelled. Future matching alerts for it are stopped.", "success")
            else:
                flash("That Active watch was not found in your list.", "info")
            return redirect(url_for("web.my_watches"))

        watches = _get_repository().list_watches(g.student_id)
        watch = next((item for item in watches if int(_value(item, "id", -1)) == watch_id), None)
        if watch is None or str(_value(watch, "status", "")).lower() != "active":
            abort(404)
        return render_template("cancel_watch.html", watch=watch)

    return bp


# Default blueprint used by the package app factory. The repository is resolved
# from current_app.extensions when each request is handled.
bp = create_web_blueprint()


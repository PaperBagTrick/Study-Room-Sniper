"""SQLite persistence helpers for the local Study Room Sniper prototype."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import os
from pathlib import Path
import sqlite3
from typing import Iterator


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = PROJECT_ROOT / "migrations" / "001_initial_schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "study-room-sniper.sqlite3"
ACTIVE_WATCH_LIMIT = 5


class ActiveWatchLimitReached(Exception):
    """Raised when a student already has the maximum number of active watches."""


def database_path(path: str | os.PathLike[str] | None = None) -> str:
    """Return the configured database path, honoring the environment override."""
    selected = path if path is not None else os.environ.get("STUDY_ROOM_SNIPER_DB", DEFAULT_DB_PATH)
    return str(selected)


def connect(path: str | os.PathLike[str] | None = None) -> sqlite3.Connection:
    """Open a configured connection with foreign keys and named-row access enabled."""
    db_path = database_path(path)
    if db_path != ":memory:":
        Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def initialize(path: str | os.PathLike[str] | None = None) -> str:
    """Create the database schema if needed and return the selected database path."""
    db_path = database_path(path)
    if not MIGRATION_PATH.is_file():
        raise FileNotFoundError(f"Initial database migration not found: {MIGRATION_PATH}")
    schema = MIGRATION_PATH.read_text(encoding="utf-8")
    with connect(db_path) as connection:
        connection.executescript(schema)
    return db_path


@contextmanager
def transaction(
    path: str | os.PathLike[str] | None = None,
    *,
    connection: sqlite3.Connection | None = None,
    immediate: bool = True,
) -> Iterator[sqlite3.Connection]:
    """Run a transaction and commit on success or roll back on an exception.

    Pass an existing connection to compose a transaction with caller-owned work.
    Otherwise this helper opens and closes its own connection. ``BEGIN IMMEDIATE``
    serializes writes such as enforcing the per-student active-watch limit.
    """
    owns_connection = connection is None
    conn = connection if connection is not None else connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
        try:
            yield conn
        except BaseException:
            conn.rollback()
            raise
        else:
            conn.commit()
    finally:
        if owns_connection:
            conn.close()


class Repository:
    """Small application repository backed by the local SQLite database."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = database_path(path)
        initialize(self.path)

    def get_or_create_student(self, netid: str, email: str) -> dict[str, object]:
        """Find a student by verified NetID or create/update their email."""
        with transaction(self.path) as conn:
            conn.execute(
                """INSERT INTO students (netid, email) VALUES (?, ?)
                   ON CONFLICT(netid) DO UPDATE SET email = excluded.email""",
                (netid, email),
            )
            row = conn.execute(
                "SELECT id, netid, email, created_at FROM students WHERE netid = ?",
                (netid,),
            ).fetchone()
            return dict(row)

    def list_watches(self, student_id: int) -> list[dict[str, object]]:
        """Return only the given student's watches, newest first."""
        self.expire_due_watches()
        with connect(self.path) as conn:
            rows = conn.execute(
                """SELECT id, student_id, target_date, start_time, end_time,
                          min_group_size, email_enabled, push_enabled, status,
                          created_at, cancelled_at, expired_at
                   FROM watches WHERE student_id = ?
                   ORDER BY created_at DESC, id DESC""",
                (student_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def expire_due_watches(self) -> int:
        """Mark watches whose local date/time window has ended as expired."""
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M")
        with transaction(self.path) as conn:
            cursor = conn.execute(
                """UPDATE watches
                   SET status = 'expired',
                       expired_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                   WHERE status = 'active'
                     AND target_date || ' ' || end_time <= ?""",
                (now_local,),
            )
            return cursor.rowcount

    def create_watch(
        self,
        student_id: int,
        target_date: str,
        start_time: str,
        end_time: str,
        min_group_size: int,
    ) -> dict[str, object]:
        """Create an active email watch, enforcing the five-watch cap atomically."""
        with transaction(self.path) as conn:
            now_local = datetime.now().strftime("%Y-%m-%d %H:%M")
            conn.execute(
                """UPDATE watches
                   SET status = 'expired',
                       expired_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                   WHERE student_id = ? AND status = 'active'
                     AND target_date || ' ' || end_time <= ?""",
                (student_id, now_local),
            )
            active_count = conn.execute(
                "SELECT COUNT(*) FROM watches WHERE student_id = ? AND status = 'active'",
                (student_id,),
            ).fetchone()[0]
            if active_count >= ACTIVE_WATCH_LIMIT:
                raise ActiveWatchLimitReached(
                    f"A student may have at most {ACTIVE_WATCH_LIMIT} active watches."
                )
            cursor = conn.execute(
                """INSERT INTO watches
                   (student_id, target_date, start_time, end_time, min_group_size,
                    email_enabled, status)
                   VALUES (?, ?, ?, ?, ?, 1, 'active')""",
                (student_id, target_date, start_time, end_time, min_group_size),
            )
            row = conn.execute(
                """SELECT id, student_id, target_date, start_time, end_time,
                          min_group_size, email_enabled, push_enabled, status,
                          created_at, cancelled_at, expired_at
                   FROM watches WHERE id = ?""",
                (cursor.lastrowid,),
            ).fetchone()
            return dict(row)

    def cancel_watch(self, student_id: int, watch_id: int) -> dict[str, object] | None:
        """Cancel an owned active watch and return it; return None if not owned/found."""
        with transaction(self.path) as conn:
            conn.execute(
                """UPDATE watches
                   SET status = 'cancelled',
                       cancelled_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                   WHERE id = ? AND student_id = ? AND status = 'active'""",
                (watch_id, student_id),
            )
            row = conn.execute(
                """SELECT id, student_id, target_date, start_time, end_time,
                          min_group_size, email_enabled, push_enabled, status,
                          created_at, cancelled_at, expired_at
                   FROM watches WHERE id = ? AND student_id = ?""",
                (watch_id, student_id),
            ).fetchone()
            return dict(row) if row is not None else None

    def health_summary(self) -> dict[str, object]:
        """Return minimal read-cycle health for the prototype operator page."""
        with connect(self.path) as conn:
            last_success = conn.execute(
                """SELECT MAX(completed_at) FROM read_cycles
                   WHERE status = 'succeeded' AND completed_at IS NOT NULL"""
            ).fetchone()[0]
            recent = conn.execute(
                """SELECT
                     SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END),
                     COUNT(*)
                   FROM read_cycles
                   WHERE started_at >= strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-1 hour')"""
            ).fetchone()
            return {
                "last_success_at": last_success,
                "failed_last_hour": int(recent[0] or 0),
                "total_cycles_last_hour": int(recent[1] or 0),
            }


def init_app(app: object) -> None:
    """Initialize the repository extension for a Flask application."""
    config = getattr(app, "config")
    config.setdefault("DATABASE", str(DEFAULT_DB_PATH))
    extensions = getattr(app, "extensions")
    extensions["db"] = Repository(config["DATABASE"])


def get_db() -> Repository:
    """Return the current Flask app's repository extension."""
    try:
        from flask import current_app
    except ImportError as exc:
        raise RuntimeError("Flask is required to use get_db()") from exc
    repository = current_app.extensions.get("db")
    if repository is None:
        raise RuntimeError("Database extension is not initialized; call db.init_app(app)")
    return repository


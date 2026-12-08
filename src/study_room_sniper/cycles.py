"""Manual fixture-backed read cycle for the local prototype."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from .alerts import ConsoleEmailSink, build_email
from .availability import find_matches, load_fixture
from .db import Repository, get_db, transaction


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def run_fixture_cycle(repository: Repository | None = None) -> dict[str, Any]:
    """Persist one synthetic snapshot, match watches, and print simulated email.

    This is deliberately not a scheduled live reader. It uses only fixture
    records and a console sink; no library or email provider is contacted.
    """
    repo = repository or get_db()
    rooms, slots = load_fixture()
    now = _utc_timestamp()
    repo.expire_due_watches()

    with transaction(repo.path) as conn:
        cursor = conn.execute(
            """INSERT INTO read_cycles
               (started_at, status, rooms_expected, rooms_read)
               VALUES (?, 'running', ?, 0)""",
            (now, len(rooms)),
        )
        cycle_id = int(cursor.lastrowid)

    grouped: dict[int, dict[str, Any]] = defaultdict(
        lambda: {"email": "", "items": [], "display_matches": []}
    )
    claimed_items = 0
    try:
        with transaction(repo.path) as conn:
            room_ids: dict[str, int] = {}
            for room in rooms:
                conn.execute(
                    """INSERT INTO rooms (source_room_id, name, capacity, active)
                       VALUES (?, ?, ?, 1)
                       ON CONFLICT(source_room_id) DO UPDATE SET
                         name = excluded.name,
                         capacity = excluded.capacity,
                         active = 1,
                         updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')""",
                    (room["source_room_id"], room["name"], int(room["capacity"])),
                )
                stored = conn.execute(
                    "SELECT id FROM rooms WHERE source_room_id = ?",
                    (room["source_room_id"],),
                ).fetchone()
                room_ids[room["source_room_id"]] = int(stored[0])

            for slot in slots:
                conn.execute(
                    """INSERT INTO availability_slots
                       (read_cycle_id, room_id, slot_start, slot_end, is_free)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        cycle_id,
                        room_ids[str(slot["room_id"])],
                        str(slot["slot_start"]),
                        str(slot["slot_end"]),
                        int(bool(slot["is_free"])),
                    ),
                )

            conn.execute(
                """UPDATE read_cycles
                   SET status = 'succeeded', completed_at = ?, rooms_read = ?
                   WHERE id = ?""",
                (_utc_timestamp(), len(rooms), cycle_id),
            )

            watches = conn.execute(
                """SELECT watches.*, students.email
                   FROM watches JOIN students ON students.id = watches.student_id
                   WHERE watches.status = 'active'"""
            ).fetchall()
            for watch_row in watches:
                watch = dict(watch_row)
                matches = find_matches(watch, slots, rooms)
                if not matches:
                    continue

                student_id = int(watch["student_id"])
                email = str(watch["email"])
                novel: list[dict[str, Any]] = []
                for match in matches:
                    room_id = room_ids[str(match["room_source_id"])]
                    existing = conn.execute(
                        """SELECT 1 FROM alert_items
                           WHERE watch_id = ? AND room_id = ?
                             AND slot_start = ? AND slot_end = ?""",
                        (watch["id"], room_id, match["slot_start"], match["slot_end"]),
                    ).fetchone()
                    if existing is None:
                        novel.append({**match, "room_id": room_id, "watch_id": int(watch["id"])})

                if not novel:
                    continue

                alert_row = conn.execute(
                    """SELECT id FROM alerts WHERE student_id = ? AND read_cycle_id = ?""",
                    (student_id, cycle_id),
                ).fetchone()
                if alert_row is None:
                    inserted = conn.execute(
                        "INSERT INTO alerts (student_id, read_cycle_id) VALUES (?, ?)",
                        (student_id, cycle_id),
                    )
                    alert_id = int(inserted.lastrowid)
                else:
                    alert_id = int(alert_row[0])

                bucket = grouped[student_id]
                bucket["email"] = email
                for match in novel:
                    inserted_item = conn.execute(
                        """INSERT OR IGNORE INTO alert_items
                           (alert_id, watch_id, room_id, slot_start, slot_end, state)
                           VALUES (?, ?, ?, ?, ?, 'claimed')""",
                        (
                            alert_id,
                            match["watch_id"],
                            match["room_id"],
                            match["slot_start"],
                            match["slot_end"],
                        ),
                    )
                    if inserted_item.rowcount:
                        claimed_items += 1
                        bucket["items"].append(match)
                        display_key = (match["room_source_id"], match["slot_start"], match["slot_end"])
                        if all(
                            (item["room_source_id"], item["slot_start"], item["slot_end"]) != display_key
                            for item in bucket["display_matches"]
                        ):
                            bucket["display_matches"].append(match)
        
    except Exception as exc:
        with transaction(repo.path) as conn:
            conn.execute(
                """UPDATE read_cycles SET status = 'failed', completed_at = ?, error_code = ?
                   WHERE id = ?""",
                (_utc_timestamp(), type(exc).__name__, cycle_id),
            )
        raise

    sink = ConsoleEmailSink()
    for bucket in grouped.values():
        if bucket["display_matches"]:
            sink.send(build_email(bucket["email"], bucket["display_matches"]))

    return {
        "cycle_id": cycle_id,
        "source": "synthetic fixture",
        "rooms_read": len(rooms),
        "slots_observed": len(slots),
        "active_watches_checked": len(watches),
        "alert_recipients": len(sink.messages),
        "watch_slot_items_claimed": claimed_items,
        "delivery": "simulated; nothing was emailed",
    }

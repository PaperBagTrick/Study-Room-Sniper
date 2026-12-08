"""Deterministic synthetic rooms and availability for the local prototype."""

from datetime import date, datetime, time, timedelta


def load_fixture(target_date: date | None = None) -> tuple[list[dict], list[dict]]:
    """Return a small synthetic snapshot covering the 17 in-scope room count.

    The fixture date defaults to tomorrow, so it falls inside the seven-day
    watch horizon. All slot timestamps are naive local time values; replace
    them with the library's documented timezone semantics before live use.

    A few slots intentionally fail one match condition so a caller can
    demonstrate time containment, capacity, and free-status filtering.
    """
    target_date = target_date or (date.today() + timedelta(days=1))
    rooms = [
        {
            "source_room_id": f"fixture-room-{index:02d}",
            "name": f"Fixture Study Room {index:02d}",
            "capacity": (4, 6, 8)[(index - 1) % 3],
            "active": True,
        }
        for index in range(1, 18)
    ]

    def slot(room_index: int, start: time, end: time, is_free: bool = True) -> dict:
        room = rooms[room_index - 1]
        return {
            # Before persistence, this key refers to rooms.source_room_id.
            # The cycle coordinator maps it to the database room_id.
            "room_id": room["source_room_id"],
            "slot_start": datetime.combine(target_date, start).isoformat(),
            "slot_end": datetime.combine(target_date, end).isoformat(),
            "is_free": is_free,
        }

    slots = [
        slot(1, time(14, 0), time(15, 0)),       # Fits a 4-person 14:00-16:00 watch.
        slot(2, time(14, 0), time(15, 0)),       # Fits only if group size <= 6.
        slot(3, time(15, 30), time(16, 30)),     # Extends past a 14:00-16:00 watch.
        slot(4, time(13, 30), time(14, 30)),     # Starts before a 14:00-16:00 watch.
        slot(5, time(14, 0), time(15, 0), False),# Not free.
    ]
    return rooms, slots

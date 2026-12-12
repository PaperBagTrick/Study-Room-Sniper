"""Find slots that opened between two LibCal checks.

Both snapshots must come from the same source and list the room as active.
Report a slot only if its room ID, start and end match across both checks
and its status changed from unavailable to bookable.
"""

from __future__ import annotations

from .models import AvailabilitySnapshot, SlotOpening, ValidationError, _require_utc_datetime


def diff_snapshots(
    previous: AvailabilitySnapshot | None,
    current: AvailabilitySnapshot | None,
) -> tuple[SlotOpening, ...]:
    """Return newly available slots in chronological order."""
    if previous is not None and not isinstance(previous, AvailabilitySnapshot):
        raise ValidationError(
            f"previous must be AvailabilitySnapshot or None, got {type(previous).__name__}"
        )
    if current is not None and not isinstance(current, AvailabilitySnapshot):
        raise ValidationError(
            f"current must be AvailabilitySnapshot or None, got {type(current).__name__}"
        )
    if previous is None or current is None:
        return ()
    if previous.source_id != current.source_id:
        return ()
    current_time = _require_utc_datetime(current.checked_at, "current.checked_at")
    previous_time = _require_utc_datetime(previous.checked_at, "previous.checked_at")
    if current_time < previous_time:
        raise ValidationError(
            "current.checked_at must not precede previous.checked_at"
        )

    previous_slots = previous.slot_map()
    previous_rooms = previous.room_map()
    current_rooms = current.room_map()
    openings: list[SlotOpening] = []

    for key, curr_slot in current.slot_map().items():
        prev_slot = previous_slots.get(key)
        if prev_slot is None:
            continue
        if not (previous_rooms[curr_slot.room_id].active and current_rooms[curr_slot.room_id].active):
            continue
        if prev_slot.bookable is False and curr_slot.bookable is True:
            openings.append(
                SlotOpening(
                    room_id=curr_slot.room_id,
                    room_name=curr_slot.room_name,
                    capacity=curr_slot.capacity,
                    start=curr_slot.start,
                    end=curr_slot.end,
                    booking_url=curr_slot.booking_url,
                    observed_at=current.checked_at,
                    previous_checked_at=previous.checked_at,
                )
            )

    def chronological_key(opening: SlotOpening):
        room_id, start, end = opening.key
        return start, room_id, end

    openings.sort(key=chronological_key)
    return tuple(openings)

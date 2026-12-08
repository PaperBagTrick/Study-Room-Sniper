"""Build batched email alerts without contacting an email provider."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import escape
from typing import Iterable, Mapping


DEFAULT_BOOKING_URL = "https://libcal.utdallas.edu/allspaces"


@dataclass(frozen=True)
class EmailMessage:
    """Plain-text message payload for a single student and one read cycle."""

    recipient: str
    subject: str
    body: str


def _display_time(value: object) -> str:
    raw = str(value)
    try:
        parsed = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return raw
    return (
        f"{parsed.strftime('%a %b')} {parsed.day}, "
        f"{parsed.hour % 12 or 12}:{parsed.minute:02d} {parsed.strftime('%p')}"
    )


def build_email(
    student_email: str,
    matches: Iterable[Mapping[str, object]],
    booking_url: str = DEFAULT_BOOKING_URL,
) -> EmailMessage:
    """Create one plain-text message containing all matches in a batch.

    The caller supplies only matches that were rechecked and remain eligible.
    This function formats a message; it does not send or persist it.
    """
    match_list = list(matches)
    if not match_list:
        raise ValueError("cannot build an alert email without any matches")

    lines = [
        "A study room matching your watch is available.",
        "",
    ]
    for index, match in enumerate(match_list, start=1):
        room_name = str(match.get("room_name") or "Study room")
        start = _display_time(match.get("slot_start", "time unavailable"))
        end = _display_time(match.get("slot_end", "time unavailable"))
        lines.extend([
            f"{index}. {room_name}",
            f"   {start} to {end}",
        ])
        capacity = match.get("room_capacity")
        if capacity is not None:
            lines.append(f"   Capacity: {capacity}")
        lines.append("")

    lines.extend([
        "Check current availability and make any reservation on the library site:",
        booking_url,
        "",
        "This is an alert only. The room may be taken before you book it.",
    ])
    return EmailMessage(
        recipient=student_email,
        subject=f"Study room opening: {len(match_list)} matching room(s)",
        body="\n".join(lines),
    )

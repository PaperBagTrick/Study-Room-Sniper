"""Time conventions shared by the Dallas campus prototype and its fixtures."""

from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo


CAMPUS_ZONE = ZoneInfo("America/Chicago")
WATCH_HORIZON_DAYS = 7
ISO_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"
    r"(?:[Zz]|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?",
    re.ASCII,
)


def as_utc(value: str | datetime) -> datetime:
    """Interpret old naive fixture values in Dallas and preserve aware instants."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and ISO_TIMESTAMP.fullmatch(value):
        # Python 3.10's fromisoformat does not accept a trailing Z.
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value[-1] in "Zz" else value)
    else:
        raise ValueError("expected an ISO timestamp with a date and time")
    local = parsed.utcoffset() is None
    if local:
        parsed = parsed.replace(tzinfo=CAMPUS_ZONE)
    try:
        instant = parsed.astimezone(timezone.utc)
        # Some valid UTC instants would fall before year one in Dallas.
        if local or instant.year == 1:
            campus = instant.astimezone(CAMPUS_ZONE)
            if local and campus.replace(tzinfo=None) != parsed.replace(tzinfo=None):
                raise ValueError("local timestamp falls in the spring clock change")
    except OverflowError as exc:
        raise ValueError("timestamp is outside the supported date range") from exc
    return instant


def utc_stamp(value: str | datetime) -> str:
    """Use a fixed precision and offset for ordered SQLite timestamps and keys."""
    return as_utc(value).isoformat(timespec="microseconds")

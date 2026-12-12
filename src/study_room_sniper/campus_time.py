"""Time conventions shared by the Dallas campus prototype and its fixtures."""

from datetime import date, datetime, time, timezone
import re
from zoneinfo import ZoneInfo


CAMPUS_ZONE = ZoneInfo("America/Chicago")
WATCH_HORIZON_DAYS = 7
ISO_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"
    r"(?:[Zz]|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?",
    re.ASCII,
)


def repeated_hour(local: datetime) -> bool:
    """Return whether this Dallas wall time occurs twice on the same date."""
    return local.replace(fold=0).utcoffset() > local.replace(fold=1).utcoffset()


def watch_cutoff(now: datetime) -> datetime:
    """Keep watches for the repeated hour active through its second occurrence."""
    if not now.fold and repeated_hour(now):
        return now.replace(minute=0, second=0, microsecond=0)
    return now


def slot_in_window(
    start: datetime, end: datetime, target: date, earliest: time, latest: time,
) -> bool:
    """Check the whole slot against the student's Dallas wall times."""
    if start.date() != target or end.date() != target:
        return False
    if not (earliest <= start.time() <= latest and earliest <= end.time() <= latest):
        return False
    if start.astimezone(timezone.utc) >= end.astimezone(timezone.utc):
        return False
    # A slot crossing the Dallas clock reset runs up to 2 a.m. and resumes at 1 a.m.
    if start.utcoffset() > end.utcoffset():
        return earliest <= time(1) and latest >= time(2)
    return True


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

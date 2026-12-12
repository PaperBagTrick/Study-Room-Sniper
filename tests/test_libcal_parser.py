from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import unittest
from zoneinfo import ZoneInfo

from study_room_libcal import (
    AvailabilityScraper, AvailabilitySnapshot, HttpResponse, LiveSourceConfig,
    Room, Slot, ValidationError, diff_snapshots, parse_slots_json,
)


CHICAGO = ZoneInfo("America/Chicago")
ROOM = Room(101, "Room A", 4, 1, 2, "https://libcal.utdallas.edu/space/101")


def _payload(*slots: tuple[int, str, str]) -> str:
    return json.dumps(
        {"slots": [{"itemId": item, "start": start, "end": end} for item, start, end in slots]}
    )


class GridDstTests(unittest.TestCase):
    def parse(self, payload: str, **kwargs):
        return parse_slots_json(
            payload,
            [ROOM],
            checked_at=datetime(2026, 10, 30, tzinfo=timezone.utc),
            default_tz=CHICAGO,
            **kwargs,
        )

    def test_ambiguous_fall_back_slot_is_dropped_not_fatal(self) -> None:
        snapshot = self.parse(
            _payload(
                (101, "2026-11-01 00:30:00", "2026-11-01 01:00:00"),
                (101, "2026-11-01 14:00:00", "2026-11-01 14:30:00"),
            ),
            grid_response=True,
        )
        self.assertEqual(
            [slot.start.astimezone(CHICAGO).hour for slot in snapshot.slots], [14]
        )

    def test_ignored_room_at_ambiguous_time_does_not_fail_read(self) -> None:
        snapshot = self.parse(
            _payload(
                (101, "2026-11-01 14:00:00", "2026-11-01 14:30:00"),
                (999, "2026-11-01 01:00:00", "2026-11-01 01:30:00"),
            ),
            grid_response=True,
            ignored_room_ids=(999,),
        )
        self.assertEqual(len(snapshot.slots), 1)

    def test_non_grid_payload_still_rejects_ambiguous_time(self) -> None:
        with self.assertRaises(ValidationError):
            self.parse(_payload((101, "2026-11-01 01:00:00", "2026-11-01 01:30:00")))

    def test_ambiguous_grid_time_does_not_hide_other_invalid_fields(self) -> None:
        slot = {"itemId": 101, "start": "2026-11-01 01:00:00", "end": "2026-11-01 02:00:00"}
        for fields in ({"end": "invalid"}, {"className": 42}):
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                self.parse(json.dumps({"slots": [{**slot, **fields}]}), grid_response=True)

    def test_scraper_orders_reads_by_elapsed_time_across_fall_back(self) -> None:
        fixtures = Path(__file__).resolve().parents[1] / "spikes" / "S-01" / "fixtures"
        html = (fixtures / "public_rooms_page.html").read_text(encoding="utf-8")
        slots = (fixtures / "slots_cycle_1.json").read_bytes()
        scraper = AvailabilityScraper()
        first = datetime(2026, 11, 1, 1, 55, tzinfo=CHICAGO)
        second = first.replace(minute=5, fold=1)

        scraper.load_fixture(html, slots, checked_at=first)
        latest, _ = scraper.load_fixture(html, slots, checked_at=second)
        with self.assertRaises(ValidationError):
            scraper.load_fixture(html, slots, checked_at=first)
        self.assertIs(scraper.last_good_snapshot, latest)
        self.assertEqual(scraper.health().total_failed_reads, 1)

    def test_snapshot_diff_keeps_repeated_dallas_times_distinct(self) -> None:
        first = datetime(2026, 11, 1, 1, 5, tzinfo=CHICAGO)
        second = first.replace(fold=1)
        before = first.replace(minute=45)
        earlier = Slot(ROOM.room_id, ROOM.name, ROOM.capacity, first, first.replace(minute=15),
                       False, before, ROOM.booking_url)
        later = replace(earlier, start=second, end=second.replace(minute=15))
        crossing = replace(earlier, start=before, end=second)
        slots = (later, crossing, earlier)
        previous = AvailabilitySnapshot(before, (ROOM,), slots)
        current = AvailabilitySnapshot(second, (ROOM,), tuple(replace(slot, bookable=True) for slot in slots))
        self.assertEqual(len(previous.slot_map()), 3)
        self.assertEqual([o.key for o in diff_snapshots(previous, current)], [earlier.key, crossing.key, later.key])
        with self.assertRaises(ValidationError):
            diff_snapshots(current, previous)

    def test_live_confirmation_resolves_both_folds_and_checks_elapsed_time(self) -> None:
        first = (
            datetime(2026, 11, 1, 1, 5, tzinfo=CHICAGO),
            datetime(2026, 11, 1, 1, 15, tzinfo=CHICAGO),
        )
        second = tuple(value.replace(fold=1) for value in first)
        spans_change = (
            datetime(2026, 11, 1, 1, 45, tzinfo=CHICAGO),
            datetime(2026, 11, 1, 1, 5, tzinfo=CHICAGO, fold=1),
        )
        payload = _payload(*((ROOM.room_id, start.isoformat(), end.isoformat())
                             for start, end in (first, second, spans_change)))
        response = HttpResponse(200, {"Content-Type": "application/json"}, payload.encode(), "application/json")
        scraper = AvailabilityScraper(
            LiveSourceConfig(
                enabled=True, library_approved=True, slots_url="https://libcal.utdallas.edu/slots",
            ),
            transport=lambda *args: response,
        )

        slots = tuple((ROOM.room_id, start, end) for start, end in (first, second, spans_change))
        expected = frozenset((room_id, start.astimezone(timezone.utc), end.astimezone(timezone.utc))
                             for room_id, start, end in slots)
        self.assertEqual(scraper.confirm_slots_live(slots, rooms=[ROOM]), expected)
        for room_id, start, end in slots:
            with self.subTest(start=start.isoformat(), end=end.isoformat()):
                confirmation = scraper.confirm_slot_live(room_id, start, end, rooms=[ROOM])
                self.assertTrue(confirmation.confirmed_bookable)
                self.assertEqual(confirmation.start.isoformat(), start.isoformat())
                self.assertEqual(confirmation.end.isoformat(), end.isoformat())


if __name__ == "__main__":
    unittest.main()

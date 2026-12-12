# Spike S-01 · LibCal availability reader and offline replay

This experiment covers A1, A2, A6, FR-03, FR-04, FR-05, FR-14, QR-05, CON-02, ADR-02, Q1 and Q2.

The [LibCal reader](../../src/study_room_libcal) extracts rooms from `resources.push({...})` entries and checks the slot JSON. The replay reports an opening only when a previously unavailable slot becomes free. If a read fails or hits the rate limit, the reader keeps the last complete snapshot and its timestamp (C3, UC-02 turn 1a, FR-14). See the [worker guide](../../docs/availability-worker.md).

## Offline checks and replay

Run these commands from the repository root with Python 3.11 or later. They use local files and the Python standard library.

```sh
# Full S-01 unit-test suite (-B skips __pycache__ files)
python -B -m unittest discover -s spikes/S-01/tests -t spikes/S-01 -v

# Pure standard-library run without site-packages or third-party tzdata
python -B -S -m unittest discover -s spikes/S-01/tests -t spikes/S-01 -v

# Default two-cycle fixture replay (text summary)
python -B spikes/S-01/cli.py

# Export the final snapshot in the watch-service cycle import format
python -B -S spikes/S-01/cli.py --format prototype
```

The default replay compares two snapshots of three rooms. It reports one opening and prints `ReadHealth` counters without student details (FR-14, QR-06). Use `--format json` for the full report. To replay your own files, pass the saved room page to `--html` and the slot files to `--slots` in chronological order.

## Saved fixtures

The files in `fixtures/` use the McDermott LibCal format. The two snapshots cover six intervals across three rooms.

| File | Purpose |
| --- | --- |
| `fixtures/public_rooms_page.html` | Public LibCal-shaped HTML with two Group Study Rooms (`lid=3972, gid=6673`, `eid` `24501` and `24502`) and one Smart Room (`lid=4255, gid=7102`, `eid` `26810`), covering escaped titles (`\"`, `\/`, `\u2014`), nested JS literals and inert HTML comments or non-script tags. |
| `fixtures/slots_cycle_1.json` | Baseline snapshot with five offset-aware (`-06:00`) intervals across the three rooms. |
| `fixtures/slots_cycle_2.json` | Second snapshot covering all six transition cases: `unavailable -> available` (room `24501`, `10:00–10:30-06:00`, emits one opening), `available -> available`, `unavailable -> unavailable`, `unavailable -> missing`, `missing -> available` and `available -> unavailable`. |
| `fixtures/malformed_slots.json` | Checks that the parser rejects an unknown `itemId`, timestamps without offsets, an interval with `end <= start` and a `className` that isn’t a string. |

## Cycle import format

Use `cli.py --format prototype` or `AvailabilitySnapshot.to_prototype_payload()` to export the last snapshot for Flask’s `fixture-cycle --snapshot` command (C3 to C4). The export keeps the original dates. Past slots won’t appear under **Upcoming free slots**. To try a watch for tomorrow, use the [built-in demo](../../README.md#run-the-fixture-demo).

The import expects a `rooms` list and a `slots` list. Each slot’s `room_id` must match a room’s `source_room_id`.

```json
{
  "rooms": [
    {
      "source_room_id": "24501",
      "name": "MC 2.404 — \"Quiet\" Group Study (Floor 2/North)",
      "capacity": 6,
      "active": true
    }
  ],
  "slots": [
    {
      "room_id": "24501",
      "slot_start": "2026-11-10T10:00:00-06:00",
      "slot_end": "2026-11-10T10:30:00-06:00",
      "is_free": true
    }
  ]
}
```

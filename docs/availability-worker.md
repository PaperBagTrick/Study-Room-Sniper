# Availability worker

For the [class demo](../README.md#run-the-fixture-demo), run `fixture-cycle` to load sample rooms. Each run covers today and the next seven days in Dallas. McDermott Library [declined automated calendar checks](elicitation/library-q1-q2-q4.md). Use `--check` to validate the example configuration offline.

The Flask command `availability-worker` checks a configured source on a schedule (ADR-01, ADR-02, FR-03). A lock file next to the SQLite database lets only one worker run per database. The worker compares openings with active watches in Dallas time and checks each match again before recording it (FR-04, FR-05). SQLite stores one claim per watch, room and time slot to prevent duplicate alerts (FR-12, ADR-03).

If a read fails, the app keeps the last complete calendar and its original timestamp (UC-02 turn 1a, FR-14). The worker skips slots that disappear during confirmation or have already started by the time it records a match (UC-02 turn 3a). Each cycle prints a JSON summary to standard output. Add `--show-emails` to print simulated emails to standard error.

## Source configuration and inventory

Live checks require the library to approve the endpoints, room IDs, date range, hours and request rate (CON-02). The project caps all requests at 20 per rolling minute, including retries and confirmations (QR-05). Any lower limit set by the library takes precedence.

The configuration must allow enough requests for one complete read. The check counts three requests per grid source and two per JSON feed. Give each opening period a start and end date, time and UTC offset. Keep periods separate and account for finals and holidays. [Library questions Q1, Q2 and Q4](elicitation/library-q1-q2-q4.md) · [Library hours](https://library.utdallas.edu/about-the-library/contacts-hours-location/)

### Why the room counts differ

The built-in demo uses 17 sample rooms. A one-time check on 9 December 2026 found 16 spaces across three public calendars. The example configuration uses that list. The demo does not poll the library. Keep saved calendar data in a separate database so a fixture run cannot replace it.

#### Group Study Rooms (`lid=3972`, `gid=6673`)

| Room | Room ID | Seats |
| --- | --- | ---: |
| Bluebonnet (MC 3.618) | `25197` | 6 |
| Longhorn (MC 3.444) | `25203` | 4 |
| Mockingbird (MC 3.620) | `25204` | 6 |
| Prickly Pear (MC 2.520) | `25207` | 4 |
| Topaz (MC 3.236) | `25212` | 4 |
| Alamo (MC 3.442) | `29701` | 4 |
| Pinto (MC 3.614) | `135764` | 2 |
| Mesquite (MC 3.708) | `135766` | 8 |
| Honeybee (MC 3.710) | `150306` | 8 |

#### Smart Rooms (`lid=4255`, `gid=7112`)

| Room | Room ID | Seats |
| --- | --- | ---: |
| Smart Austin Room (MC 3.232) | `25196` | 10 |
| Smart Chili Room (MC 3.701) | `25198` | 4 |
| Smart Pecan Room (MC 2.514) | `25206` | 10 |
| Smart Rio Grande Room (MC 3.706) | `25209` | 10 |
| Smart Jalapeño Room (MC 3.602) | `26722` | 6 |
| Smart Armadillo Room (MC 2.512) | `26723` | 10 |

#### Other spaces

The example also includes Mindfulness (MC 2.518, 2 seats, room `140582`, `lid=16674`, `gid=35207`). P1 covers only Group Study Rooms and Smart Rooms.

P1 lists nine Group Study Rooms and eight Smart Rooms. The grid also returned temporarily unavailable rooms, including Monarch (`25205`) and Smart Tejas (`25211`). With `allow_known_room_toggles` enabled, the worker can restore known rooms when they return to the catalogue. The example excludes Purple Sage (`25199`), the One Button Studio, even if it reappears. It rejects unknown room IDs and keeps the last complete calendar when a catalogue is empty or a slot is malformed.

[LibCal index](https://libcal.utdallas.edu/) · [All rooms](https://libcal.utdallas.edu/allspaces) · [Group calendar](https://libcal.utdallas.edu/spaces?gid=6673&lid=3972) · [Smart calendar](https://libcal.utdallas.edu/spaces?gid=7112&lid=4255) · [Mindfulness calendar](https://libcal.utdallas.edu/spaces?lid=16674&gid=35207)

### Example configuration

`availability-config.example.json` has a placeholder for approval. The worker accepts it for `--check` and refuses to start polling with it. The example schedules checks 30 seconds apart. If too few requests remain for a complete read, the worker waits. This excerpt shows one source and one opening period.

```json
{
  "approval_reference": "REPLACE_WITH_LIBRARY_APPROVAL",
  "requests_per_minute": 20,
  "interval_seconds": 30,
  "open_windows": [
    {"opens": "2026-12-09T07:00:00-06:00", "closes": "2026-12-10T00:00:00-06:00"}
  ],
  "sources": [
    {
      "page_url": "https://libcal.utdallas.edu/spaces?lid=3972&gid=6673",
      "slots_url": "https://libcal.utdallas.edu/spaces/availability/grid",
      "slots_format": "libcal-grid",
      "grid_naive_local": true,
      "ignore_unlisted_grid_rooms": false,
      "allow_known_room_toggles": true,
      "ignored_room_ids": [25205],
      "room_ids": [25197, 25203, 25204, 25207, 25212, 29701, 135764, 135766, 150306]
    }
  ]
}
```

### Source formats and request budget

- `json-feed` uses an anonymous HTTPS `GET`. The response contains `{"slots": [...]}`. Each slot has an integer `itemId` and ISO `start` and `end` times with UTC offsets. A nonempty `className` marks a slot as unavailable.
- `libcal-grid` sends a read-only `POST /spaces/availability/grid` with a validated same-host `Referer` (CON-02). Two grid requests per source cover today and the next seven days, even when nobody has saved a watch. With `grid_naive_local: true`, the worker interprets times without an offset in `America/Chicago`.

The worker caches validated room catalogues for 15 minutes. It clears the cache for a source if a read fails. With `allow_known_room_toggles` enabled, the worker fetches the catalogue again when confirming a match. That request counts toward the same limit.

All sources share the request limit (ADR-02, QR-05). The worker rejects redirects and saves `Retry-After` deadlines across restarts. It checks opening hours before each request. A request that started before closing can finish afterward.

## Running and monitoring the worker

From the repository root, use the virtual environment to validate the example offline. [Environment setup](../README.md#one-time-environment-setup)

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python -m flask --app run.py availability-worker --config availability-config.example.json --check
```

```sh
# macOS / Linux
.venv/bin/python -m flask --app run.py availability-worker --config availability-config.example.json --check
```

`--once` runs one cycle during a configured opening period. In continuous mode, the worker uses `interval_seconds` to schedule checks during those periods. The [operator page](../README.md#try-a-watch-for-six-people) at `/operator/health` shows the last check, active rooms, upcoming free slots and failures in the past hour (UC-04, FR-14).

### What refreshes in the browser

After a `fixture-cycle` run, refresh **Room availability** to load the sample data. In live mode, a visible tab with auto-refresh enabled checks the local app every four seconds. The page reloads room details when rooms or openings change, a slot starts or the Dallas date changes. If the data stays the same, only the last check time changes.

## Verification evidence

**Local HTTPS test (FR-03, FR-05, FR-14, QR-05).** A local server simulated 17 rooms in two groups for one hour. With checks scheduled 90 seconds apart, the worker made 167 requests and peaked at 6 in a rolling minute. It kept the last complete calendar after a simulated HTTP 429 response, skipped a slot withdrawn before confirmation and recorded 17 distinct alert claims.

**Saved calendar test (FR-04, FR-12).** The 9 December 2026 recording contained 704 intervals for 8 Group Study Rooms and 1,104 for 6 Smart Rooms. The parser read all 1,808 intervals. After import through the Flask CLI, the test watch matched 9 slots on the first run and produced no duplicates on the second.

**Campus release.** The demo uses local profiles and simulated email. A campus release still needs approved NetID sign-in (CON-01, Q3), measured email delivery times (QR-01) and written permission to check the calendar (Q1, Q2, Q4). [Verification guide](verification.md) · [Library reservation policy](https://library.utdallas.edu/about-the-library/reserve-a-study-room/)

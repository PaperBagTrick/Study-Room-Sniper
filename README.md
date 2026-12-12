# Study Room Sniper

Study Room Sniper helps UT Dallas students find a study room at Eugene McDermott Library. Save a watch with a date, time range and group size. A slot matches if it fits entirely within that time range and the room has enough seats. Students book rooms on LibCal.

**[Start live LibCal polling](#start-live-libcal-polling)** after [installing the dependencies](#one-time-environment-setup). If you see “Fixture Study Room 02”, you’re viewing sample data. Stop the old server and follow the live steps below. Skip `fixture-cycle`.

## Choose a calendar

- **[Live LibCal polling](#start-live-libcal-polling)** checks the library calendar on a schedule and shows booking links.
- [Offline demo](#run-the-fixture-demo) loads 17 sample rooms for a repeatable walkthrough.
- [Saved calendar](#open-a-saved-calendar) displays an earlier recording. Times may be out of date.

All three options use local demo profiles. Matches appear under **My watches**. Email is simulated.

The [P1 proposal](docs/Study_Room_Sniper_P1.pdf) and [P2 design report](docs/Study_Room_Sniper_P2.pdf) describe the requirements for the full service, including campus sign-in and email delivery.

## One-time environment setup

From the repository root, create a virtual environment with Python 3.11 or later and install the dependencies.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The commands below use the virtual environment’s Python interpreter directly, so you can skip the activation step.

## Start live LibCal polling

Run the web app and worker in **two terminals** at the repository root. Flask reads the database. The worker fetches openings from LibCal and writes them to the same database. Keep both running.

### Check the LibCal worker

Use your team’s local `availability-config.json`. On a fresh clone, copy `availability-config.example.json` to `availability-config.json` and [check the sources, hours and rate](docs/availability-worker.md#source-configuration-and-inventory) before starting. The example’s last window ends **December 16, 2026 at 8 p.m. Dallas time**. Update `open_windows` for later dates.

Use only sources approved for automated checks. The [November library reply](docs/elicitation/library-q1-q2-q4.md) declined polling. If you don’t have subsequent permission, use [LibCal directly](https://libcal.utdallas.edu/allspaces) or the [offline demo](#run-the-fixture-demo).

### Run the app and worker

Stop any previous Flask server first. Use the two commands for your platform in separate terminals. Keep `live.sqlite` separate from the sample database.

```powershell
# Windows, terminal 1
$env:SRS_DATABASE = "src/instance/live.sqlite"
.\.venv\Scripts\python -m flask --app run.py run
```

```powershell
# Windows, terminal 2
$env:SRS_DATABASE = "src/instance/live.sqlite"
.\.venv\Scripts\python -m flask --app run.py availability-worker --config availability-config.json
```

```sh
# macOS / Linux, terminal 1
SRS_DATABASE=src/instance/live.sqlite .venv/bin/python -m flask --app run.py run
```

```sh
# macOS / Linux, terminal 2
SRS_DATABASE=src/instance/live.sqlite .venv/bin/python -m flask --app run.py availability-worker --config availability-config.json
```

Add `--once` to the worker command for a single check during opening hours. Otherwise it runs on the configured schedule. The example interval is 30 seconds. In live mode, **Auto-refresh openings** checks the local app every four seconds while the tab is visible. Only the worker contacts LibCal.

### Verify the first live check

Open [Room availability](http://127.0.0.1:5000/availability). If prompted, sign in with `student-demo` and `student@example.test`. After the worker completes its first successful check, refresh the page. Look for **Live LibCal** and confirm that **Last check** advances. A saved calendar can still show the badge after the worker stops.

If the list stays empty, check the worker output, the opening hours and both database paths. Adding `--check` to the worker command validates the configuration offline and exits without fetching rooms.

## Run the fixture demo

Open two terminals at the repository root. Both must use the same SQLite file. For a fresh walkthrough, choose a new filename in both terminals. This demo works offline.

### Start the app in the first terminal

```powershell
# Windows (PowerShell)
$env:SRS_DATABASE = "src/instance/fixture-demo.sqlite"
.\.venv\Scripts\python -m flask --app run.py run
```

```sh
# macOS / Linux
export SRS_DATABASE=src/instance/fixture-demo.sqlite
.venv/bin/python -m flask --app run.py run
```

### Load the sample rooms in the second terminal

```powershell
# Windows (PowerShell)
$env:SRS_DATABASE = "src/instance/fixture-demo.sqlite"
.\.venv\Scripts\python -m flask --app run.py fixture-cycle
```

```sh
# macOS / Linux
SRS_DATABASE=src/instance/fixture-demo.sqlite .venv/bin/python -m flask --app run.py fixture-cycle
```

### Try a watch for six people

1. Open [the local app](http://127.0.0.1:5000) and sign in with `student-demo` and `student@example.test`.
2. In **Room availability**, choose **Tomorrow**. The built-in demo lists 17 rooms and four free slots for tomorrow. **All dates** covers today and the next seven days in Dallas.
3. Select **New watch**. Choose tomorrow from 2 to 3 p.m. Central and enter `6` for **Minimum group size**.
4. Select **Check matching slots**. Only **Fixture Study Room 02** fits. Select **Save watch**.
5. In the second terminal, repeat the `fixture-cycle` command. Look for one simulated email, then refresh **My watches** to see the match.
6. Run the same command again. The result should show `"watch_slot_items_claimed": 0` because the watch already matched that slot.
7. Cancel the watch and sign out. Select **Enter operator demo** to see when the app last checked availability and how many rooms it found.

If the page is empty, check that both terminals use the same database, then refresh the page. The app and worker look for `SRS_DATABASE` first, then `STUDY_ROOM_SNIPER_DB`. If neither is set, they use `src/instance/study-room-sniper.sqlite`.

**Why are there 28 openings?** After today’s sample slots have started, **All dates** shows four openings per day for the next seven days. That’s 28 time slots across four rooms. The inventory still lists 17 rooms.

## Open a saved calendar

If you already have a local Study Room Sniper database, stop Flask and point it at that file. Replace the example path below with the path to your **existing file**. A new path creates an empty database. Skip the sample loading step.

```powershell
# Windows (PowerShell)
$env:SRS_DATABASE = "src/instance/recorded.sqlite"
if (Test-Path -LiteralPath $env:SRS_DATABASE -PathType Leaf) {
    .\.venv\Scripts\python -m flask --app run.py run
} else {
    Write-Error "Set SRS_DATABASE to an existing calendar file."
}
```

```sh
# macOS / Linux
export SRS_DATABASE=src/instance/recorded.sqlite
if [ -f "$SRS_DATABASE" ]; then
    .venv/bin/python -m flask --app run.py run
else
    echo "Set SRS_DATABASE to an existing calendar file." >&2
fi
```

Open [Room availability](http://127.0.0.1:5000/availability) and check **Last check**. A database can still show the **Live LibCal** badge from an earlier read. The timestamp tells you how old it is. The [16-room calendar](docs/availability-worker.md#why-the-room-counts-differ) came from a previous read. A fresh clone does not include that database.

### Import a JSON snapshot

If you have an [S-01 prototype export](spikes/S-01/README.md#cycle-import-format), save it as `src/instance/calendar.json` (create the folder if needed). Stop Flask, then run these commands in one terminal using a separate replay database.

```powershell
# Windows (PowerShell)
$env:SRS_DATABASE = "src/instance/replay.sqlite"
.\.venv\Scripts\python -m flask --app run.py fixture-cycle --snapshot src/instance/calendar.json
.\.venv\Scripts\python -m flask --app run.py run
```

```sh
# macOS / Linux
export SRS_DATABASE=src/instance/replay.sqlite
.venv/bin/python -m flask --app run.py fixture-cycle --snapshot src/instance/calendar.json
.venv/bin/python -m flask --app run.py run
```

The app labels JSON replays **Fixture** and keeps the original dates. Past slots won’t appear under **Upcoming free slots**.

## Verification checks

Run the app, database and worker tests from the repository root.

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python -B -m unittest discover -s tests -t .
```

```sh
# macOS / Linux
.venv/bin/python -B -m unittest discover -s tests -t .
```

The [LibCal parser and replay tests](spikes/S-01/README.md) use only the Python 3.11 standard library. Use `python3` if that's the command you used for setup.

```sh
python -B -S -m unittest discover -s spikes/S-01/tests -t spikes/S-01
```

## Reproducing the P2 polling replay

The P2 replay simulates 24 hours with 17 rooms and 200 active watches. It checks that the reader stays within 20 requests per rolling minute (QR-05) and checks each room at least once every 120 seconds (FR-03).

```sh
python docs/spikes/availability/replay.py
```

With a simulated email delay of 5 seconds, all 100 alerts met the 180-second target (QR-01). With a 90-second delay, 87 met it. See the [experiment notes](docs/spikes/availability/README.md) and [recorded results](docs/spikes/availability/result.json).

## Specification and design index

- [Requirements](docs/requirements.md), [constraints](docs/constraints.md) and [verification guide](docs/verification.md)
- [Use cases](docs/analysis.md), [architecture](docs/architecture.md), [design decisions](docs/decisions.md) and [traceability](docs/traceability.md)
- [Revision log](docs/records.md), [library and OIT replies](docs/elicitation/README.md) and [P2 plan for P3](docs/plan.md)

## Course and workflow

CE/CS/SE 3354 Software Engineering, Fall 2026 · Team 4, Section 003 · Prof. Sekir.

Alexander Eng, Arshan Khimani, Lee Baillard, Mayand Dhami, Henry McGahan and Isaam Memon.

Work on a `type/description` branch. Start each commit message with its GitHub issue number and ask an independent teammate to review the pull request before merging to `main`. To change a P1 requirement, open a `change-request` issue under the [working agreement](docs/plan.md).

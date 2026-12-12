# Study Room Sniper

Study Room Sniper helps UT Dallas students find a study room at Eugene McDermott Library. Save a watch with a date, time range and group size. A slot matches if it fits entirely within that time range and the room has enough seats. Students book rooms on LibCal.

The class demo runs locally with sample rooms and a made-up student profile. Alerts appear in the terminal and matches appear under **My watches**. The demo sends no email. McDermott Library [declined automated calendar checks](docs/elicitation/library-q1-q2-q4.md), so the demo runs offline.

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

## Run the fixture demo

Open two terminals at the repository root. Both must use the same SQLite file. For a fresh walkthrough, choose a new filename in both terminals. Keep any saved calendar in a separate database because `fixture-cycle` loads the built-in sample rooms by default.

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

The [worker guide](docs/availability-worker.md) explains how to check the configuration offline and why the recorded calendar has a different room count.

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

# Study Room Sniper — Build Guide

## 1. Core Objective

Study Room Sniper lets an enrolled UT Dallas student save a date, time window, and minimum group size for a McDermott Library study room, then emails the student when a matching free slot is confirmed. The student books on the library site; this system never creates or changes a reservation. Done means the MUST acceptance criteria in `docs/requirements.md` pass, the library and OIT integrations are approved, and the service meets its privacy, accessibility, traffic, latency, and zero-cost constraints.

**Prototype status:** `Alex-Test-1` now contains a local Flask/SQLite prototype with synthetic availability, local demo identities, a console-only email sink, and a manual fixture-cycle command. It does not implement live LibCal reads, UTD SSO, real email, or a recurring scheduler. The production recommendations below remain future design choices.

## 2. MVP Scope (Strict)

### Must have

- Responsive, server-rendered web pages for sign-in, creating a watch, listing the owner's watches, and cancelling an Active watch.
- NetID-only student authentication; derive the owner from the verified identity response, never from a client-supplied owner ID.
- Validate a date within the next seven days, a valid start/end window, and a positive whole-number group size.
- Enforce at most five Active watches per student atomically.
- Keep the watch Active after an alert; mark it Expired after its end time and stop matching it.
- Maintain a room inventory and poll approved availability for the 17 in-scope rooms. Share reads across watches and enforce one service-wide rolling limit of 20 requests per 60 seconds, including confirmations and retries.
- Match only free slots on the requested date, wholly within the watch window, with listed room capacity at least the requested group size.
- Reconfirm a candidate immediately before dispatch; suppress it if it is no longer free or the read is unavailable.
- Email confirmed matches, grouped into one message per student per read cycle; include room name, slot start/end, and a link to the library booking page.
- Persist each watch/slot alert claim and channel outcome so a restart does not cause duplicate alerts. Recheck watch status and window before dispatch; retry only definite rejection, at most three times within five minutes.
- Provide a minimal operator-only read-health view: last successful complete cycle and failed reads in the preceding hour.
- Use accessible forms and status messages; meet WCAG 2.2 AA pending Q6 confirmation.
- Use synthetic fixtures and a stub library/email sink until live integrations are approved.
- Meet QR-01 through QR-06 and CON-01 through CON-03 before calling the MVP done. A simulated pass is not evidence of live provider acceptance.

### Out of Scope

- Booking, changing, extending, or cancelling a library reservation; collecting library credentials.
- Other libraries, other rooms, the One Button Studio, SMS, native apps, room recommendations, or availability prediction.
- Browser push in the initial release until QR-06, endpoint/key retention, consent, and deletion rules are resolved. Email remains the required channel.
- Multi-service architecture, Kubernetes, queues, a separate frontend SPA, and client-side polling.
- Live polling before written library approval of source, rate, and backoff rules; live NetID before OIT approval.
- Treating an alert as a reservation or guaranteeing that a slot is still available when the student follows the link.

## 3. Tech Stack

The table describes the recommended target stack. The current fixture-only prototype uses SQLite and does not require a PostgreSQL server or driver.

| Layer | Choice | Justification |
|---|---|---|
| Language/runtime | Python 3.10+ | The repository's availability replay already runs on Python 3.10+, and a single process can serve pages and run the reader. |
| Web application | Flask | It provides a small conventional server-rendered web app for watch and operator flows without a frontend framework. |
| HTML rendering | Jinja templates included with Flask | Server-rendered forms and status pages meet the responsive web requirement without a separate client application. |
| Persistent database | PostgreSQL | Transactions and uniqueness constraints protect watch caps and durable alert claims across worker restarts; P2 hosting notes already select managed PostgreSQL. |
| PostgreSQL driver | psycopg | The app needs a direct, standard Python connection to PostgreSQL for transactions and migrations. |
| Schema changes | SQL migration files applied with a small project script | Explicit SQL keeps the small schema reviewable and avoids an ORM abstraction not required by the project. |
| Styling | Plain CSS | Responsive and accessible pages do not require a CSS framework. |
| Identity | OIT-approved NetID protocol and claims; adapter boundary only until Q3 closes | FR-02 and CON-01 require NetID, but the repository has no approved protocol, registration, or claims. |
| Library integration | One read-only HTTP adapter using Python's standard `urllib` unless Q1 specifies another supported interface | CON-02 permits reads only, and the source format remains unknown. |
| Email integration | Thin adapter to a zero-cost provider selected after quota and acceptance checks | FR-06 requires email, while the P2 notes show the candidate free quota may be too small. |
| Scheduler | Cloudflare Cron Trigger calling one authenticated application cycle endpoint every two minutes, subject to current quota/terms review | The P2 free-tier note selects this to keep a sleeping app host awake and meet FR-03; the trigger does not own the library request budget. |
| Hosting | One free application host plus managed PostgreSQL, selected only after current free-tier verification | CON-03 requires zero cost, and the P2 notes propose a single app deployment with a managed database. |
| Tests | Python `unittest` and standard-library test fixtures | Acceptance checks need deterministic stubs and an advanceable clock, which can be built without another test dependency. |

**Dependency rule:** keep the runtime to Flask, psycopg, and the approved identity/email client libraries only if the chosen providers require them. Do not add an ORM, task queue, frontend framework, or general-purpose integration layer without a requirement that needs it.

## 4. System Architecture & Data Model

### Component flow

```text
Student browser
   | HTTPS: sign in, create/list/cancel watches
   v
Flask modular monolith -----------------------> OIT NetID SSO
   | Watch service / ownership / validation
   | Matcher <------ latest complete snapshot
   |   | confirm candidate through shared reader
   |   v
   | Read-cycle coordinator + global 20 req/min limiter ---> Approved read-only library source
   |   |                                                <--- room/slot/capacity data
   |   +--> Alert dispatcher ---------------------------> Email provider
   |   |                                                   |
   |   +--> Operator health page                         Student inbox
   | 
   +------ one transaction-bound PostgreSQL database
             watches, rooms, cycles, observed slots,
             alert items, per-channel attempts

Cloudflare scheduled trigger -- authenticated POST /internal/cycle --> Flask cycle coordinator
Student follows email link -------------------------------------------> Library booking page
```

- One deployable contains web routes and cycle processing. One scheduler and one limiter own all library traffic.
- Browser requests read stored data; they never trigger a library poll.
- The cycle is all-or-nothing for matching: reject malformed/incomplete reads, record the failed cycle, retain the last successful snapshot, and do not alert from partial data.
- The library adapter exposes approved GET/read operations only. Booking remains in the student's browser.
- Store only NetID, email, and watch data as personal data. Keep provider secrets outside the database; keep raw identity claims, IP addresses, names, and message bodies out of logs.

### Database tables

Use PostgreSQL timestamps in UTC. Store the student's requested local date and wall-clock time separately; the library timezone and daylight-saving interpretation must be confirmed before live matching. Use foreign keys and database constraints. Names below are the proposed implementation schema; reconcile with the library's stable identifiers once Q1 closes.

| Table | Fields and constraints |
|---|---|
| `students` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `netid TEXT NOT NULL UNIQUE`; `email TEXT NOT NULL`; `created_at TIMESTAMPTZ NOT NULL`. No password or library credential. |
| `rooms` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `source_room_id TEXT NOT NULL UNIQUE`; `name TEXT NOT NULL`; `capacity INTEGER NOT NULL CHECK (capacity > 0)`; `active BOOLEAN NOT NULL DEFAULT TRUE`; `updated_at TIMESTAMPTZ NOT NULL`. |
| `watches` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `student_id BIGINT NOT NULL REFERENCES students(id)`; `target_date DATE NOT NULL`; `start_time TIME NOT NULL`; `end_time TIME NOT NULL`; `min_group_size INTEGER NOT NULL CHECK (min_group_size > 0)`; `email_enabled BOOLEAN NOT NULL DEFAULT TRUE`; `push_enabled BOOLEAN NOT NULL DEFAULT FALSE`; `status TEXT NOT NULL CHECK (status IN ('active','cancelled','expired'))`; `created_at TIMESTAMPTZ NOT NULL`; `cancelled_at TIMESTAMPTZ`; `expired_at TIMESTAMPTZ`; require `end_time > start_time`. Add an index on `(student_id, status)`. Enforce the five-active-watch limit in a transaction that locks the student row. |
| `read_cycles` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `started_at TIMESTAMPTZ NOT NULL`; `completed_at TIMESTAMPTZ`; `status TEXT NOT NULL CHECK (status IN ('running','succeeded','failed'))`; `rooms_expected INTEGER NOT NULL`; `rooms_read INTEGER NOT NULL DEFAULT 0`; `error_code TEXT`. Never place student data or response payloads in the error field. |
| `availability_slots` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `read_cycle_id BIGINT NOT NULL REFERENCES read_cycles(id) ON DELETE CASCADE`; `room_id BIGINT NOT NULL REFERENCES rooms(id)`; `slot_start TIMESTAMPTZ NOT NULL`; `slot_end TIMESTAMPTZ NOT NULL`; `is_free BOOLEAN NOT NULL`; require `slot_end > slot_start`; unique `(read_cycle_id, room_id, slot_start, slot_end)`. Add lookup index `(room_id, slot_start, slot_end)`. |
| `alerts` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `student_id BIGINT NOT NULL REFERENCES students(id)`; `read_cycle_id BIGINT NOT NULL REFERENCES read_cycles(id)`; `created_at TIMESTAMPTZ NOT NULL`. One logical alert groups a student's confirmed items for a cycle; unique `(student_id, read_cycle_id)`. |
| `alert_items` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `alert_id BIGINT NOT NULL REFERENCES alerts(id)`; `watch_id BIGINT NOT NULL REFERENCES watches(id)`; `room_id BIGINT NOT NULL REFERENCES rooms(id)`; `slot_start TIMESTAMPTZ NOT NULL`; `slot_end TIMESTAMPTZ NOT NULL`; `state TEXT NOT NULL CHECK (state IN ('pending','claimed','suppressed'))`; `created_at TIMESTAMPTZ NOT NULL`; unique `(watch_id, room_id, slot_start, slot_end)`. This is the durable deduplication key across cycles. |
| `delivery_attempts` | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`; `alert_id BIGINT NOT NULL REFERENCES alerts(id)`; `channel TEXT NOT NULL CHECK (channel IN ('email','push'))`; `attempt_number SMALLINT NOT NULL CHECK (attempt_number BETWEEN 1 AND 3)`; `status TEXT NOT NULL CHECK (status IN ('pending','accepted','rejected','unknown'))`; `attempted_at TIMESTAMPTZ NOT NULL`; `finished_at TIMESTAMPTZ`; `provider_receipt TEXT`; unique `(alert_id, channel, attempt_number)`. Do not persist message bodies, push endpoints, or keys in v1. |

**Schema notes**

- Keep historical watches and alert records so cancellations, expiry, retries, and restart recovery are auditable.
- Only successful complete cycles supply the current matching snapshot. Expiry runs independently of library opening hours.
- The proposed `alert_items` key follows ADR-03's room ID plus normalized slot bounds. If library IDs/boundaries are unstable, stop before live alerts and revise the key.
- Push fields are a gated placeholder for FR-08. Do not enable push or store endpoints until QR-06 is resolved; amend this schema through an explicit privacy decision if endpoints are allowed.
- The exact provider receipt type, email suppression rules, retention period, and student row creation timing remain implementation decisions to confirm.

## 5. Directory Structure

```text
study-room-sniper/
├── PROJECT_GUIDE.md
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── migrations/
│   ├── 001_initial_schema.sql
│   └── README.md
├── src/
│   └── study_room_sniper/
│       ├── __init__.py
│       ├── config.py
│       ├── db.py
│       ├── auth/
│       │   ├── routes.py
│       │   └── netid_adapter.py
│       ├── watches/
│       │   ├── routes.py
│       │   └── service.py
│       ├── availability/
│       │   ├── client.py
│       │   ├── cycle.py
│       │   ├── limiter.py
│       │   └── matcher.py
│       ├── alerts/
│       │   ├── dispatcher.py
│       │   └── email_adapter.py
│       ├── health/
│       │   └── routes.py
│       ├── templates/
│       │   ├── base.html
│       │   ├── watches.html
│       │   ├── watch_form.html
│       │   └── health.html
│       └── static/
│           └── app.css
├── scripts/
│   ├── migrate.py
│   └── seed_rooms.py
├── tests/
│   ├── fixtures/
│   ├── test_watches.py
│   ├── test_matching.py
│   ├── test_cycles.py
│   ├── test_delivery.py
│   └── test_ownership.py
└── docs/
    └── (existing specifications, elicitation, and spike files)
```

- Keep the current `docs/` tree and replay intact; this is a target organization for application code, not a request to move existing material.
- Do not create provider-specific files until that provider is approved. Add only the required adapter and config when chosen.

## 6. Step-by-Step Build Order

Each step must pass its verification before proceeding. Do not enable live library reads or real student email until the stated approval gates are satisfied.

1. **Preserve and identify the repository.** The project already has Git history; do not run `git init` over it. For a genuinely new checkout only, initialize Git and use the documented issue-first commit and review workflow.  
   **Verify:** `git status` shows the expected branch and no unrelated changes; `git log` contains existing project history.
2. **Close external gates or define a fixture-only build.** Record Q1/Q2 library source, permission, rate, and backoff; Q3 NetID registration and claims; Q4 meaning of bookable; Q6 accessibility guidance; and current free-tier quotas/provider terms. Until resolved, implement adapters against fixtures only.  
   **Verify:** dated, de-identified decisions are committed; no code path can poll the live library without an explicit approved configuration.
3. **Create the minimal Python package and configuration.** Add Flask app factory, environment-based configuration, `.env.example`, secret exclusions in `.gitignore`, and a health route.  
   **Verify:** the app starts locally, serves its health page, and fails fast when required configuration is missing.
4. **Create PostgreSQL schema and migration runner.** Add the tables above, foreign keys, checks, and unique indexes. Configure one managed PostgreSQL instance only after cost and retention review.  
   **Verify:** a clean database migrates successfully; invalid watch values and duplicate alert-item keys are rejected by PostgreSQL.
5. **Implement identity boundary.** Integrate only the OIT-approved NetID flow; derive the student from the verified subject and map only permitted NetID/email claims. Use synthetic principals before OIT approval.  
   **Verify:** signed-out create/list/cancel are blocked; two synthetic owners cannot read or cancel one another's watches; logs contain no identity tokens or raw claims.
6. **Implement watch workflows.** Build create/list/cancel pages, validation, confirmation, ownership filters, and transactional five-watch limit.  
   **Verify:** FR-01, FR-02, FR-09, FR-10, FR-11, and FR-13 acceptance scenarios pass, including two simultaneous creates for the fifth place.
7. **Implement the fixture availability adapter and cycle coordinator.** Parse normalized rooms/slots, record complete and failed cycles, preserve the last successful snapshot, and add one shared rolling-minute limiter for polls, confirmations, and retries.  
   **Verify:** controlled fixtures show every in-scope room within 120 seconds and no rolling 60-second window above 20 requests; malformed/partial input creates a failed cycle and no matches.
8. **Implement matching and durable claims.** Match by date, fully contained interval, free status, and room capacity. Reconfirm candidates; claim each watch/room/start/end pair once; recheck watch status before handoff.  
   **Verify:** fitting controls match; wrong date, partial overlap, undersized room, disappeared slot, cancelled watch, and repeated slot do not produce an invalid or duplicate claim.
9. **Implement email dispatch.** Select a zero-cost provider only after testing current quota, delivery acceptance timestamps, failure semantics, and idempotency/receipt support. Persist pending before handoff and per-channel outcome after response.  
   **Verify:** batched messages contain all and only the owner's confirmed slots, correct details/link, and a test sink records acceptance; restart and retry scenarios never duplicate an accepted email.
10. **Implement operator health and privacy review.** Show last successful complete cycle and rolling one-hour failed-read count behind operator authorization. Review full database exports and logs against QR-06.  
    **Verify:** a ten-minute stub outage freezes last success and increases the failure count; recovery and one-hour aging work; exports contain only allowed student personal data.
11. **Complete accessibility and user acceptance.** Review each UC-01/UC-03 screen against WCAG 2.2 AA, keyboard and screen-reader flows, and the timed first-use study.  
    **Verify:** no serious/critical automated findings, complete manual walkthrough, and at least 9 of 10 first-time students create a watch in under 90 seconds.
12. **Measure integrated performance and traffic.** Run 200 active watches and 100 controlled openings through full-cycle batching, reconfirmation, dispatch, and actual email-service acceptance. Include source latency and provider quota.  
    **Verify:** at least 95/100 accepted within 180 seconds; no rolling 60-second library request count above 20; each room read gap at most 120 seconds while open.
13. **Run the sustained availability trial.** Deploy a candidate build, probe every five minutes during library open hours for 14 consecutive days, and count missing probes as failures.  
    **Verify:** at least 99% successful scheduled probes and documented evidence of recovery after host restarts.
14. **Deploy.** Configure one web/worker application, managed PostgreSQL, secrets, TLS, operator access, and the authenticated two-minute scheduler trigger. Keep the library adapter in fixture mode unless Q1/Q2 approvals are recorded. Set provider quotas to stop at zero cost; do not permit paid overage.  
    **Verify:** production smoke checks pass; the trigger is authenticated and idempotent; logs show one limiter governing all library traffic; billing/quota configuration confirms no charge; rollback restores the previous release and schema-compatible state.

## 7. Conflicts & Gaps

### Conflicts to resolve explicitly

- **Storage and deployment mismatch:** `docs/architecture.md` describes a private local database file, while `docs/p2/free-tier-notes.md` recommends hosted PostgreSQL on Supabase with a Render application and Cloudflare scheduled trigger. Use one PostgreSQL database for a deployable monolith, but the team must reconcile the deployment diagram and verify current provider terms before selecting services.
- **Scheduler mismatch:** the architecture report says one background reader in the application; the free-tier note adds an external Cloudflare trigger because the proposed app host may sleep. Preserve one cycle coordinator and one request limiter; the external trigger should only invoke that coordinator.
- **Push versus privacy allowance:** FR-08 allows optional push, but QR-06 permits only NetID, email, and watches while push normally requires endpoint/key storage. Push is gated pending privacy approval or a formally approved requirement change.
- **Strict privacy versus operational data:** QR-06 allows watches as the only other student data; the proposed durable alert items reference watches and slots. Keep slot/claim records minimal, avoid storing payloads and endpoints, and decide whether alert metadata is permitted under the watch-data allowance before production.
- **Source/repository evolution:** P2's elicitation notes, spike reports, and requirements all say live source/rate approval is pending. A later free-tier note closes only hosting risk R6; it does not close library permission or feasibility.

### Open questions and missing implementation detail

- Q1/Q2: approved anonymous availability source, data horizon per response, stable room and slot identifiers, capacity source, cache behavior, allowed rate, and backoff.
- Q3: OIT-approved SSO registration/protocol, enrollment assurance, released claims, and student account mapping.
- Q4: whether a free slot is eligible for this particular student given reservation limits; current interim behavior means free plus sufficient capacity, with the library making final eligibility decisions.
- Q5: survey outcome for tolerable alert delay, active-watch count, channel choice, and whether a watch continues after an alert.
- Q6: campus accessibility guidance and participant-based keyboard/screen-reader evidence.
- Provider choice and measured email acceptance/quota: the P2 notes flag a 100-email/day candidate cap that can fail the stated load; the slow-sink spike met the 180-second target for only 87 of 100 openings.
- The recorded replay is synthetic: it exercises 17 rooms and 200 watches, but does not establish a live feed, full-cycle email batching, real provider acceptance, restart recovery, NetID, usability, or accessibility.
- The target stack, data model, and directory tree in this guide are recommendations, not production decisions. A local fixture-backed prototype now exists; live integrations, recurring scheduling, and deployment configuration remain unimplemented.
- The P1 PDF is the original baseline; P2 retains the FR/QR/CON IDs and adds architecture and verification detail. If source text differs, use the P1/P2 requirement IDs and record any approved change through the documented change-control process.


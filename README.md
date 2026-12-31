# ConferenceIQ – Intelligent Conference Scheduling Platform

ConferenceIQ stores the sessions, speakers, rooms and time slots of a conference and schedules every
session into a room and a time slot. It uses two genuinely different algorithms, checks every result
with a separate validator, and shows, compares and exports the schedules in a React dashboard.

## Problem statement

Organizers must place every session in exactly one room and time slot. A valid schedule respects these
hard constraints:

- no room hosts two sessions at once
- no speaker presents two sessions at once
- rooms are large enough for the expected attendance
- speakers and rooms are available
- prerequisites finish before their dependents start
- sessions fit their slot

Within those rules it should also honour preferences: preferred slots and rooms, comfortable room fit,
popular talks not clashing, and balanced room usage. Doing this by hand is error-prone, and a tool
that only claims a schedule is valid cannot be trusted.

## Features

- **Data management.** CRUD with search and filters for sessions, speakers (with availability and
  max sessions), rooms (with capacity, equipment and availability) and time slots. All of it is stored
  in SQLite and validated at the API.
- **Two scheduling algorithms** in `backend/engine/`:
  - **A, Greedy:** constraint-aware, single pass in prerequisite order, never revises a placement.
  - **B, Backtracking:** MRV (most-constrained-first) ordering, forward checking, pre-search
    propagation and branch-and-bound on the preference score, with time and node limits.
- **Honest outcome statuses.** Backtracking reports one of:
  - `optimal`: a complete schedule, and the search was exhausted
  - `feasible`: a complete schedule, but a limit stopped the search, so optimality isn't claimed
  - `limit_reached`: a limit hit before any complete schedule was found
  - `infeasible`: proven impossible

  Greedy reports `feasible` or `partial`.
- **Transparent scoring.** Each component has a published weight, every session gets a score
  breakdown, and the total is also normalized to 0–100.
- **Independent validator** (`backend/validator/`). It imports nothing from the engine (an AST test
  enforces this), recomputes time overlaps from dates and times, and reports 13 error codes with
  explanations.
- **Dashboard pages:** Dashboard, Sessions, Speakers, Rooms, Schedule Builder (run, compare, apply,
  load datasets), Timetable (rooms × slots grid with conflict highlighting from the validator),
  Validation, and Analytics (Recharts charts).
- **Exports:** CSV, JSON, and a printable timetable (`/timetable/print`), all built from the
  database.
- **Datasets:**
  - a reproducible primary dataset: 24 sessions, 12 speakers, 4 rooms, 6 slots over 2 days, seed 42
  - benchmark datasets: `greedy_trap`, `tight_capacity`, `prerequisite_chain`,
    `impossible_capacity`, `impossible_overload`, `impossible_speaker`, `empty`

## Architecture

```mermaid
flowchart LR
  UI[React SPA<br/>Vite + Tailwind + Recharts] -->|Axios /api/v1<br/>Vite dev proxy| API[FastAPI routers]
  API --> SVC[Service layer<br/>transactions, logging]
  SVC --> DB[(SQLite via SQLAlchemy)]
  SVC --> ADP[app/adapter.py<br/>ORM → plain data]
  ADP --> ENG[engine/<br/>scoring · greedy · backtracking · datasets]
  ADP --> VAL[validator/<br/>no engine imports]
  ENG --> RUN[ScheduleRun + assignments]
  RUN --> VAL
  SVC --> EXP[Exports CSV / JSON / print]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for module boundaries, algorithm designs and scoring weights.

```
backend/   app/ (config, db, models, schemas, routers, services, adapter) · engine/ · validator/ · tests/ · scripts/
frontend/  src/ (api, components, hooks, pages, types, test)
```

## Installation

Tested on Windows 10/11 with Python 3.14.7, Node 24.19.0 and npm 11.17.0 (see
[ENVIRONMENT.md](ENVIRONMENT.md)). Under PowerShell's default `Restricted` execution policy, use
`npm.cmd` instead of `npm`.

**Backend (Windows PowerShell)**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env      # optional; defaults are fine
```

**Backend (macOS/Linux)**
```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && cp .env.example .env
```

**Frontend**
```powershell
cd frontend
npm.cmd install        # macOS/Linux: npm install
```

## Running

Run the backend and frontend in two separate terminals:

```powershell
# Terminal 1: API on http://127.0.0.1:8000 (Swagger UI at /docs)
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: UI on http://127.0.0.1:5173 (proxies /api to the backend)
cd frontend
npm.cmd run dev
```

On first start, an empty database is seeded with the primary dataset. Open the UI, go to
**Schedule Builder**, then click **Compare both algorithms** or **Generate schedule**.

Configuration comes from environment variables or `backend/.env`. ConferenceIQ needs no secrets.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./conferenceiq.db` | SQLAlchemy URL |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed browser origins |
| `LOG_LEVEL` | `INFO` | Logging level |
| `SCHEDULER_TIME_LIMIT_S` | `10` | Default backtracking time limit |
| `SCHEDULER_NODE_LIMIT` | `200000` | Default backtracking node limit |
| `SEED_ON_STARTUP` | `true` | Seed the primary dataset if the database is empty |

## Screenshots

All captured from the running app by `backend/scripts/screenshots.py` (Microsoft Edge, headless).

### Timetable
![Timetable](docs/screenshots/timetable.png)

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Schedule Builder: algorithm comparison
![Schedule Builder](docs/screenshots/builder.png)

### Benchmark: greedy gets stuck, backtracking does not
![Greedy trap](docs/screenshots/benchmark-greedy-trap.png)

### Validation
![Validation](docs/screenshots/validation.png)

### Analytics
![Analytics](docs/screenshots/analytics.png)

### Sessions, Speakers, Rooms
![Sessions](docs/screenshots/sessions.png)
![Speakers](docs/screenshots/speakers.png)
![Rooms](docs/screenshots/rooms.png)

Also in `docs/screenshots/`: the print view and tablet and mobile layouts.

## Two-minute demo

1. **Schedule Builder:** load `primary` (24 sessions), then **Compare both algorithms**. Greedy places
   22, backtracking places 24.
2. **Generate schedule** with backtracking, then open **Timetable**. Filter by speaker or room.
3. **Validation:** run it. 13 of 13 checks pass.
4. **Load greedy trap** and compare again. Greedy gives the first talk its preferred last slot, so the
   talk that depends on it has no later slot left. Backtracking undoes that choice and places all four.
   Greedy's score looks higher (85.9 vs 71.8) only because it left a session out.

The **Engine activity** panel shows which component ran, when and for how long. These are
deterministic algorithms, not AI agents; no AI model is used at runtime.

## API endpoints (prefix `/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET/POST, GET/PUT/DELETE `/{id}` | `/sessions`, `/speakers`, `/rooms`, `/timeslots` | CRUD (`/sessions` supports `q`, `speaker_id`, `room_id`, `slot_id`, `status`, `min_attendance`) |
| POST | `/schedule/generate` | Run `greedy` or `backtracking` (optionally apply) |
| POST | `/schedule/compare` | Run both on the same data |
| GET | `/schedule/runs`, `/schedule/runs/{id}` | Run history and details |
| POST | `/schedule/runs/{id}/apply` | Apply a stored run |
| GET / POST | `/schedule/current` / `/schedule/clear` | Current assignment and its validation / clear it |
| POST / GET | `/validation/run` / `/validation/checks` | Independent validation |
| GET | `/analytics/summary` | Dashboard and analytics data |
| GET | `/export/csv`, `/export/json` | Downloads |
| GET / GET / POST | `/dataset/list` / `/dataset/active` / `/dataset/reset` | Datasets |

Full request and response details are in [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## Testing

```powershell
cd backend;  .venv\Scripts\python.exe -m pytest --cov=app --cov=engine --cov=validator   # or scripts\test.cmd
cd frontend; npm.cmd test                    # Vitest, single run
cd frontend; npm.cmd run typecheck; npm.cmd run build
cd backend;  .venv\Scripts\python.exe scripts\run_benchmarks.py      # algorithm comparison table
cd backend;  .venv\Scripts\python.exe scripts\e2e_smoke.py           # needs both servers running
```

To run everything at once (tests, type check, build, end-to-end and browser screenshots, using its
own throwaway servers on ports 8001 and 4173):

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements-screenshots.txt   # once; uses installed Edge
.venv\Scripts\python.exe scripts\verify_all.py                            # results: .logs\verify\
```

The last full run on this machine (details in [TESTING.md](TESTING.md)):

- Backend: **167 passed**, 0 failed. This includes 100 randomized cases and 1 report-writer test.
- Frontend: **17 passed**, 0 failed. Type check and production build succeed.
- End-to-end: **29/29** checks pass.
- Browser pass: **0 problems** (console errors and warnings, failed requests, keyboard focus in
  dialogs, room filter, horizontal overflow on tablet and mobile).

## Limitations

- **Browser coverage.** Checked automatically in Microsoft Edge only. Other browsers, screen readers
  and actual printing were not tested.
- **Partial-schedule scores.** Scores of partial schedules aren't directly comparable with complete
  ones. Unscheduled sessions score 0, which lowers the normalized score.
- **Backtracking limits.** Search is exponential in the worst case. `optimal` is claimed only when
  the search finishes within the limits. Larger instances usually return `feasible` (complete, not
  proven best) or `limit_reached`. In the randomized suite, 1 of 75 feasible cases (seed 41)
  returned `limit_reached` at 20,000 nodes. It solves at 200,000 nodes and is proven optimal at
  347,074 nodes.
- **Time model.** Time slots are fixed blocks. A session occupies its whole slot even when shorter,
  and sessions never span slots.
- **No authentication or multi-user access.** This is a single-tenant local tool, with no auth layer
  and no concurrent-edit handling. Don't expose it publicly as is.
- **Charting library size.** The charting code (433 kB minified, 121 kB gzip) is split into its own
  chunk and loads only on pages with charts.

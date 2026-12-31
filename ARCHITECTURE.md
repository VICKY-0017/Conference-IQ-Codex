# ConferenceIQ Architecture

## Module boundaries

```mermaid
flowchart TB
  subgraph Frontend [frontend/ – React 19 + TypeScript + Vite]
    Pages[pages/*: Dashboard, Sessions, Speakers, Rooms,<br/>ScheduleBuilder, Timetable, TimetablePrint, Validation, Analytics]
    Hooks[hooks/useAsync]
    ApiClient[api/client.ts: axios instance, envelope unwrapping, ApiRequestError]
    Pages --> Hooks --> ApiClient
  end
  subgraph Backend [backend/]
    Routers[app/routers/*] --> Services[app/services/*]
    Services --> ORM[app/models.py<br/>SQLAlchemy 2 + SQLite]
    Services --> Adapter[app/adapter.py]
    Adapter --> Engine[engine/<br/>models · scoring · greedy · backtracking · compare · datasets]
    Adapter --> Validator[validator/<br/>core.py]
  end
  ApiClient -- "HTTP /api/v1 (Vite proxy in dev)" --> Routers
```

| Package | Depends on | Must not depend on |
|---|---|---|
| `engine/` | Python stdlib only | FastAPI, SQLAlchemy, `app`, `validator` |
| `validator/` | Python stdlib only | `engine`, `app` (an AST test enforces this) |
| `app/` | FastAPI, SQLAlchemy, Pydantic, `engine`, `validator` | – |

**Why this split.**

- The engine and the validator can be unit-tested and benchmarked without a database.
- The validator works as an independent oracle. It takes plain dicts built straight from ORM rows
  (`adapter.validator_data_from_db`), not the engine's dataclasses.
- It also re-parses `date` + `start_time`/`end_time` itself. As a result, a bug in the engine's time
  model can't hide from it.

## Request flow: `POST /schedule/generate`

1. Pydantic validates the body: the algorithm is `greedy` or `backtracking`, `0 < time_limit_s ≤ 120`,
   and `1 ≤ node_limit ≤ 5,000,000`.
2. `adapter.problem_from_db` builds an immutable `engine.models.Problem`.
3. `engine.compare.run_algorithm` returns a `ScheduleResult`: status, assignments, unscheduled
   sessions with reasons, score breakdown and stats.
4. `validator.validate_schedule(validator_data_from_db(db), assignments)` produces the report. The
   stored `conflict_count` comes only from this report.
5. The service stores a `ScheduleRun` and its `ScheduleAssignment` rows. With `apply=true`, it also
   writes `assigned_room_id`/`assigned_slot_id` on each session. The insert and the apply share one
   transaction, which is rolled back on any error.

## Data model

| Table | Columns |
|---|---|
| `sessions` | id, title, description, speaker_id → speakers (RESTRICT), estimated_attendance, duration_minutes, preferred_room_id → rooms, assigned_room_id → rooms, assigned_slot_id → timeslots |
| `speakers` | id, name, expertise (JSON), max_sessions |
| `rooms` | id, name (unique), capacity, equipment (JSON) |
| `timeslots` | id, date, start_time, end_time |
| `schedule_runs` | algorithm, dataset, status, scores, runtime_ms, counts, unscheduled, stats, validation, applied, created_at |
| `schedule_assignments` | run_id → schedule_runs (CASCADE), session_id, room_id, slot_id |
| `app_state` | key/value; holds the active dataset name |

Link tables: `session_prerequisites`, `session_preferred_slots`, `speaker_availability`,
`room_availability`.

`schedule_assignments` stores session, room and slot ids as plain integers, not foreign keys, so run
history survives later edits. Applying a run checks that the referenced ids still exist (`409
STALE_RUN`). SQLite foreign keys are switched on with `PRAGMA foreign_keys=ON`.

## Scoring (`engine/scoring.py`)

| Component | Formula | Weight |
|---|---|---|
| Preferred slot | +W if the slot is one of the session's preferred slots | 10 |
| Preferred room | +W if the room is the session's preferred room | 5 |
| Capacity fit | +W × attendance / capacity | 0–5 |
| High-attendance overlap | −W per pair of top-quartile-attendance sessions in overlapping slots | 3 per pair |
| Room balance | −W × population std-dev of sessions per room | 2 per σ |

- **Normalized score:** 100 × total / upper bound, clamped to 0–100.
- **Upper bound:** the sum of each session's best unary score over its statically valid cells, minus
  the smallest possible balance penalty (an even split across rooms). Interactions are ignored, so
  the bound is optimistic and 100 may be unreachable.
- **"Attendance convenience"** is reported through two measurable metrics: average capacity fit, and
  the number of high-attendance overlap pairs.

## Algorithm A: greedy (`engine/greedy.py`)

1. **Static domains.** Each session's candidate cells are the (room, slot) pairs that pass:
   - capacity ≥ attendance
   - speaker available
   - room available
   - duration ≤ slot length
2. **Ordering.** Sessions are taken in topological prerequisite order (a heap over "ready" sessions).
   Among ready sessions, those with fewer static cells go first, then those with higher attendance.
3. **Placement.** Each session goes in the currently feasible cell with the best incremental score.
   Ties go to the earliest slot, then the lowest room id. Placements are never revised.
4. **Failures.** A session with no feasible cell is reported with a specific reason, for example
   `all 4 candidate cells blocked by earlier placements (room: 3, prerequisite: 1)`. Its dependents
   are reported too. Sessions in prerequisite cycles never become ready.
5. **Status.** `feasible` when every session is placed, otherwise `partial`. Greedy never claims
   `optimal` or `infeasible`.

## Algorithm B: backtracking with constraint propagation (`engine/backtracking.py`)

1. **Pre-search propagation.** Each step is a sound proof. The rules are:
   - an empty static domain means the session can't be placed
   - a session in a prerequisite cycle can't be placed
   - **precedence bounds consistency:** a dependent's cells must start after the earliest possible
     end of each prerequisite, and a prerequisite's cells must end before the dependent's latest
     possible start; this repeats until nothing changes
   - the dependents of unplaceable sessions can't be placed
   - **speaker quota:** a speaker with more sessions than `max_sessions` makes the instance infeasible
   - **pigeonhole:** more sessions than distinct candidate cells makes the instance infeasible
2. **Search.** Depth-first, with:
   - **variable ordering:** MRV (fewest remaining cells first), ties broken by constraint degree and
     then attendance
   - **value ordering:** best incremental score first
   - **forward checking** after each placement, which removes from every unplaced session's domain:
     - the same room at overlapping times
     - the same speaker at overlapping times
     - all remaining cells of that speaker's sessions once their quota is full
     - dependent cells that start before this session ends
     - prerequisite cells that end after this session starts

     An empty domain triggers an undo (the trail of removed cells is restored).
3. **Branch-and-bound.** Once a complete schedule exists, a branch is pruned when
   `score_so_far + Σ best remaining unary − min_balance_penalty ≤ best_complete`. The bound is
   admissible for two reasons:
   - the overlap penalty can only grow as sessions are added
   - the balance penalty of any complete schedule is at least the even-split penalty
4. **Limits.** A time limit and a node limit. When either is hit, the search stops.

| Status | Meaning |
|---|---|
| `optimal` | Complete schedule, and the search was exhausted. No strictly better schedule exists under the scoring function. |
| `feasible` | Complete schedule, but a limit stopped the search. Optimality is not claimed. |
| `limit_reached` | A limit was hit before any complete schedule. The best partial schedule is returned, with prerequisite-closed filtering. |
| `infeasible` | A pre-search proof, or an exhausted search with no complete schedule. |

**How the two algorithms genuinely differ.**

- **Greedy:** one pass, no backtracking, no look-ahead, and nothing proven about optimality or
  infeasibility.
- **Backtracking:**
  - It reorders variables dynamically (MRV) instead of using a fixed topological order.
  - It propagates every placement to all unplaced sessions.
  - It undoes choices, and it proves `optimal` and `infeasible` where the limits allow.
- **Shared code:** only the scoring function and the static-domain computation.

**Partial schedules.** A partial result never contains a session whose prerequisite is missing.
Greedy never places such a session. Backtracking filters its best partial schedule so that every
placed session's prerequisites are also placed.

## Validator (`validator/core.py`)

- **Input:** plain dicts and lists. The data is shaped as `sessions`, `speakers`, `rooms` and
  `timeslots`, and the assignments are `[{session_id, room_id, slot_id}]`.
- **Structural checks:** `UNKNOWN_SESSION`, `INVALID_ROOM`, `INVALID_SLOT` (an unknown id, or an
  invalid date/time range), `DUPLICATE_SESSION` and `MISSING_SESSION`.
- **Pairwise checks:** `ROOM_COLLISION` and `SPEAKER_CLASH`, computed from real time intervals, so
  two slots with different ids that overlap in time are still caught.
- **Per-session checks:**
  - `CAPACITY_EXCEEDED`
  - `DURATION_EXCEEDS_SLOT`
  - `SPEAKER_UNAVAILABLE` and `ROOM_UNAVAILABLE`: the assigned interval must be contained in some
    available slot's interval
  - `PREREQUISITE_ORDER`: the prerequisite must be scheduled and end at or before the dependent's
    start, including across days
- **Per-speaker check:** `SPEAKER_MAX_SESSIONS`.
- **Report:**
  - `valid` is true when there are no issues
  - each of the 13 checks is listed as passed or failed, with an issue count
  - every issue has a code, severity, session/room/slot ids and an explanation
  - `conflict_count` covers all issues except `MISSING_SESSION`

## Security and reliability

- **Input validation.** Pydantic v2 models use `extra="forbid"`, bounded lengths and ranges, date and
  time validation, `end_time > start_time`, de-duplicated id lists, reference checks, a self-
  prerequisite check and cycle detection.
- **Errors.** Every error uses one envelope: `{success:false, data:null, error:{code, message,
  details}}`. The codes are `VALIDATION_ERROR` (422), `NOT_FOUND` (404), `CONFLICT` (409),
  `NO_SCHEDULE` (404), `STALE_RUN` (409) and `INTERNAL_ERROR` (500). A 500 response doesn't leak a
  stack trace; the trace is written to the log instead.
- **Transactions.** Every write commits or rolls back (`crud.commit`). A dataset reset is a single
  transaction, so a failed reset changes nothing (tested).
- **CORS.** The allow-list comes from `CORS_ORIGINS`, without credentials. An unknown origin gets no
  `Access-Control-Allow-Origin` header (verified in the end-to-end smoke test).
- **Configuration.** pydantic-settings reads the environment or `.env`, and `.env.example` is
  checked in. There are no secrets.
- **Logging.** Each request is logged with method, path, status and duration. Each scheduling run
  logs its status, counts, score, conflicts and runtime.

# ConferenceIQ – Project Report

## Context

ConferenceIQ was built as a solo project for the GeeksforGeeks **"Build with Codex"** one-month build
challenge. The public page lists the prize pool (₹6 lakh: ₹3L / ₹2L / ₹1L), the one-month contest
and a co-branded certificate. **Judging criteria were not publicly available** when this was built,
so this report doesn't claim alignment with any. The separate Codex *Activation Challenge* is not
part of this project, and no activation artifacts were built.

## Environment

The environment was recorded with read-only commands (see [ENVIRONMENT.md](ENVIRONMENT.md)):

| Tool | Version |
|---|---|
| OS | Windows NT 10.0.26200 |
| Shell | PowerShell 5.1 (execution policy `Restricted`) |
| Python | 3.14.7 |
| pip | 26.2.1 |
| Node | 24.19.0 |
| npm | 11.17.0 (used via `npm.cmd`) |
| Git | 2.55.0 |
| pnpm / yarn | not installed |

## Stage-by-stage outcome

| Stage | Delivered | Verified by |
|---|---|---|
| 1. Environment and scaffold | `ENVIRONMENT.md`; backend venv with pinned `requirements.txt`; settings from env/`.env`; logging; CORS; `/health`; Vite + React + Tailwind + Router + Vitest shell | pytest 2/2, Vitest 1/1, type check and build exit 0 |
| 2. Models, seed, CRUD | SQLAlchemy models and link tables, run tables, primary seed built from a ground-truth schedule, 7 benchmark datasets, Pydantic validation, CRUD routers, 409 rules, transactional dataset reset | `test_api_crud.py` 10/10 |
| 3a. Engine core and scoring | Frozen dataclasses, adapter, transparent scoring with breakdown and normalization | `test_scoring.py` 4/4 |
| 4. Independent validator | `validator/` with 13 error codes, interval-based overlap checks, explained issues, `/validation/run` | `test_validator.py` 22/22, including the AST independence test |
| 3b/3c. Algorithms and comparison | Greedy; backtracking with propagation, MRV, forward checking, B&B and limits; honest statuses; `/schedule/generate`, `/compare`, runs, apply, clear | `test_algorithms.py` 20/20 (brute-force optimality check), `test_api_schedule.py` 8/8 |
| 7 (Task 7). Analytics and exports | `/analytics/summary`, CSV and JSON exports from the database | Export rows matched field-by-field to the database |
| 5/6. Frontend and integration | 8 pages plus a printable timetable, all reading and writing the real API; responsive sidebar and drawer; loading, error and empty states; client validation matching the server; server field errors on forms; toasts; confirm dialogs | Vitest 17/17, type check and build exit 0, e2e smoke test 29/29 through the Vite proxy |
| 7 (Task 12). Randomized tests | 100 seeded cases (75 feasible, 25 impossible), JSON report | 100/100 executed, 0 failures, all outcomes recorded |
| 8. Bug fixing | 5 issues found and fixed (see [TESTING.md](TESTING.md)) | Full suites rerun green |
| 9/10. Documentation | README, ARCHITECTURE, API_DOCUMENTATION, TESTING, this report | – |

## Algorithm comparison (actual numbers)

**Primary dataset.** 24 sessions, 12 speakers, 4 rooms, 6 slots over 2 days, seed 42. It wasn't
tuned for either algorithm. With 24 sessions and 4 × 6 = 24 cells, every cell must be used, which
comes from the specification, not from tuning.

| | Greedy | Backtracking |
|---|---|---|
| Status | `partial` | `optimal` (search exhausted) |
| Scheduled | 22/24 | 24/24 |
| Preference score (raw / normalized) | 277.60 / 73.8 | 304.48 / 81.0 |
| Runtime | 1.8 ms | 23.6 ms (1,575 nodes) |
| Validator conflicts | 0 | 0 |

Greedy's unscheduled sessions, with the reasons it recorded:

- Session 2: "all 4 candidate cells blocked by earlier placements (room: 3, prerequisite: 1)"
- Session 24: "all 10 candidate cells blocked by earlier placements (room: 7, prerequisite: 3)"

In other words, earlier preference-driven placements used up the cells that these
prerequisite-constrained sessions needed. Greedy has no look-ahead, so it can't avoid this.

**Benchmarks** (details in [TESTING.md](TESTING.md)):

- `greedy_trap` was deliberately built to show greedy's lack of look-ahead, and documented as such.
  Greedy places 3/4; backtracking places 4/4 and is `optimal`.
- `tight_capacity` and `prerequisite_chain`: both algorithms reach the same score, and backtracking
  additionally proves it optimal.
- The three impossible benchmarks: greedy returns `partial`, and backtracking returns `infeasible`
  with a stated proof.
- `empty`: both succeed trivially.

**Randomized (100 seeds):**

- On the 75 feasible cases, greedy fully scheduled 52 and backtracking 74.
- Where both were complete, backtracking scored higher in 21 cases, equal in 31, and lower in 0.
- One feasible case (seed 41) ended `limit_reached` at 20,000 nodes. It is solved at 200k nodes and
  proven optimal at 347,074 nodes.
- Backtracking was never wrong about feasibility. It returned 0 false `infeasible` results and 0
  `optimal`/`feasible` results on impossible cases.
- Greedy is about 13× faster overall (54 ms versus 706 ms total).

**Takeaway.** Greedy is very fast, gives reasonable schedules, and is a good choice for interactive
"what-if" edits. Backtracking costs tens of milliseconds at this size. It schedules every session
whenever that is possible within its budget, and it can prove optimality or impossibility.

## Key design decisions

1. **Ground truth first, constraints derived from it.** This guarantees feasibility, and the
   independent validator confirms it in the tests. The ground truth is never given to an algorithm.
2. **The validator is an independent oracle.** It imports neither the engine nor the app, re-parses
   times itself, and takes data built straight from ORM rows. Every reported conflict count comes
   from it.
3. **Statuses claim only what was proven.** `optimal` requires an exhausted search with an
   admissible bound, and `infeasible` requires a proof. The brute-force test checks the `optimal`
   claim on a small instance.
4. **Run history is kept separate from live data.** Assignments are stored per run and applied
   explicitly. The dataset name gets an "(edited)" suffix after any change, so a run can't silently
   claim to be on pristine data.
5. **Frontend tests mock only HTTP.** This keeps the test suite honest about the real
   data-processing code.

## Limitations and future work

- **No real-browser check yet.** Nobody has walked through the UI in a real browser, and there are
  no screenshots. Next step: add Playwright tests and capture screenshots for the README.
- **Search scalability.** Backtracking can hit its limits on larger or tighter instances; it then
  reports `feasible` or `limit_reached` honestly. Possible improvements:
  - conflict-directed backjumping
  - a global all-different and matching check per slot
  - a stronger bound that uses current room counts
  - an optional CP-SAT solver for large conferences
- **Time model.** Fixed slots, one session per room per slot, no multi-slot sessions or travel time
  between rooms.
- **Single-tenant.** No authentication, roles or concurrency control. Don't expose it publicly as
  is.
- **Frontend bundle.** About 864 kB minified, mostly Recharts. Route-level code-splitting would
  reduce it.

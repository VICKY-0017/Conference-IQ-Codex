# Testing

All numbers below are copied from actual runs in this workspace on 2026-12-31 (Windows, Python
3.14.7, Node 24.19.0). Raw outputs are written to `backend/.logs/` and `frontend/.logs/`, which git
ignores. The randomized report is committed at `backend/tests/reports/randomized_results.json`.

## How to run

```powershell
# backend (from backend/)
.venv\Scripts\python.exe -m pytest --cov=app --cov=engine --cov=validator --cov-report=term
#   or: scripts\test.cmd [pytest args]     -> writes .logs\pytest.log
# frontend (from frontend/)
npm.cmd test                 # vitest --run
npm.cmd run typecheck
npm.cmd run build
#   or: scripts\ci.cmd build   -> writes .logs\vitest.log, tsc.log, build.log
# algorithm comparison on every dataset (from backend/)
.venv\Scripts\python.exe scripts\run_benchmarks.py --reasons
# end-to-end against running servers (start the backend on :8000 and the frontend on :5173 first)
.venv\Scripts\python.exe scripts\e2e_smoke.py
```

## Latest full run (after the UI redesign)

`scripts/verify_all.py` runs every step with its own throwaway servers. Summary of the last run:

| Step | Result |
|---|---|
| pytest (`-W error::ResourceWarning`) | exit 0, **167 passed** |
| Vitest | exit 0, **17 passed** (5 files) |
| Type check / production build | exit 0 / exit 0 (no bundle-size warning) |
| End-to-end smoke test | exit 0, **29/29** |
| Browser pass in Edge (`scripts/screenshots.py`) | exit 0, **14 screenshots, 0 problems** |

Coverage and the randomized figures below come from the earlier run; the backend application code has
not changed since.

## Earlier results (before the redesign)

| Suite | Command | Result |
|---|---|---|
| Backend pytest (all) | `pytest -W error::ResourceWarning` | **167 passed, 0 failed, 0 warnings** in 2.70 s |
| Backend coverage | `pytest --cov=app --cov=engine --cov=validator` | **94%** statements (1974 statements, 110 missed) |
| Frontend Vitest | `npm.cmd test` | **17 passed** (5 files), 0 failed |
| Frontend type check | `npm.cmd run typecheck` | exit 0 |
| Frontend build | `npm.cmd run build` | exit 0 (bundle-size warning: 864 kB minified JS) |
| End-to-end smoke test | `scripts/e2e_smoke.py` | **29/29 checks passed** |

## Backend test inventory (66 targeted tests and 101 randomized/report tests)

| File | Tests | What they cover |
|---|---|---|
| `test_health.py` | 2 | Health envelope; an unknown route uses the error envelope |
| `test_api_crud.py` | 10 | Seed counts 24/12/4/6 over 2 days; seed reproducibility, including a cross-day prerequisite; session CRUD round trip (whitespace stripping, de-duplication); search and filters; 422 envelope for invalid input (empty title, attendance 0, duration 2000, Feb 30, end before start, unknown fields); unknown references, self-prerequisite and **cycle** rejection; **409** on deleting a referenced speaker, prerequisite session or preferred room; speaker and room CRUD with availability, plus duplicate room name 409; **persistence across two app instances** on a file database; dataset reset, with a failed reset leaving the data unchanged |
| `test_scoring.py` | 4 | Hand-calculated totals (22.5 and 18.0), normalization to 100% and 80%, overlap penalty −3, empty and partial schedules |
| `test_validator.py` | 22 | Valid schedule passes 13/13; **one failing case for each of the 13 error codes**; prerequisite order across days and an unscheduled prerequisite; overlap detected from times when slot ids differ; ground-truth schedules of `primary`, `greedy_trap`, `tight_capacity` and `prerequisite_chain` pass, which proves they are feasible; **AST check that `validator/` never imports `engine` or `app`**; validation endpoint |
| `test_algorithms.py` | 20 | Both algorithms on a small feasible input; impossible inputs (capacity, speaker unavailable, overload) report unscheduled sessions instead of crashing, with backtracking `infeasible` and greedy `partial`; empty dataset; boundaries where attendance equals capacity and duration equals slot length (plus one-over cases); prerequisite cycle and speaker quota; `greedy_trap`; node limit never claims `optimal`; `limit_reached` before the first solution; **`optimal` matches a brute-force search over all 6⁴ assignments**; infeasibility proven by exhaustive search; primary dataset valid for both |
| `test_api_schedule.py` | 8 | Generate and apply, then persist and fetch the run; generate without apply; bad scheduling input returns 422/404; compare report structure, then applying a compared run; validator flags a conflict after a data edit; **CSV and JSON exports parsed and matched field-by-field against the database**, plus 404 `NO_SCHEDULE` before any schedule; analytics reflect real data; benchmark datasets through the API |
| `test_randomized.py` | 100 + 1 | Seeds 0–99 (see below), then a report-writer test that asserts all 100 cases ran |

The frontend tests mock only the network layer: `vi.spyOn` on the shared axios instance. The real
envelope unwrapping, endpoints, hooks and components all run.

| File | Tests | What they cover |
|---|---|---|
| `App.test.tsx` | 1 | Navigation to all 8 pages renders |
| `Dashboard.test.tsx` | 3 | Loading, then API-driven metrics; network-error state with retry; empty state |
| `Sessions.test.tsx` | 6 | Search filter goes through the API; speaker filter; client validation blocks bad input with no POST; create refreshes the list; server 422 field errors are shown on the form; validation bounds match the server |
| `Timetable.test.tsx` | 2 | Grid model puts sessions in the correct cells; page renders rooms × slots with conflict highlighting from the validator, unavailable cells and an unscheduled list |
| `ValidationAnalytics.test.tsx` | 5 | Validation page shows failed checks with codes and explanations; Analytics charts render from the API; Analytics empty state; Schedule Builder limit validation; generate shows the real returned status and stats |

## Randomized suite (100 cases, fixed seeds)

**How the cases are generated** (`engine/datasets/random_cases.py`):

- Seed `s` uses `random.Random(10000 + s)`, so every case is reproducible.
- The test also re-generates each case and checks it is identical.
- **Feasible cases** are seeds with `s % 4 != 3`, 75 in total. A random valid schedule is built first
  and every constraint is derived from it. The validator confirms each ground truth before the
  algorithms run.
- **Impossible cases** are seeds with `s % 4 == 3`, 25 in total. The kind cycles through:
  - capacity: one session larger than every room
  - overload: more sessions than room-slot cells
  - speaker: a speaker with no availability
  - prerequisite: either a 2-cycle, or a session only available in the first slot that has a
    prerequisite
- **Size:** 1–4 rooms, 2–6 slots over 1–2 days, and the sessions fill 50–100% of the cells.
- **Limits:** backtracking runs with a 2 s time limit and a 20,000-node limit.

**Assertions on every case, for both algorithms:**

1. The validator finds no hard-constraint violations among placed sessions (`conflict_count == 0`).
2. Every session is either placed or listed as unscheduled, never both, and the validator's missing
   count equals the unscheduled count.
3. On a feasible case, backtracking is never `infeasible`. This is a soundness check against the
   ground truth.
4. On an impossible case, backtracking is never `optimal` or `feasible`, and greedy is `partial`.
5. When backtracking is `optimal` and greedy is complete, backtracking's score is at least greedy's.

**Recorded outcome** (`tests/reports/randomized_results.json`):

| Metric | Value |
|---|---|
| Cases executed / failed | 100 / **0** |
| Feasible / impossible | 75 / 25 (capacity 7, overload 6, speaker 6, prerequisite 6) |
| Backtracking statuses | optimal 71, infeasible 25, feasible 3, **limit_reached 1** |
| Greedy statuses | feasible 52, partial 48 |
| Feasible cases fully scheduled | greedy **52/75**, backtracking **74/75** |
| Both complete: backtracking scored higher / equal / lower | 21 / 31 / 0 |
| Seeds where a limit was hit | 22, 41, 46, 52 (all hit the 20,000-node limit) |
| Unresolved case (`limit_reached`) | seed 41 |
| Total algorithm runtime over 100 cases | greedy 54.2 ms, backtracking 706.3 ms |

**Seed 41 diagnosis** (`scripts/probe_seed.py 41 20000 200000 2000000`):

| Node limit | Status | Scheduled | Nodes | Exhausted | Time |
|---|---|---|---|---|---|
| 20,000 | limit_reached | 20/22 | 20,000 | False | 96 ms |
| 200,000 | feasible | 22/22 | 200,000 | False | 1538 ms |
| 2,000,000 | optimal | 22/22 | 347,074 | True | 3216 ms |

So the unresolved case is a search-budget limit, not a correctness bug. Seeds 22, 46 and 52 hit the
limit after finding a complete schedule, so they are reported as `feasible`, not `optimal`.

## Benchmark comparison (`scripts/run_benchmarks.py`, defaults 10 s / 200,000 nodes)

| Dataset | Greedy | Backtracking |
|---|---|---|
| primary (24 sessions) | partial 22/24, score 277.60 (73.8), 1.8 ms | **optimal 24/24**, score 304.48 (81.0), 23.6 ms, 1575 nodes |
| greedy_trap | partial 3/4 | optimal 4/4 |
| tight_capacity | feasible 8/8, 33.17 | optimal 8/8, 33.17 |
| prerequisite_chain | feasible 10/10, 38.00 | optimal 10/10, 38.00 |
| impossible_capacity / _overload / _speaker | partial | infeasible (each proven) |
| empty | feasible 0/0 | optimal 0/0 |

Validator conflicts are 0 in every row. Runtimes are single measurements on this machine and vary
between runs by a few percent.

## Bugs found and fixed while testing

| Issue | Cause | Fix |
|---|---|---|
| Backtracking returned only 3/5 on `impossible_overload` (4 were possible) | The best partial schedule was recorded only when a node's children were explored. A placement that emptied another session's domain was undone before it could be recorded. | Record the deepest consistent partial schedule before backtracking from a forward-check failure (`engine/backtracking.py`). Now 4/5 |
| `ResourceWarning: unclosed database` in tests | The SQLAlchemy engine was never disposed when the app shut down | `db.engine.dispose()` in the FastAPI lifespan. The suite now passes with `-W error::ResourceWarning` |
| Frontend type check failed: `pages/validation.ts` vs `pages/Validation.tsx` | Two files whose names differ only in case, on a case-insensitive filesystem | Renamed the rules module to `pages/formRules.ts` |
| Dashboard test failure, "multiple elements 73.8" | The test was ambiguous; the score appears both in the score card and in the latest-run card | The test now asserts both occurrences and the raw/bound hint |
| `npm` not runnable in PowerShell | The execution policy is `Restricted` | Use `npm.cmd`; the policy was not changed |

## Not covered by automated tests

- Browsers other than Microsoft Edge, screen readers, and actual printing.
- Concurrent edits by multiple users.

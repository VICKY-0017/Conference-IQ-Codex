# ConferenceIQ API (v1)

- **Base URL:** `http://127.0.0.1:8000/api/v1`. In development, the frontend calls `/api/v1`
  through the Vite proxy.
- **Interactive docs:** `/docs` (Swagger UI) and `/redoc`.

## Response envelope

Every endpoint returns this envelope, except the two export downloads.

```json
{ "success": true, "data": { ... }, "error": null }
{ "success": false, "data": null, "error": { "code": "VALIDATION_ERROR", "message": "Request validation failed",
  "details": [ { "field": "estimated_attendance", "message": "Input should be greater than or equal to 1", "type": "greater_than_equal" } ] } }
```

| HTTP | `error.code` | When |
|---|---|---|
| 422 | `VALIDATION_ERROR` | Body or query fails validation, an unknown referenced id, a self-prerequisite, or a prerequisite cycle |
| 404 | `NOT_FOUND` | Unknown entity, run, dataset or route |
| 404 | `NO_SCHEDULE` | Export requested before any session is scheduled |
| 409 | `CONFLICT` | Deleting a referenced entity, or a duplicate room name |
| 409 | `STALE_RUN` | Applying a run that refers to deleted data |
| 500 | `INTERNAL_ERROR` | Unexpected error; details are logged, not returned |

## Health

`GET /health` returns `{"status":"ok","app":"ConferenceIQ","version":"1.0.0"}`.

## Time slots

| Method | Path | Body |
|---|---|---|
| GET | `/timeslots` | – |
| POST | `/timeslots` | `{"date":"2025-03-12","start_time":"09:00","end_time":"10:30"}` |
| PUT | `/timeslots/{id}` | same as POST |
| DELETE | `/timeslots/{id}` | – (409 if a session is assigned to it) |

The response includes a computed `label`, for example `"2025-03-10 09:00-10:30"`.

## Rooms

| Method | Path | Body |
|---|---|---|
| GET | `/rooms`, `/rooms/{id}` | – |
| POST | `/rooms` | `{"name":"Hall D","capacity":120,"equipment":["projector"],"availability_slot_ids":[1,2,3]}` |
| PUT | `/rooms/{id}` | same as POST |
| DELETE | `/rooms/{id}` | – (409 if assigned to or preferred by a session) |

Rules:

- `capacity` is 1–100000.
- `name` is 1–100 characters and unique, case-insensitive.
- Equipment items are 1–50 characters, with at most 30 items.

## Speakers

| Method | Path | Body |
|---|---|---|
| GET | `/speakers`, `/speakers/{id}` | – |
| POST | `/speakers` | `{"name":"Dr. X","expertise":["ml"],"max_sessions":2,"availability_slot_ids":[1,4,5]}` |
| PUT | `/speakers/{id}` | same as POST |
| DELETE | `/speakers/{id}` | – (409 if the speaker presents sessions) |

The response includes `session_ids`, the sessions this speaker presents. `max_sessions` is 1–50.

## Sessions

`GET /sessions` accepts these query parameters:

| Parameter | Filter |
|---|---|
| `q` | Searches title and description |
| `speaker_id` | Speaker |
| `room_id` | Assigned room |
| `slot_id` | Assigned slot |
| `status` | `scheduled` or `unscheduled` |
| `min_attendance` | Minimum attendance |

The other session endpoints:

| Method | Path | Body |
|---|---|---|
| GET | `/sessions/{id}` | – |
| POST | `/sessions` | see below |
| PUT | `/sessions/{id}` | same as POST (full replacement) |
| DELETE | `/sessions/{id}` | – (409 if it is a prerequisite of another session) |

```json
{ "title": "Graph Algorithms", "description": "", "speaker_id": 3, "estimated_attendance": 120,
  "duration_minutes": 60, "prerequisite_ids": [1], "preferred_slot_ids": [2, 3], "preferred_room_id": 4 }
```

Rules:

- `title` is 1–200 characters.
- `description` is at most 2000 characters.
- `estimated_attendance` is 1–100000.
- `duration_minutes` is 1–1440.
- All referenced ids must exist.
- No self-prerequisites and no cycles.

The response adds `speaker_name`, `assigned_room_id`, `assigned_slot_id` and `is_scheduled`.

## Scheduling

`POST /schedule/generate`

```json
{ "algorithm": "backtracking", "apply": true, "time_limit_s": 10, "node_limit": 200000 }
```

- `time_limit_s` (0–120) and `node_limit` (1–5,000,000) are optional. The defaults come from
  `SCHEDULER_TIME_LIMIT_S` and `SCHEDULER_NODE_LIMIT`.
- The response is a run object:

```json
{ "id": 3, "algorithm": "backtracking", "dataset": "primary", "status": "optimal",
  "score_total": 304.48, "score_normalized": 81.0, "runtime_ms": 23.2, "scheduled_count": 24,
  "unscheduled_count": 0, "conflict_count": 0, "applied": true, "created_at": "…",
  "stats": { "nodes": 1575, "backtracks": …, "pruned": …, "exhausted": true, "limit_hit": false, "proofs": [] },
  "unscheduled": [], "validation_summary": { … },
  "score": { "total": …, "normalized": …, "upper_bound": …, "components": { … }, "metrics": { … }, "weights": { … }, "per_session": [ … ] },
  "validation": { full validation report }, "assignments": [ { "session_id": 1, "room_id": 2, "slot_id": 5 } ] }
```

- `status` is one of `optimal`, `feasible`, `limit_reached` or `infeasible` for backtracking, and
  `feasible` or `partial` for greedy. ARCHITECTURE.md explains each one.
- `unscheduled` lists `{session_id, reason}`.
- `conflict_count` comes from the independent validator.

The other scheduling endpoints:

| Method | Path | Purpose |
|---|---|---|
| POST | `/schedule/compare` | Takes `{"time_limit_s"?, "node_limit"?}`. Runs both algorithms on the same data and stores both runs without applying them. Returns `{dataset, sessions, time_limit_s, node_limit, rows:[{algorithm, status, feasible, scheduled_count, unscheduled_count, score_total, score_normalized, runtime_ms, conflict_count, run_id, stats, validation_summary}]}` |
| GET | `/schedule/runs?limit=50` | Run summaries, newest first |
| GET | `/schedule/runs/{id}` | Full run, including assignments, score and validation |
| POST | `/schedule/runs/{id}/apply` | Make this run the current timetable |
| GET | `/schedule/current` | `{assignments, run, validation}` for what is applied now, validated freshly against the current data |
| POST | `/schedule/clear` | Unassign all sessions |

## Validation

`POST /validation/run` accepts one of three bodies:

- `{}` validates the current timetable.
- `{"run_id": 3}` validates a stored run.
- `{"assignments": [{"session_id":1,"room_id":1,"slot_id":1}]}` validates an arbitrary schedule.

It returns a validation report:

```json
{ "valid": false, "source": "current",
  "summary": { "total_checks": 13, "passed": 12, "failed": 1, "issue_count": 1, "conflict_count": 1, "missing_count": 0, "sessions": 24, "assignments": 24 },
  "checks": [ { "code": "VAL_CAPACITY_EXCEEDED", "name": "Room capacity", "description": "…", "passed": false, "issue_count": 1 } ],
  "issues": [ { "code": "VAL_CAPACITY_EXCEEDED", "severity": "error", "session_ids": [1], "room_id": 3, "slot_id": 2,
                "message": "Session 'Foundations of Machine Learning' (#1) expects 10000 attendees but room 'Lecture Hall C' holds 150." } ] }
```

`GET /validation/checks` lists the 13 codes, each with a name and description.

## Analytics

`GET /analytics/summary` returns:

| Field | Contents |
|---|---|
| `totals` | sessions, speakers, rooms, timeslots, scheduled, unscheduled, total_capacity_cells |
| `schedule_status` | `complete`, `partial`, `conflicts`, `not_scheduled` or `empty` |
| `optimization_score` | Score of the current timetable |
| `validation` | Summary of the current timetable's validation |
| `applied_run`, `latest_run` | Run summaries |
| `room_utilization` | Per room: sessions, available slots, slot utilization %, average seat fill % |
| `sessions_per_slot`, `sessions_per_day` | Session distribution |
| `preference_satisfaction` | Slot and room hits versus requests, capacity fit, overlap pairs |
| `algorithm_performance` | Per algorithm: runs, complete runs, average runtime, average and best score |
| `run_history` | Last 30 runs |
| `weights` | The scoring weights |

## Exports

Exports return the raw files, not the envelope. Before anything is scheduled, both return
`404 NO_SCHEDULE` in the envelope format.

- `GET /export/csv` returns `text/csv` with `Content-Disposition: attachment`. The columns are:
  `session_id, title, speaker, date, start_time, end_time, room, room_capacity,
  estimated_attendance, duration_minutes, prerequisite_ids, status`. Unscheduled sessions are
  included with empty room and time fields and `status=unscheduled`.
- `GET /export/json` returns `{generated_at, dataset, run, scheduled_count, unscheduled_count,
  validation_summary, schedule:[…], unscheduled:[…]}`.

## Datasets

| Method | Path | Purpose |
|---|---|---|
| GET | `/dataset/list` | Name, description, expected outcome and counts for `primary` and each benchmark |
| GET | `/dataset/active` | `{"dataset":"primary"}`; becomes `"primary (edited)"` after any CRUD change |
| POST | `/dataset/reset` | Takes `{"dataset":"primary"}`. Replaces all data and run history in one transaction. An unknown name returns 404 and changes nothing |

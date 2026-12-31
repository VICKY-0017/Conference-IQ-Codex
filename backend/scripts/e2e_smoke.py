"""End-to-end smoke test against RUNNING servers (no mocks).

Start the backend (port 8000) and the Vite dev server (port 5173) first, then run:
    .venv\\Scripts\\python.exe scripts\\e2e_smoke.py
Every request except the CORS checks goes through the Vite proxy, i.e. the same path the browser uses.
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys

import httpx

FRONT = os.getenv("E2E_FRONT", "http://127.0.0.1:5173")
BACK = os.getenv("E2E_BACK", "http://127.0.0.1:8000")
API = f"{FRONT}/api/v1"
results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append((name, bool(cond), detail))


def main() -> int:
    c = httpx.Client(timeout=120)
    html = c.get(f"{FRONT}/").text
    check("frontend serves index.html", '<div id="root">' in html)
    for path in ["/sessions", "/speakers", "/rooms", "/builder", "/timetable", "/validation", "/analytics", "/timetable/print"]:
        r = c.get(f"{FRONT}{path}")
        check(f"SPA route {path} served", r.status_code == 200 and '<div id="root">' in r.text)

    check("health via proxy", c.get(f"{API}/health").json()["data"]["status"] == "ok")
    ok = c.options(f"{BACK}/api/v1/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    check("CORS allows configured origin", ok.headers.get("access-control-allow-origin") == "http://localhost:5173")
    bad = c.get(f"{BACK}/api/v1/health", headers={"Origin": "http://evil.example"})
    check("CORS rejects unknown origin", "access-control-allow-origin" not in bad.headers)

    reset = c.post(f"{API}/dataset/reset", json={"dataset": "primary"}).json()["data"]
    check("reset primary 24/12/4/6", (reset["sessions"], reset["speakers"], reset["rooms"], reset["timeslots"]) == (24, 12, 4, 6))

    summary = c.get(f"{API}/analytics/summary").json()["data"]
    check("dashboard before schedule: 0 scheduled", summary["totals"]["scheduled"] == 0 and summary["schedule_status"] == "not_scheduled")

    cmp = c.post(f"{API}/schedule/compare", json={}).json()["data"]
    rows = {r["algorithm"]: r for r in cmp["rows"]}
    check("compare returns both algorithms", set(rows) == {"greedy", "backtracking"},
          json.dumps({k: {x: v[x] for x in ("status", "scheduled_count", "score_normalized", "runtime_ms", "conflict_count")} for k, v in rows.items()}))
    check("compare: zero validator conflicts", all(r["conflict_count"] == 0 for r in rows.values()))

    run = c.post(f"{API}/schedule/generate", json={"algorithm": "backtracking", "apply": True}).json()["data"]
    check("generate backtracking applies 24 sessions", run["scheduled_count"] == 24 and run["applied"], run["status"])
    cur = c.get(f"{API}/schedule/current").json()["data"]
    check("timetable data valid", cur["validation"]["valid"] and len(cur["assignments"]) == 24)

    val = c.post(f"{API}/validation/run", json={}).json()["data"]
    check("validation page: 13/13 checks pass", val["summary"]["passed"] == 13 and val["valid"])

    a = c.get(f"{API}/analytics/summary").json()["data"]
    check("analytics reflect applied schedule", a["totals"]["scheduled"] == 24 and len(a["run_history"]) == 3
          and sum(r["sessions"] for r in a["room_utilization"]) == 24)

    r = c.get(f"{API}/export/csv")
    rows_csv = list(csv.DictReader(io.StringIO(r.text)))
    check("CSV export has 24 scheduled rows", r.status_code == 200 and len(rows_csv) == 24 and all(x["status"] == "scheduled" for x in rows_csv))
    j = c.get(f"{API}/export/json").json()
    check("JSON export matches run", j["scheduled_count"] == 24 and j["run"]["id"] == run["id"])

    # CRUD + validation errors through the proxy
    bad_sess = c.post(f"{API}/sessions", json={"title": "", "speaker_id": 1, "estimated_attendance": 0, "duration_minutes": 10})
    check("invalid session -> 422 envelope", bad_sess.status_code == 422 and bad_sess.json()["error"]["code"] == "VALIDATION_ERROR")
    sp = c.get(f"{API}/speakers/1").json()["data"]
    upd = c.put(f"{API}/speakers/1", json={"name": sp["name"], "expertise": sp["expertise"], "max_sessions": sp["max_sessions"],
                                            "availability_slot_ids": []}).json()
    check("edit speaker availability", upd["success"] and upd["data"]["availability_slot_ids"] == [])
    val2 = c.post(f"{API}/validation/run", json={}).json()["data"]
    check("validator flags speaker now unavailable", any(i["code"] == "VAL_SPEAKER_UNAVAILABLE" for i in val2["issues"]))
    regen = c.post(f"{API}/schedule/generate", json={"algorithm": "backtracking"}).json()["data"]
    check("re-generate after edit is not complete (speaker 1 unavailable)", regen["status"] == "infeasible" and regen["unscheduled_count"] >= 2, regen["status"])
    check("dataset marked edited", "edited" in c.get(f"{API}/dataset/active").json()["data"]["dataset"])
    d409 = c.delete(f"{API}/speakers/1")
    check("delete referenced speaker -> 409", d409.status_code == 409)

    # benchmark through the UI path
    c.post(f"{API}/dataset/reset", json={"dataset": "greedy_trap"})
    trap = {r["algorithm"]: r for r in c.post(f"{API}/schedule/compare", json={}).json()["data"]["rows"]}
    check("greedy_trap: greedy partial, backtracking optimal", trap["greedy"]["status"] == "partial" and trap["backtracking"]["status"] == "optimal")
    c.post(f"{API}/dataset/reset", json={"dataset": "primary"})

    width = max(len(n) for n, _, _ in results)
    for name, passed, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}  {detail}")
    failed = sum(not p for _, p, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

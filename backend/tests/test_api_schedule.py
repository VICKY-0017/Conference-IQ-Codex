"""Schedule, comparison, analytics and export endpoints against a real (in-memory) SQLite DB."""
import csv
import io


def _data(r):
    body = r.json()
    assert body["success"] is True, body
    return body["data"]


def test_generate_applies_and_persists_run(client):
    run = _data(client.post("/api/v1/schedule/generate", json={"algorithm": "backtracking", "apply": True}))
    assert run["status"] in ("optimal", "feasible") and run["scheduled_count"] == 24
    assert run["conflict_count"] == 0 and run["validation"]["valid"] is True
    assert run["applied"] is True
    sessions = _data(client.get("/api/v1/sessions", params={"status": "scheduled"}))
    assert len(sessions) == 24
    current = _data(client.get("/api/v1/schedule/current"))
    assert current["validation"]["valid"] and current["run"]["id"] == run["id"]
    runs = _data(client.get("/api/v1/schedule/runs"))
    assert runs[0]["id"] == run["id"]
    assert _data(client.get(f"/api/v1/schedule/runs/{run['id']}"))["assignments"] == run["assignments"]


def test_generate_without_apply_leaves_schedule_untouched(client):
    _data(client.post("/api/v1/schedule/generate", json={"algorithm": "greedy", "apply": False}))
    assert _data(client.get("/api/v1/sessions", params={"status": "scheduled"})) == []


def test_generate_rejects_bad_input(client):
    assert client.post("/api/v1/schedule/generate", json={"algorithm": "magic"}).status_code == 422
    assert client.post("/api/v1/schedule/generate", json={"algorithm": "greedy", "time_limit_s": 0}).status_code == 422
    assert client.post("/api/v1/schedule/generate", json={"algorithm": "greedy", "node_limit": -1}).status_code == 422
    assert client.get("/api/v1/schedule/runs/9999").status_code == 404


def test_compare_report_structure(client):
    data = _data(client.post("/api/v1/schedule/compare", json={"time_limit_s": 5}))
    assert [r["algorithm"] for r in data["rows"]] == ["greedy", "backtracking"]
    for row in data["rows"]:
        for key in ("status", "feasible", "scheduled_count", "unscheduled_count", "score_total", "score_normalized",
                    "runtime_ms", "conflict_count", "run_id", "stats"):
            assert key in row
        assert row["conflict_count"] == 0
        assert row["scheduled_count"] + row["unscheduled_count"] == 24
    # comparison runs are stored but not applied; one can be applied afterwards
    bt = data["rows"][1]
    applied = _data(client.post(f"/api/v1/schedule/runs/{bt['run_id']}/apply"))
    assert applied["applied"] is True
    assert len(_data(client.get("/api/v1/sessions", params={"status": "scheduled"}))) == bt["scheduled_count"]


def test_validation_detects_conflict_after_data_edit(client):
    _data(client.post("/api/v1/schedule/generate", json={"algorithm": "backtracking"}))
    s1 = _data(client.get("/api/v1/sessions/1"))
    # make the session too large for its assigned room -> validator must flag it
    client.put("/api/v1/sessions/1", json={"title": s1["title"], "speaker_id": s1["speaker_id"],
                                           "estimated_attendance": 10_000, "duration_minutes": s1["duration_minutes"],
                                           "prerequisite_ids": s1["prerequisite_ids"]})
    rep = _data(client.post("/api/v1/validation/run", json={}))
    assert rep["valid"] is False and rep["source"] == "current"
    assert any(i["code"] == "VAL_CAPACITY_EXCEEDED" and 1 in i["session_ids"] for i in rep["issues"])


def test_exports_match_database(client):
    assert client.get("/api/v1/export/csv").status_code == 404  # nothing applied yet
    assert client.get("/api/v1/export/json").json()["error"]["code"] == "NO_SCHEDULE"
    _data(client.post("/api/v1/schedule/generate", json={"algorithm": "backtracking"}))
    sessions = {s["id"]: s for s in _data(client.get("/api/v1/sessions"))}
    rooms = {r["id"]: r for r in _data(client.get("/api/v1/rooms"))}
    slots = {t["id"]: t for t in _data(client.get("/api/v1/timeslots"))}

    r = client.get("/api/v1/export/csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 24
    for row in rows:
        s = sessions[int(row["session_id"])]
        room, slot = rooms[s["assigned_room_id"]], slots[s["assigned_slot_id"]]
        assert row["title"] == s["title"] and row["room"] == room["name"]
        assert row["date"] == slot["date"] and row["start_time"] == slot["start_time"]
        assert int(row["estimated_attendance"]) == s["estimated_attendance"]

    j = client.get("/api/v1/export/json").json()
    assert j["scheduled_count"] == 24 and len(j["schedule"]) == 24 and j["validation_summary"]["conflict_count"] == 0
    for row in j["schedule"]:
        s = sessions[row["session_id"]]
        assert row["room_id"] == s["assigned_room_id"] and row["slot_id"] == s["assigned_slot_id"]


def test_analytics_summary_reflects_real_data(client):
    before = _data(client.get("/api/v1/analytics/summary"))
    assert before["totals"]["sessions"] == 24 and before["totals"]["scheduled"] == 0
    assert before["schedule_status"] == "not_scheduled" and before["algorithm_performance"] == []
    _data(client.post("/api/v1/schedule/compare", json={}))
    _data(client.post("/api/v1/schedule/generate", json={"algorithm": "backtracking"}))
    after = _data(client.get("/api/v1/analytics/summary"))
    assert after["totals"]["scheduled"] == 24 and after["schedule_status"] == "complete"
    assert sum(r["sessions"] for r in after["room_utilization"]) == 24
    assert sum(s["sessions"] for s in after["sessions_per_slot"]) == 24
    assert {p["algorithm"] for p in after["algorithm_performance"]} == {"greedy", "backtracking"}
    assert len(after["run_history"]) == 3
    assert 0 < after["optimization_score"]["normalized"] <= 100


def test_benchmark_dataset_via_api(client):
    _data(client.post("/api/v1/dataset/reset", json={"dataset": "greedy_trap"}))
    rows = _data(client.post("/api/v1/schedule/compare", json={}))["rows"]
    by = {r["algorithm"]: r for r in rows}
    assert by["greedy"]["status"] == "partial" and by["greedy"]["unscheduled_count"] == 1
    assert by["backtracking"]["status"] == "optimal" and by["backtracking"]["unscheduled_count"] == 0
    _data(client.post("/api/v1/dataset/reset", json={"dataset": "empty"}))
    summary = _data(client.get("/api/v1/analytics/summary"))
    assert summary["schedule_status"] == "empty" and summary["totals"]["sessions"] == 0
    run = _data(client.post("/api/v1/schedule/generate", json={"algorithm": "greedy"}))
    assert run["status"] == "feasible" and run["scheduled_count"] == 0

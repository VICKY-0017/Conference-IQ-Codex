"""Stage 4: independent validator -- one failing case per error code, plus independence checks."""
import ast
import copy
from pathlib import Path

import pytest

from app.adapter import assignments_to_dicts, validator_data_from_problem
from engine.datasets import get_dataset
from validator import validate_schedule

BASE = {
    "sessions": [
        {"id": 1, "title": "Intro", "speaker_id": 1, "estimated_attendance": 40, "duration_minutes": 60, "prerequisite_ids": []},
        {"id": 2, "title": "Advanced", "speaker_id": 2, "estimated_attendance": 40, "duration_minutes": 60, "prerequisite_ids": [1]},
        {"id": 3, "title": "Panel", "speaker_id": 1, "estimated_attendance": 40, "duration_minutes": 60, "prerequisite_ids": []},
    ],
    "speakers": [
        {"id": 1, "name": "Ada", "availability": [1, 2, 3], "max_sessions": 2},
        {"id": 2, "name": "Bob", "availability": [1, 2, 3], "max_sessions": 2},
    ],
    "rooms": [
        {"id": 1, "name": "Hall", "capacity": 50, "availability": [1, 2, 3]},
        {"id": 2, "name": "Lab", "capacity": 50, "availability": [1, 2, 3]},
    ],
    "timeslots": [
        {"id": 1, "date": "2025-03-10", "start_time": "09:00", "end_time": "10:30"},
        {"id": 2, "date": "2025-03-10", "start_time": "11:00", "end_time": "12:30"},
        {"id": 3, "date": "2025-03-11", "start_time": "09:00", "end_time": "10:30"},
    ],
}
GOOD = [{"session_id": 1, "room_id": 1, "slot_id": 1}, {"session_id": 2, "room_id": 1, "slot_id": 2},
        {"session_id": 3, "room_id": 2, "slot_id": 2}]


def codes(report):
    return {i["code"] for i in report["issues"]}


def test_valid_schedule_passes_every_check():
    rep = validate_schedule(BASE, GOOD)
    assert rep["valid"] and rep["summary"]["failed"] == 0 and rep["summary"]["passed"] == 13


@pytest.mark.parametrize("mutate, code", [
    (lambda d, a: a.append({"session_id": 1, "room_id": 2, "slot_id": 3}), "VAL_DUPLICATE_SESSION"),
    (lambda d, a: a.pop(2), "VAL_MISSING_SESSION"),
    (lambda d, a: a.append({"session_id": 99, "room_id": 1, "slot_id": 3}), "VAL_UNKNOWN_SESSION"),
    (lambda d, a: a.__setitem__(2, {"session_id": 3, "room_id": 7, "slot_id": 2}), "VAL_INVALID_ROOM"),
    (lambda d, a: a.__setitem__(2, {"session_id": 3, "room_id": 2, "slot_id": 9}), "VAL_INVALID_SLOT"),
    (lambda d, a: a.__setitem__(2, {"session_id": 3, "room_id": 1, "slot_id": 2}), "VAL_ROOM_COLLISION"),
    (lambda d, a: a.__setitem__(2, {"session_id": 3, "room_id": 2, "slot_id": 1}), "VAL_SPEAKER_CLASH"),
    (lambda d, a: d["sessions"][0].__setitem__("estimated_attendance", 51), "VAL_CAPACITY_EXCEEDED"),
    (lambda d, a: d["speakers"][1].__setitem__("availability", [1, 3]), "VAL_SPEAKER_UNAVAILABLE"),
    (lambda d, a: d["rooms"][1].__setitem__("availability", [1]), "VAL_ROOM_UNAVAILABLE"),
    (lambda d, a: d["speakers"][0].__setitem__("max_sessions", 1), "VAL_SPEAKER_MAX_SESSIONS"),
    (lambda d, a: a.__setitem__(1, {"session_id": 2, "room_id": 2, "slot_id": 1}), "VAL_PREREQUISITE_ORDER"),
    (lambda d, a: d["sessions"][2].__setitem__("duration_minutes", 91), "VAL_DURATION_EXCEEDS_SLOT"),
])
def test_each_error_code_is_detected_and_explained(mutate, code):
    data, assign = copy.deepcopy(BASE), copy.deepcopy(GOOD)
    mutate(data, assign)
    rep = validate_schedule(data, assign)
    assert not rep["valid"]
    assert code in codes(rep)
    issue = next(i for i in rep["issues"] if i["code"] == code)
    assert issue["message"] and issue["severity"] == "error"
    check = next(c for c in rep["checks"] if c["code"] == code)
    assert check["passed"] is False and check["issue_count"] >= 1


def test_prerequisite_order_across_days_and_unscheduled_prereq():
    data = copy.deepcopy(BASE)
    # dependent on day 1, prerequisite on day 2 -> violation
    rep = validate_schedule(data, [{"session_id": 1, "room_id": 1, "slot_id": 3},
                                   {"session_id": 2, "room_id": 1, "slot_id": 2},
                                   {"session_id": 3, "room_id": 2, "slot_id": 1}])
    assert "VAL_PREREQUISITE_ORDER" in codes(rep)
    # prerequisite on day 1, dependent on day 2 -> fine
    rep = validate_schedule(data, [{"session_id": 1, "room_id": 1, "slot_id": 2},
                                   {"session_id": 2, "room_id": 1, "slot_id": 3},
                                   {"session_id": 3, "room_id": 2, "slot_id": 1}])
    assert rep["valid"]
    # prerequisite not scheduled at all
    rep = validate_schedule(data, [{"session_id": 2, "room_id": 1, "slot_id": 3}])
    assert "VAL_PREREQUISITE_ORDER" in codes(rep) and "VAL_MISSING_SESSION" in codes(rep)


def test_overlaps_computed_from_times_not_slot_ids():
    data = copy.deepcopy(BASE)
    # slot 4 overlaps slot 1 in time (different id); same room -> collision
    data["timeslots"].append({"id": 4, "date": "2025-03-10", "start_time": "10:00", "end_time": "11:00"})
    data["rooms"][0]["availability"].append(4)
    data["speakers"][1]["availability"].append(4)
    rep = validate_schedule(data, [{"session_id": 1, "room_id": 1, "slot_id": 1},
                                   {"session_id": 2, "room_id": 1, "slot_id": 4},
                                   {"session_id": 3, "room_id": 2, "slot_id": 2}])
    assert "VAL_ROOM_COLLISION" in codes(rep)


@pytest.mark.parametrize("name", ["primary", "greedy_trap", "tight_capacity", "prerequisite_chain"])
def test_ground_truth_schedules_prove_feasibility(name):
    ds = get_dataset(name)
    rep = validate_schedule(validator_data_from_problem(ds.problem), assignments_to_dicts(ds.ground_truth))
    assert rep["valid"], rep["issues"]
    if name == "primary":
        assert len(ds.problem.sessions) == 24 and len(ds.ground_truth) == 24


def test_validator_never_imports_engine():
    pkg = Path(__file__).resolve().parents[1] / "validator"
    for f in pkg.glob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for n in names:
                assert not n.split(".")[0] in {"engine", "app"}, f"{f.name} imports {n}"


def test_validation_endpoint_detects_corruption(client):
    good = client.post("/api/v1/validation/run", json={"assignments": []}).json()["data"]
    assert good["summary"]["missing_count"] == 24
    bad = client.post("/api/v1/validation/run", json={"assignments": [
        {"session_id": 1, "room_id": 1, "slot_id": 1}, {"session_id": 2, "room_id": 1, "slot_id": 1}]}).json()["data"]
    assert "VAL_ROOM_COLLISION" in codes(bad)
    assert client.post("/api/v1/validation/run", json={"assignments": [{"session_id": "x"}]}).status_code == 422

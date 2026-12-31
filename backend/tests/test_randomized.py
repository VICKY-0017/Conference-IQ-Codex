"""Stage 7: 100 reproducible randomized cases (seeds 0-99), both algorithms, judged by the validator.

Every outcome (including limit_reached and timeouts) is recorded in tests/reports/randomized_results.json.
"""
import json
import time
from collections import Counter
from pathlib import Path

import pytest

from app.adapter import assignments_to_dicts, validator_data_from_problem
from engine.backtracking import schedule_backtracking
from engine.datasets.random_cases import generate_random_case
from engine.greedy import schedule_greedy
from validator import validate_schedule

SEEDS = list(range(100))
TIME_LIMIT_S = 2.0
NODE_LIMIT = 20_000
REPORT = Path(__file__).parent / "reports" / "randomized_results.json"
RESULTS: dict[int, dict] = {}


def _record(result, rep):
    return {"status": result.status, "runtime_ms": round(result.runtime_ms, 3),
            "scheduled": result.scheduled_count, "unscheduled": len(result.unscheduled),
            "score": result.score["total"], "normalized": result.score["normalized"],
            "validator_conflicts": rep["summary"]["conflict_count"],
            "validator_missing": rep["summary"]["missing_count"],
            "nodes": result.stats.get("nodes"), "exhausted": result.stats.get("exhausted"),
            "limit_hit": result.stats.get("limit_hit")}


@pytest.mark.parametrize("seed", SEEDS)
def test_randomized_case(seed):
    ds = generate_random_case(seed)
    assert generate_random_case(seed).problem.sessions == ds.problem.sessions  # reproducible
    p = ds.problem
    vdata = validator_data_from_problem(p)
    all_ids = {s.id for s in p.sessions}
    entry = {"seed": seed, "expected": ds.expected, "sessions": len(p.sessions), "rooms": len(p.rooms),
             "slots": len(p.slots), "error": None}
    RESULTS[seed] = entry
    try:
        if ds.ground_truth is not None:
            assert validate_schedule(vdata, assignments_to_dicts(ds.ground_truth))["valid"], "ground truth invalid"
        t0 = time.perf_counter()
        g = schedule_greedy(p)
        b = schedule_backtracking(p, TIME_LIMIT_S, NODE_LIMIT)
        entry["wall_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        for name, r in (("greedy", g), ("backtracking", b)):
            rep = validate_schedule(vdata, assignments_to_dicts(r.assignments))
            entry[name] = _record(r, rep)
            # no hard-constraint violations among placed sessions
            assert rep["summary"]["conflict_count"] == 0, (name, rep["issues"][:3])
            # every session either placed or listed as unscheduled, never both
            placed = {a.session_id for a in r.assignments}
            unsched = {u["session_id"] for u in r.unscheduled}
            assert placed.isdisjoint(unsched) and placed | unsched == all_ids, name
            assert rep["summary"]["missing_count"] == len(unsched)
        if ds.expected == "feasible":
            assert b.status != "infeasible", "soundness: feasible case reported infeasible"
            assert g.status in ("feasible", "partial")
        else:
            assert b.status not in ("optimal", "feasible"), "impossible case reported as solved"
            assert g.status == "partial", "greedy cannot fully schedule an impossible case"
        if b.status == "optimal" and not g.unscheduled:
            assert b.score["total"] >= g.score["total"] - 1e-6, "optimal must not score below greedy"
    except AssertionError as e:
        entry["error"] = str(e)[:300]
        raise


def test_zz_write_randomized_report():
    """Runs last (file order). Writes the actual recorded outcomes; asserts all 100 cases executed."""
    rows = [RESULTS[s] for s in SEEDS if s in RESULTS]
    bt = Counter(r["backtracking"]["status"] for r in rows if "backtracking" in r)
    gr = Counter(r["greedy"]["status"] for r in rows if "greedy" in r)
    feas = [r for r in rows if r["expected"] == "feasible" and "backtracking" in r]
    summary = {
        "cases": len(rows),
        "feasible_cases": sum(r["expected"] == "feasible" for r in rows),
        "impossible_cases": sum(r["expected"] != "feasible" for r in rows),
        "impossible_by_kind": dict(Counter(r["expected"] for r in rows if r["expected"] != "feasible")),
        "failed_cases": [r["seed"] for r in rows if r["error"]],
        "backtracking_status": dict(bt),
        "greedy_status": dict(gr),
        "feasible_cases_fully_scheduled": {
            "greedy": sum(r["greedy"]["unscheduled"] == 0 for r in feas),
            "backtracking": sum(r["backtracking"]["unscheduled"] == 0 for r in feas),
        },
        "backtracking_limit_reached_seeds": [r["seed"] for r in rows if r.get("backtracking", {}).get("status") == "limit_reached"],
        "backtracking_limit_hit_seeds": [r["seed"] for r in rows if r.get("backtracking", {}).get("limit_hit")],
        "both_complete_bt_score_higher": sum(
            1 for r in feas if r["greedy"]["unscheduled"] == 0 and r["backtracking"]["unscheduled"] == 0
            and r["backtracking"]["score"] > r["greedy"]["score"] + 1e-6),
        "both_complete_equal_score": sum(
            1 for r in feas if r["greedy"]["unscheduled"] == 0 and r["backtracking"]["unscheduled"] == 0
            and abs(r["backtracking"]["score"] - r["greedy"]["score"]) <= 1e-6),
        "both_complete_greedy_score_higher": sum(
            1 for r in feas if r["greedy"]["unscheduled"] == 0 and r["backtracking"]["unscheduled"] == 0
            and r["greedy"]["score"] > r["backtracking"]["score"] + 1e-6),
        "total_runtime_ms": {
            "greedy": round(sum(r["greedy"]["runtime_ms"] for r in rows if "greedy" in r), 1),
            "backtracking": round(sum(r["backtracking"]["runtime_ms"] for r in rows if "backtracking" in r), 1),
        },
        "limits": {"time_limit_s": TIME_LIMIT_S, "node_limit": NODE_LIMIT},
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps({"summary": summary, "cases": rows}, indent=2))
    print("\nRANDOMIZED SUMMARY:", json.dumps(summary))
    assert len(rows) == 100

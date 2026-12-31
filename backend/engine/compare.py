"""Run both algorithms on the same problem and collect comparable metrics.

Conflict counts are NOT computed here: callers pass a `validate` callable (the independent
validator) so the comparison never trusts an algorithm's own bookkeeping.
"""
from __future__ import annotations

from typing import Callable, Optional

from engine.backtracking import schedule_backtracking
from engine.greedy import schedule_greedy
from engine.models import Problem, ScheduleResult

ALGORITHMS = ("greedy", "backtracking")


def run_algorithm(problem: Problem, algorithm: str, time_limit_s: float = 10.0,
                  node_limit: int = 200_000) -> ScheduleResult:
    if algorithm == "greedy":
        return schedule_greedy(problem)
    if algorithm == "backtracking":
        return schedule_backtracking(problem, time_limit_s, node_limit)
    raise ValueError(f"unknown algorithm '{algorithm}'")


def summarize(result: ScheduleResult, conflict_count: Optional[int]) -> dict:
    return {
        "algorithm": result.algorithm,
        "status": result.status,
        "feasible": result.status in ("optimal", "feasible") and not result.unscheduled,
        "scheduled_count": result.scheduled_count,
        "unscheduled_count": len(result.unscheduled),
        "score_total": result.score["total"],
        "score_normalized": result.score["normalized"],
        "runtime_ms": round(result.runtime_ms, 3),
        "conflict_count": conflict_count,
        "stats": result.stats,
    }


def compare(problem: Problem, validate: Callable[[ScheduleResult], int], time_limit_s: float = 10.0,
            node_limit: int = 200_000) -> dict:
    results = {a: run_algorithm(problem, a, time_limit_s, node_limit) for a in ALGORITHMS}
    rows = [summarize(r, validate(r)) for r in results.values()]
    return {"results": results, "rows": rows}

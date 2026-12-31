"""Run both algorithms on every built-in dataset and print a comparison table.

Usage (from backend/):  .venv\\Scripts\\python.exe scripts\\run_benchmarks.py [--json out.json]
Conflict counts come from the independent validator.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.adapter import assignments_to_dicts, validator_data_from_problem  # noqa: E402
from engine.compare import ALGORITHMS, run_algorithm  # noqa: E402
from engine.datasets import get_dataset, list_datasets  # noqa: E402
from validator import validate_schedule  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write results to this file")
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--node-limit", type=int, default=200_000)
    ap.add_argument("--reasons", action="store_true", help="print unscheduled sessions and reasons")
    args = ap.parse_args()
    reasons: list[str] = []

    rows = []
    for info in list_datasets():
        ds = get_dataset(info["name"])
        vdata = validator_data_from_problem(ds.problem)
        gt_valid = None
        if ds.ground_truth is not None:
            gt_valid = validate_schedule(vdata, assignments_to_dicts(ds.ground_truth))["valid"]
        for algo in ALGORITHMS:
            r = run_algorithm(ds.problem, algo, args.time_limit, args.node_limit)
            rep = validate_schedule(vdata, assignments_to_dicts(r.assignments))
            for u in r.unscheduled:
                reasons.append(f"{ds.name:<20}{algo:<13}session {u['session_id']}: {u['reason']}")
            rows.append({
                "dataset": ds.name, "expected": ds.expected, "ground_truth_valid": gt_valid,
                "algorithm": algo, "status": r.status, "scheduled": r.scheduled_count,
                "unscheduled": len(r.unscheduled), "score": r.score["total"],
                "normalized": r.score["normalized"], "runtime_ms": round(r.runtime_ms, 2),
                "conflicts": rep["summary"]["conflict_count"],
                "nodes": r.stats.get("nodes"), "exhausted": r.stats.get("exhausted"),
            })

    hdr = f"{'dataset':<20}{'algo':<13}{'status':<14}{'sched':>6}{'unsch':>6}{'score':>9}{'norm':>7}{'ms':>10}{'confl':>6}{'nodes':>8} exh"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['dataset']:<20}{r['algorithm']:<13}{r['status']:<14}{r['scheduled']:>6}{r['unscheduled']:>6}"
              f"{r['score']:>9.2f}{r['normalized']:>7.1f}{r['runtime_ms']:>10.2f}{r['conflicts']:>6}"
              f"{str(r['nodes'] if r['nodes'] is not None else '-'):>8} {r['exhausted'] if r['exhausted'] is not None else '-'}")
    gts = {r["dataset"]: r["ground_truth_valid"] for r in rows if r["ground_truth_valid"] is not None}
    print("\nground-truth schedules valid per independent validator:", gts)
    if args.reasons:
        print("\nunscheduled sessions:")
        print("\n".join(reasons) or "(none)")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()

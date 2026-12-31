"""Analytics computed from the database and the currently applied schedule."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app import models as m
from app.adapter import load_rows, problem_from_db, validator_data_from_db
from app.services import dataset_service
from app.services.schedule_service import applied_run, current_assignments
from app.services.serializers import run_out, slot_label
from engine.models import Assignment
from engine.scoring import WEIGHTS, score_schedule
from validator import validate_schedule


def summary(db: DbSession) -> dict:
    sessions, speakers, rooms, slots = load_rows(db)
    assignments = current_assignments(db)
    report = validate_schedule(validator_data_from_db(db), assignments)
    problem = problem_from_db(db)
    score = score_schedule(problem, [Assignment(**a) for a in assignments])
    by_id = {s.id: s for s in sessions}
    room_by_id = {r.id: r for r in rooms}

    # room utilization
    room_rows = []
    for r in rooms:
        hosted = [a for a in assignments if a["room_id"] == r.id]
        avail = len(r.availability)
        seat = [by_id[a["session_id"]].estimated_attendance / r.capacity for a in hosted if a["session_id"] in by_id]
        room_rows.append({
            "room_id": r.id, "name": r.name, "capacity": r.capacity, "sessions": len(hosted),
            "available_slots": avail,
            "slot_utilization_pct": round(100 * len(hosted) / avail, 1) if avail else 0.0,
            "avg_seat_fill_pct": round(100 * sum(seat) / len(seat), 1) if seat else 0.0,
        })

    per_slot = []
    per_day: dict[str, int] = defaultdict(int)
    for t in slots:
        n = sum(1 for a in assignments if a["slot_id"] == t.id)
        att = sum(by_id[a["session_id"]].estimated_attendance for a in assignments
                  if a["slot_id"] == t.id and a["session_id"] in by_id)
        per_slot.append({"slot_id": t.id, "label": slot_label(t), "date": t.date, "sessions": n, "attendance": att})
        per_day[t.date] += n

    mt = score["metrics"]
    runs = list(db.scalars(select(m.ScheduleRun).order_by(m.ScheduleRun.id.desc()).limit(100)))
    perf: dict[str, dict] = {}
    for r in runs:
        p = perf.setdefault(r.algorithm, {"algorithm": r.algorithm, "runs": 0, "runtime_ms": [], "score": [],
                                          "complete_runs": 0})
        p["runs"] += 1
        p["runtime_ms"].append(r.runtime_ms)
        p["score"].append(r.score_normalized)
        p["complete_runs"] += r.unscheduled_count == 0
    performance = [{
        "algorithm": p["algorithm"], "runs": p["runs"], "complete_runs": p["complete_runs"],
        "avg_runtime_ms": round(sum(p["runtime_ms"]) / p["runs"], 3),
        "avg_score_normalized": round(sum(p["score"]) / p["runs"], 2),
        "best_score_normalized": round(max(p["score"]), 2),
    } for p in perf.values()]

    latest = runs[0] if runs else None
    applied = applied_run(db)
    scheduled = len({a["session_id"] for a in assignments})
    if not sessions:
        status = "empty"
    elif scheduled == 0:
        status = "not_scheduled"
    elif report["summary"]["conflict_count"]:
        status = "conflicts"
    elif scheduled < len(sessions):
        status = "partial"
    else:
        status = "complete"

    def pct(a: int, b: int) -> float:
        return round(100 * a / b, 1) if b else 0.0

    return {
        "dataset": dataset_service.active_dataset(db),
        "totals": {"sessions": len(sessions), "speakers": len(speakers), "rooms": len(rooms),
                   "timeslots": len(slots), "scheduled": scheduled, "unscheduled": len(sessions) - scheduled,
                   "total_capacity_cells": sum(len(r.availability) for r in rooms)},
        "schedule_status": status,
        "optimization_score": {"total": score["total"], "normalized": score["normalized"],
                               "upper_bound": score["upper_bound"], "components": score["components"]},
        "validation": report["summary"],
        "applied_run": run_out(applied) if applied else None,
        "latest_run": run_out(latest) if latest else None,
        "room_utilization": room_rows,
        "sessions_per_slot": per_slot,
        "sessions_per_day": [{"date": d, "sessions": n} for d, n in sorted(per_day.items())],
        "preference_satisfaction": {
            "slot_satisfied": mt["preferred_slot_satisfied"], "slot_requested": mt["preferred_slot_requested"],
            "slot_pct": pct(mt["preferred_slot_satisfied"], mt["preferred_slot_requested"]),
            "room_satisfied": mt["preferred_room_satisfied"], "room_requested": mt["preferred_room_requested"],
            "room_pct": pct(mt["preferred_room_satisfied"], mt["preferred_room_requested"]),
            "avg_capacity_fit_pct": round(100 * mt["avg_capacity_fit"], 1),
            "high_attendance_overlap_pairs": mt["high_attendance_overlap_pairs"],
        },
        "algorithm_performance": performance,
        "run_history": [run_out(r) for r in reversed(runs[:30])],
        "weights": WEIGHTS,
        "room_names": {r.id: r.name for r in room_by_id.values()},
    }

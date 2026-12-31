"""Run algorithms against the database, persist runs, apply schedules, validate independently."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app import models as m
from app.adapter import assignments_to_dicts, problem_from_db, validator_data_from_db
from app.responses import ApiError, not_found
from app.services import dataset_service
from app.services.crud import commit
from app.services.serializers import run_out
from engine.compare import run_algorithm, summarize
from engine.models import ScheduleResult
from validator import validate_schedule

log = logging.getLogger(__name__)


def current_assignments(db: DbSession) -> list[dict]:
    rows = db.execute(select(m.Session.id, m.Session.assigned_room_id, m.Session.assigned_slot_id)
                      .where(m.Session.assigned_room_id.is_not(None), m.Session.assigned_slot_id.is_not(None))
                      .order_by(m.Session.id))
    return [{"session_id": sid, "room_id": rid, "slot_id": tid} for sid, rid, tid in rows]


def _persist(db: DbSession, result: ScheduleResult, report: dict, dataset: str) -> m.ScheduleRun:
    run = m.ScheduleRun(
        algorithm=result.algorithm, dataset=dataset, status=result.status,
        score_total=result.score["total"], score_normalized=result.score["normalized"], score=result.score,
        runtime_ms=round(result.runtime_ms, 3), scheduled_count=result.scheduled_count,
        unscheduled_count=len(result.unscheduled), conflict_count=report["summary"]["conflict_count"],
        unscheduled=result.unscheduled, stats=result.stats, validation=report, applied=False,
    )
    run.assignments = [m.ScheduleAssignment(session_id=a.session_id, room_id=a.room_id, slot_id=a.slot_id)
                       for a in result.assignments]
    db.add(run)
    return run


def _apply(db: DbSession, run: m.ScheduleRun) -> None:
    db.execute(update(m.Session).values(assigned_room_id=None, assigned_slot_id=None))
    db.execute(update(m.ScheduleRun).values(applied=False))
    existing = {sid for (sid,) in db.execute(select(m.Session.id))}
    rooms = {rid for (rid,) in db.execute(select(m.Room.id))}
    slots = {tid for (tid,) in db.execute(select(m.TimeSlot.id))}
    for a in run.assignments:
        if a.session_id not in existing or a.room_id not in rooms or a.slot_id not in slots:
            raise ApiError(409, "STALE_RUN", f"Run {run.id} refers to data that no longer exists; generate a new schedule")
        db.execute(update(m.Session).where(m.Session.id == a.session_id)
                   .values(assigned_room_id=a.room_id, assigned_slot_id=a.slot_id))
    run.applied = True


def _limits(db_settings, time_limit_s: Optional[float], node_limit: Optional[int]) -> tuple[float, int]:
    return (time_limit_s or db_settings.scheduler_time_limit_s, node_limit or db_settings.scheduler_node_limit)


def generate(db: DbSession, settings, algorithm: str, apply: bool, time_limit_s: Optional[float],
             node_limit: Optional[int]) -> dict:
    tl, nl = _limits(settings, time_limit_s, node_limit)
    problem = problem_from_db(db)
    result = run_algorithm(problem, algorithm, tl, nl)
    report = validate_schedule(validator_data_from_db(db), assignments_to_dicts(result.assignments))
    run = _persist(db, result, report, dataset_service.active_dataset(db))
    db.flush()
    if apply:
        _apply(db, run)
    commit(db)
    log.info("run %s: %s status=%s scheduled=%d/%d score=%.2f conflicts=%d %.1fms", run.id, algorithm,
             result.status, result.scheduled_count, len(problem.sessions), result.score["total"],
             run.conflict_count, result.runtime_ms)
    return run_out(run, include_assignments=True)


def compare(db: DbSession, settings, time_limit_s: Optional[float], node_limit: Optional[int]) -> dict:
    tl, nl = _limits(settings, time_limit_s, node_limit)
    problem = problem_from_db(db)
    vdata = validator_data_from_db(db)
    dataset = dataset_service.active_dataset(db)
    rows, runs = [], []
    for algo in ("greedy", "backtracking"):
        result = run_algorithm(problem, algo, tl, nl)
        report = validate_schedule(vdata, assignments_to_dicts(result.assignments))
        run = _persist(db, result, report, dataset)
        runs.append(run)
        rows.append(summarize(result, report["summary"]["conflict_count"]))
    commit(db)
    for row, run in zip(rows, runs):
        row["run_id"] = run.id
        row["validation_summary"] = run.validation["summary"]
    return {"dataset": dataset, "sessions": len(problem.sessions), "time_limit_s": tl, "node_limit": nl,
            "rows": rows}


def list_runs(db: DbSession, limit: int = 50) -> list[dict]:
    runs = db.scalars(select(m.ScheduleRun).order_by(m.ScheduleRun.id.desc()).limit(limit))
    return [run_out(r) for r in runs]


def get_run(db: DbSession, run_id: int) -> m.ScheduleRun:
    run = db.get(m.ScheduleRun, run_id)
    if run is None:
        raise not_found("Schedule run", run_id)
    return run


def apply_run(db: DbSession, run_id: int) -> dict:
    run = get_run(db, run_id)
    _apply(db, run)
    commit(db)
    return run_out(run, include_assignments=True)


def clear_schedule(db: DbSession) -> None:
    db.execute(update(m.Session).values(assigned_room_id=None, assigned_slot_id=None))
    db.execute(update(m.ScheduleRun).values(applied=False))
    commit(db)


def applied_run(db: DbSession) -> Optional[m.ScheduleRun]:
    return db.scalar(select(m.ScheduleRun).where(m.ScheduleRun.applied.is_(True)).order_by(m.ScheduleRun.id.desc()))


def current(db: DbSession) -> dict:
    assignments = current_assignments(db)
    report = validate_schedule(validator_data_from_db(db), assignments)
    run = applied_run(db)
    return {"assignments": assignments, "run": run_out(run) if run else None, "validation": report}


def validate(db: DbSession, assignments: Optional[list[dict]], run_id: Optional[int]) -> dict:
    source = "provided"
    if run_id is not None:
        assignments = [{"session_id": a.session_id, "room_id": a.room_id, "slot_id": a.slot_id}
                       for a in get_run(db, run_id).assignments]
        source = f"run {run_id}"
    elif assignments is None:
        assignments = current_assignments(db)
        source = "current"
    report = validate_schedule(validator_data_from_db(db), assignments)
    report["source"] = source
    return report

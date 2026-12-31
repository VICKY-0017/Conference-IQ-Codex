"""CSV / JSON exports of the current (applied) schedule straight from the database."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from sqlalchemy.orm import Session as DbSession

from app.adapter import load_rows, validator_data_from_db
from app.responses import ApiError
from app.services import dataset_service
from app.services.schedule_service import applied_run, current_assignments
from app.services.serializers import run_out
from validator import validate_schedule

CSV_COLUMNS = ["session_id", "title", "speaker", "date", "start_time", "end_time", "room", "room_capacity",
               "estimated_attendance", "duration_minutes", "prerequisite_ids", "status"]


def schedule_rows(db: DbSession) -> tuple[list[dict], int]:
    sessions, speakers, rooms, slots = load_rows(db)
    sp = {s.id: s for s in speakers}
    rm = {r.id: r for r in rooms}
    sl = {t.id: t for t in slots}
    rows, scheduled = [], 0
    for s in sessions:
        r = rm.get(s.assigned_room_id) if s.assigned_room_id else None
        t = sl.get(s.assigned_slot_id) if s.assigned_slot_id else None
        is_sched = r is not None and t is not None
        scheduled += is_sched
        rows.append({
            "session_id": s.id, "title": s.title, "speaker": sp[s.speaker_id].name if s.speaker_id in sp else "",
            "date": t.date if is_sched else "", "start_time": t.start_time if is_sched else "",
            "end_time": t.end_time if is_sched else "", "room": r.name if is_sched else "",
            "room_capacity": r.capacity if is_sched else "", "estimated_attendance": s.estimated_attendance,
            "duration_minutes": s.duration_minutes,
            "prerequisite_ids": ";".join(str(p.id) for p in s.prerequisites),
            "status": "scheduled" if is_sched else "unscheduled",
            "room_id": r.id if is_sched else None, "slot_id": t.id if is_sched else None,
        })
    rows.sort(key=lambda x: (x["status"] != "scheduled", x["date"], x["start_time"], x["room"], x["session_id"]))
    return rows, scheduled


def _require_schedule(scheduled: int) -> None:
    if scheduled == 0:
        raise ApiError(404, "NO_SCHEDULE", "No schedule has been applied yet. Generate a schedule first.")


def export_csv(db: DbSession) -> str:
    rows, scheduled = schedule_rows(db)
    _require_schedule(scheduled)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def export_json(db: DbSession) -> dict:
    rows, scheduled = schedule_rows(db)
    _require_schedule(scheduled)
    report = validate_schedule(validator_data_from_db(db), current_assignments(db))
    run = applied_run(db)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset_service.active_dataset(db),
        "run": run_out(run) if run else None,
        "scheduled_count": scheduled,
        "unscheduled_count": len(rows) - scheduled,
        "validation_summary": report["summary"],
        "schedule": [r for r in rows if r["status"] == "scheduled"],
        "unscheduled": [r for r in rows if r["status"] == "unscheduled"],
    }

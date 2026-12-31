from __future__ import annotations

from app import models as m


def slot_label(t: m.TimeSlot) -> str:
    return f"{t.date} {t.start_time}-{t.end_time}"


def slot_out(t: m.TimeSlot) -> dict:
    return {"id": t.id, "date": t.date, "start_time": t.start_time, "end_time": t.end_time, "label": slot_label(t)}


def room_out(r: m.Room) -> dict:
    return {"id": r.id, "name": r.name, "capacity": r.capacity, "equipment": list(r.equipment or []),
            "availability_slot_ids": [t.id for t in r.availability]}


def speaker_out(s: m.Speaker, assigned_session_ids: list[int] | None = None) -> dict:
    return {"id": s.id, "name": s.name, "expertise": list(s.expertise or []), "max_sessions": s.max_sessions,
            "availability_slot_ids": [t.id for t in s.availability],
            "session_ids": assigned_session_ids or []}


def session_out(s: m.Session) -> dict:
    return {
        "id": s.id, "title": s.title, "description": s.description or "",
        "speaker_id": s.speaker_id, "speaker_name": s.speaker.name if s.speaker else None,
        "estimated_attendance": s.estimated_attendance, "duration_minutes": s.duration_minutes,
        "prerequisite_ids": [p.id for p in s.prerequisites],
        "preferred_slot_ids": [t.id for t in s.preferred_slots],
        "preferred_room_id": s.preferred_room_id,
        "assigned_room_id": s.assigned_room_id, "assigned_slot_id": s.assigned_slot_id,
        "is_scheduled": s.assigned_room_id is not None and s.assigned_slot_id is not None,
    }


def run_out(r: m.ScheduleRun, include_assignments: bool = False) -> dict:
    d = {
        "id": r.id, "algorithm": r.algorithm, "dataset": r.dataset, "status": r.status,
        "score_total": r.score_total, "score_normalized": r.score_normalized, "runtime_ms": r.runtime_ms,
        "scheduled_count": r.scheduled_count, "unscheduled_count": r.unscheduled_count,
        "conflict_count": r.conflict_count, "applied": r.applied,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "stats": r.stats or {}, "unscheduled": r.unscheduled or [],
        "validation_summary": (r.validation or {}).get("summary"),
    }
    if include_assignments:
        d["score"] = r.score or {}
        d["validation"] = r.validation or {}
        d["assignments"] = [{"session_id": a.session_id, "room_id": a.room_id, "slot_id": a.slot_id}
                            for a in sorted(r.assignments, key=lambda a: a.session_id)]
    return d

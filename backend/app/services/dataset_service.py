"""Load engine datasets (pure Python) into the database inside one transaction."""
from __future__ import annotations

import logging

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app import models as m
from app.responses import ApiError
from engine.datasets import get_dataset, list_datasets

log = logging.getLogger(__name__)


def is_empty(db: DbSession) -> bool:
    return not any(db.scalar(select(func.count()).select_from(t)) for t in (m.Session, m.Speaker, m.Room, m.TimeSlot))


def active_dataset(db: DbSession) -> str:
    row = db.get(m.AppState, "active_dataset")
    return row.value if row else "custom"


def mark_custom(db: DbSession) -> None:
    """Called after user edits so run records do not claim to be on a pristine dataset."""
    row = db.get(m.AppState, "active_dataset")
    if row and not row.value.endswith(" (edited)") and row.value != "custom":
        row.value = f"{row.value} (edited)"


def clear_all(db: DbSession) -> None:
    db.execute(delete(m.ScheduleAssignment))
    db.execute(delete(m.ScheduleRun))
    db.execute(delete(m.session_prerequisites))
    db.execute(delete(m.session_preferred_slots))
    db.execute(delete(m.speaker_availability))
    db.execute(delete(m.room_availability))
    db.execute(delete(m.Session))
    db.execute(delete(m.Speaker))
    db.execute(delete(m.Room))
    db.execute(delete(m.TimeSlot))


def load_dataset(db: DbSession, name: str) -> dict:
    """Replace all data with the named dataset. Caller owns the transaction (commit/rollback)."""
    try:
        ds = get_dataset(name)
    except KeyError:
        raise ApiError(404, "NOT_FOUND", f"Unknown dataset '{name}'",
                       {"available": [d["name"] for d in list_datasets()]})
    p = ds.problem
    clear_all(db)
    db.flush()
    slots = {t.id: m.TimeSlot(id=t.id, date=t.date, start_time=t.start, end_time=t.end) for t in p.slots}
    db.add_all(slots.values())
    for r in p.rooms:
        db.add(m.Room(id=r.id, name=r.name, capacity=r.capacity, equipment=list(r.equipment),
                      availability=[slots[i] for i in sorted(r.availability)]))
    for s in p.speakers:
        db.add(m.Speaker(id=s.id, name=s.name, expertise=list(s.expertise), max_sessions=s.max_sessions,
                         availability=[slots[i] for i in sorted(s.availability)]))
    db.flush()
    rows = {}
    for s in p.sessions:
        rows[s.id] = m.Session(
            id=s.id, title=s.title, description=s.description, speaker_id=s.speaker_id,
            estimated_attendance=s.attendance, duration_minutes=s.duration,
            preferred_room_id=s.preferred_room_id,
            preferred_slots=[slots[i] for i in sorted(s.preferred_slot_ids)],
        )
    db.add_all(rows.values())
    db.flush()
    for s in p.sessions:
        rows[s.id].prerequisites = [rows[i] for i in s.prerequisite_ids]
    state = db.get(m.AppState, "active_dataset")
    if state is None:
        db.add(m.AppState(key="active_dataset", value=ds.name))
    else:
        state.value = ds.name
    db.flush()
    log.info("loaded dataset '%s' (%d sessions, %d speakers, %d rooms, %d slots)", ds.name, len(p.sessions),
             len(p.speakers), len(p.rooms), len(p.slots))
    return {"dataset": ds.name, "description": ds.description, "expected": ds.expected,
            "sessions": len(p.sessions), "speakers": len(p.speakers), "rooms": len(p.rooms),
            "timeslots": len(p.slots)}

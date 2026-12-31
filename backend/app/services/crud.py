"""CRUD services with referential checks. Callers commit via `commit(db)`."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app import models as m
from app.responses import ApiError, conflict, not_found
from app.schemas import RoomIn, SessionIn, SpeakerIn, TimeSlotIn

log = logging.getLogger(__name__)


def commit(db: DbSession) -> None:
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        log.warning("integrity error: %s", e.orig)
        raise conflict("The change conflicts with existing data", str(e.orig))
    except Exception:
        db.rollback()
        raise


def _get(db: DbSession, model, id_: int, label: str):
    obj = db.get(model, id_)
    if obj is None:
        raise not_found(label, id_)
    return obj


def _slots(db: DbSession, ids: list[int], field: str) -> list[m.TimeSlot]:
    if not ids:
        return []
    found = list(db.scalars(select(m.TimeSlot).where(m.TimeSlot.id.in_(ids))))
    missing = sorted(set(ids) - {t.id for t in found})
    if missing:
        raise ApiError(422, "VALIDATION_ERROR", f"Unknown time slot id(s): {missing}",
                       [{"field": field, "message": f"unknown time slot id(s) {missing}", "type": "reference"}])
    return found


def _ref_error(field: str, msg: str) -> ApiError:
    return ApiError(422, "VALIDATION_ERROR", msg, [{"field": field, "message": msg, "type": "reference"}])


# ---------- time slots ----------
def list_slots(db: DbSession) -> list[m.TimeSlot]:
    return list(db.scalars(select(m.TimeSlot).order_by(m.TimeSlot.date, m.TimeSlot.start_time, m.TimeSlot.id)))


def create_slot(db: DbSession, data: TimeSlotIn) -> m.TimeSlot:
    t = m.TimeSlot(date=data.date, start_time=data.start_time, end_time=data.end_time)
    db.add(t)
    commit(db)
    return t


def update_slot(db: DbSession, id_: int, data: TimeSlotIn) -> m.TimeSlot:
    t = _get(db, m.TimeSlot, id_, "Time slot")
    t.date, t.start_time, t.end_time = data.date, data.start_time, data.end_time
    commit(db)
    return t


def delete_slot(db: DbSession, id_: int) -> None:
    t = _get(db, m.TimeSlot, id_, "Time slot")
    used = db.scalar(select(func.count()).select_from(m.Session).where(m.Session.assigned_slot_id == id_))
    if used:
        raise conflict(f"Time slot {id_} is used by {used} scheduled session(s); clear the schedule first")
    db.delete(t)
    commit(db)


# ---------- rooms ----------
def list_rooms(db: DbSession) -> list[m.Room]:
    return list(db.scalars(select(m.Room).order_by(m.Room.id)))


def _room_name_taken(db: DbSession, name: str, exclude: Optional[int] = None) -> bool:
    q = select(m.Room.id).where(func.lower(m.Room.name) == name.lower())
    if exclude is not None:
        q = q.where(m.Room.id != exclude)
    return db.scalar(q) is not None


def create_room(db: DbSession, data: RoomIn) -> m.Room:
    if _room_name_taken(db, data.name):
        raise conflict(f"A room named '{data.name}' already exists")
    r = m.Room(name=data.name, capacity=data.capacity, equipment=data.equipment,
               availability=_slots(db, data.availability_slot_ids, "availability_slot_ids"))
    db.add(r)
    commit(db)
    return r


def update_room(db: DbSession, id_: int, data: RoomIn) -> m.Room:
    r = _get(db, m.Room, id_, "Room")
    if _room_name_taken(db, data.name, exclude=id_):
        raise conflict(f"A room named '{data.name}' already exists")
    r.name, r.capacity, r.equipment = data.name, data.capacity, data.equipment
    r.availability = _slots(db, data.availability_slot_ids, "availability_slot_ids")
    commit(db)
    return r


def delete_room(db: DbSession, id_: int) -> None:
    r = _get(db, m.Room, id_, "Room")
    refs = db.scalar(select(func.count()).select_from(m.Session).where(
        or_(m.Session.assigned_room_id == id_, m.Session.preferred_room_id == id_)))
    if refs:
        raise conflict(f"Room {id_} is assigned to or preferred by {refs} session(s)")
    db.delete(r)
    commit(db)


# ---------- speakers ----------
def list_speakers(db: DbSession) -> list[m.Speaker]:
    return list(db.scalars(select(m.Speaker).order_by(m.Speaker.id)))


def speaker_session_ids(db: DbSession) -> dict[int, list[int]]:
    out: dict[int, list[int]] = {}
    for sid, spid in db.execute(select(m.Session.id, m.Session.speaker_id).order_by(m.Session.id)):
        out.setdefault(spid, []).append(sid)
    return out


def create_speaker(db: DbSession, data: SpeakerIn) -> m.Speaker:
    s = m.Speaker(name=data.name, expertise=data.expertise, max_sessions=data.max_sessions,
                  availability=_slots(db, data.availability_slot_ids, "availability_slot_ids"))
    db.add(s)
    commit(db)
    return s


def update_speaker(db: DbSession, id_: int, data: SpeakerIn) -> m.Speaker:
    s = _get(db, m.Speaker, id_, "Speaker")
    s.name, s.expertise, s.max_sessions = data.name, data.expertise, data.max_sessions
    s.availability = _slots(db, data.availability_slot_ids, "availability_slot_ids")
    commit(db)
    return s


def delete_speaker(db: DbSession, id_: int) -> None:
    s = _get(db, m.Speaker, id_, "Speaker")
    refs = db.scalar(select(func.count()).select_from(m.Session).where(m.Session.speaker_id == id_))
    if refs:
        raise conflict(f"Speaker {id_} presents {refs} session(s); reassign or delete them first")
    db.delete(s)
    commit(db)


# ---------- sessions ----------
def list_sessions(db: DbSession, q: Optional[str] = None, speaker_id: Optional[int] = None,
                  room_id: Optional[int] = None, slot_id: Optional[int] = None,
                  status: Optional[str] = None, min_attendance: Optional[int] = None) -> list[m.Session]:
    stmt = select(m.Session).order_by(m.Session.id)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(m.Session.title).like(like), func.lower(m.Session.description).like(like)))
    if speaker_id is not None:
        stmt = stmt.where(m.Session.speaker_id == speaker_id)
    if room_id is not None:
        stmt = stmt.where(m.Session.assigned_room_id == room_id)
    if slot_id is not None:
        stmt = stmt.where(m.Session.assigned_slot_id == slot_id)
    if status == "scheduled":
        stmt = stmt.where(m.Session.assigned_slot_id.is_not(None), m.Session.assigned_room_id.is_not(None))
    elif status == "unscheduled":
        stmt = stmt.where(or_(m.Session.assigned_slot_id.is_(None), m.Session.assigned_room_id.is_(None)))
    if min_attendance is not None:
        stmt = stmt.where(m.Session.estimated_attendance >= min_attendance)
    return list(db.scalars(stmt).unique())


def _would_cycle(db: DbSession, session_id: Optional[int], prereq_ids: list[int]) -> bool:
    """True if adding edges session -> prereq_ids creates a cycle (i.e. session reachable from a prereq)."""
    if session_id is None:
        return False
    edges: dict[int, list[int]] = {}
    for sid, pid in db.execute(select(m.session_prerequisites.c.session_id, m.session_prerequisites.c.prerequisite_id)):
        if sid != session_id:
            edges.setdefault(sid, []).append(pid)
    stack, seen = list(prereq_ids), set()
    while stack:
        x = stack.pop()
        if x == session_id:
            return True
        if x in seen:
            continue
        seen.add(x)
        stack.extend(edges.get(x, []))
    return False


def _apply_session(db: DbSession, s: m.Session, data: SessionIn) -> None:
    if db.get(m.Speaker, data.speaker_id) is None:
        raise _ref_error("speaker_id", f"Speaker {data.speaker_id} does not exist")
    if data.preferred_room_id is not None and db.get(m.Room, data.preferred_room_id) is None:
        raise _ref_error("preferred_room_id", f"Room {data.preferred_room_id} does not exist")
    if s.id is not None and s.id in data.prerequisite_ids:
        raise _ref_error("prerequisite_ids", "A session cannot be its own prerequisite")
    prereqs = []
    if data.prerequisite_ids:
        prereqs = list(db.scalars(select(m.Session).where(m.Session.id.in_(data.prerequisite_ids))))
        missing = sorted(set(data.prerequisite_ids) - {p.id for p in prereqs})
        if missing:
            raise _ref_error("prerequisite_ids", f"Unknown prerequisite session id(s): {missing}")
    if _would_cycle(db, s.id, data.prerequisite_ids):
        raise _ref_error("prerequisite_ids", "These prerequisites would create a dependency cycle")
    s.title, s.description = data.title, data.description
    s.speaker_id = data.speaker_id
    s.estimated_attendance, s.duration_minutes = data.estimated_attendance, data.duration_minutes
    s.preferred_room_id = data.preferred_room_id
    s.preferred_slots = _slots(db, data.preferred_slot_ids, "preferred_slot_ids")
    s.prerequisites = prereqs


def create_session(db: DbSession, data: SessionIn) -> m.Session:
    s = m.Session()
    _apply_session(db, s, data)
    db.add(s)
    commit(db)
    db.refresh(s)
    return s


def update_session(db: DbSession, id_: int, data: SessionIn) -> m.Session:
    s = _get(db, m.Session, id_, "Session")
    _apply_session(db, s, data)
    commit(db)
    db.refresh(s)
    return s


def get_session(db: DbSession, id_: int) -> m.Session:
    return _get(db, m.Session, id_, "Session")


def delete_session(db: DbSession, id_: int) -> None:
    s = _get(db, m.Session, id_, "Session")
    dependents = list(db.scalars(select(m.session_prerequisites.c.session_id)
                                 .where(m.session_prerequisites.c.prerequisite_id == id_)))
    if dependents:
        raise conflict(f"Session {id_} is a prerequisite of session(s) {sorted(dependents)}",
                       {"dependent_session_ids": sorted(dependents)})
    db.delete(s)
    commit(db)

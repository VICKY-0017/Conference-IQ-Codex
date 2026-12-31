"""Conversions between ORM rows, engine dataclasses and validator plain data."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app import models as m
from engine.models import Assignment, Problem, Room, Session, Speaker, TimeSlot


def load_rows(db: DbSession):
    sessions = list(db.scalars(select(m.Session).order_by(m.Session.id)))
    speakers = list(db.scalars(select(m.Speaker).order_by(m.Speaker.id)))
    rooms = list(db.scalars(select(m.Room).order_by(m.Room.id)))
    slots = list(db.scalars(select(m.TimeSlot).order_by(m.TimeSlot.date, m.TimeSlot.start_time, m.TimeSlot.id)))
    return sessions, speakers, rooms, slots


def problem_from_db(db: DbSession, name: str = "database") -> Problem:
    sessions, speakers, rooms, slots = load_rows(db)
    return Problem(
        sessions=[Session(
            id=s.id, title=s.title, speaker_id=s.speaker_id, attendance=s.estimated_attendance,
            duration=s.duration_minutes, prerequisite_ids=tuple(p.id for p in s.prerequisites),
            preferred_slot_ids=frozenset(t.id for t in s.preferred_slots), preferred_room_id=s.preferred_room_id,
            description=s.description or "",
        ) for s in sessions],
        speakers=[Speaker(id=sp.id, name=sp.name, availability=frozenset(t.id for t in sp.availability),
                          max_sessions=sp.max_sessions, expertise=tuple(sp.expertise or ())) for sp in speakers],
        rooms=[Room(id=r.id, name=r.name, capacity=r.capacity, availability=frozenset(t.id for t in r.availability),
                    equipment=tuple(r.equipment or ())) for r in rooms],
        slots=[TimeSlot(id=t.id, date=t.date, start=t.start_time, end=t.end_time) for t in slots],
        name=name,
    )


def validator_data_from_db(db: DbSession) -> dict:
    """Built straight from ORM rows (not from engine objects) so validation is independent."""
    sessions, speakers, rooms, slots = load_rows(db)
    return {
        "sessions": [{"id": s.id, "title": s.title, "speaker_id": s.speaker_id,
                      "estimated_attendance": s.estimated_attendance, "duration_minutes": s.duration_minutes,
                      "prerequisite_ids": [p.id for p in s.prerequisites]} for s in sessions],
        "speakers": [{"id": sp.id, "name": sp.name, "availability": [t.id for t in sp.availability],
                      "max_sessions": sp.max_sessions} for sp in speakers],
        "rooms": [{"id": r.id, "name": r.name, "capacity": r.capacity,
                   "availability": [t.id for t in r.availability]} for r in rooms],
        "timeslots": [{"id": t.id, "date": t.date, "start_time": t.start_time, "end_time": t.end_time}
                      for t in slots],
    }


def validator_data_from_problem(p: Problem) -> dict:
    return {
        "sessions": [{"id": s.id, "title": s.title, "speaker_id": s.speaker_id, "estimated_attendance": s.attendance,
                      "duration_minutes": s.duration, "prerequisite_ids": list(s.prerequisite_ids)} for s in p.sessions],
        "speakers": [{"id": s.id, "name": s.name, "availability": sorted(s.availability),
                      "max_sessions": s.max_sessions} for s in p.speakers],
        "rooms": [{"id": r.id, "name": r.name, "capacity": r.capacity, "availability": sorted(r.availability)}
                  for r in p.rooms],
        "timeslots": [{"id": t.id, "date": t.date, "start_time": t.start, "end_time": t.end} for t in p.slots],
    }


def assignments_to_dicts(assignments: list[Assignment]) -> list[dict]:
    return [{"session_id": a.session_id, "room_id": a.room_id, "slot_id": a.slot_id} for a in assignments]

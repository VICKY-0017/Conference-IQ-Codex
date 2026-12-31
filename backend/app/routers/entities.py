"""CRUD endpoints for sessions, speakers, rooms and time slots."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models as m
from app.responses import not_found, ok
from app.routers.deps import get_db
from app.schemas import RoomIn, SessionIn, SpeakerIn, TimeSlotIn
from app.services import crud
from app.services.dataset_service import mark_custom
from app.services.serializers import room_out, session_out, slot_out, speaker_out

router = APIRouter()


# ----- time slots -----
@router.get("/timeslots", tags=["timeslots"])
def list_timeslots(db: Session = Depends(get_db)):
    return ok([slot_out(t) for t in crud.list_slots(db)])


@router.post("/timeslots", status_code=201, tags=["timeslots"])
def create_timeslot(body: TimeSlotIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(slot_out(crud.create_slot(db, body)))


@router.put("/timeslots/{slot_id}", tags=["timeslots"])
def update_timeslot(slot_id: int, body: TimeSlotIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(slot_out(crud.update_slot(db, slot_id, body)))


@router.delete("/timeslots/{slot_id}", tags=["timeslots"])
def delete_timeslot(slot_id: int, db: Session = Depends(get_db)):
    mark_custom(db)
    crud.delete_slot(db, slot_id)
    return ok({"deleted": slot_id})


# ----- rooms -----
@router.get("/rooms", tags=["rooms"])
def list_rooms(db: Session = Depends(get_db)):
    return ok([room_out(r) for r in crud.list_rooms(db)])


@router.get("/rooms/{room_id}", tags=["rooms"])
def get_room(room_id: int, db: Session = Depends(get_db)):
    r = db.get(m.Room, room_id)
    if r is None:
        raise not_found("Room", room_id)
    return ok(room_out(r))


@router.post("/rooms", status_code=201, tags=["rooms"])
def create_room(body: RoomIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(room_out(crud.create_room(db, body)))


@router.put("/rooms/{room_id}", tags=["rooms"])
def update_room(room_id: int, body: RoomIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(room_out(crud.update_room(db, room_id, body)))


@router.delete("/rooms/{room_id}", tags=["rooms"])
def delete_room(room_id: int, db: Session = Depends(get_db)):
    mark_custom(db)
    crud.delete_room(db, room_id)
    return ok({"deleted": room_id})


# ----- speakers -----
@router.get("/speakers", tags=["speakers"])
def list_speakers(db: Session = Depends(get_db)):
    sessions = crud.speaker_session_ids(db)
    return ok([speaker_out(s, sessions.get(s.id, [])) for s in crud.list_speakers(db)])


@router.get("/speakers/{speaker_id}", tags=["speakers"])
def get_speaker(speaker_id: int, db: Session = Depends(get_db)):
    s = db.get(m.Speaker, speaker_id)
    if s is None:
        raise not_found("Speaker", speaker_id)
    return ok(speaker_out(s, crud.speaker_session_ids(db).get(s.id, [])))


@router.post("/speakers", status_code=201, tags=["speakers"])
def create_speaker(body: SpeakerIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(speaker_out(crud.create_speaker(db, body)))


@router.put("/speakers/{speaker_id}", tags=["speakers"])
def update_speaker(speaker_id: int, body: SpeakerIn, db: Session = Depends(get_db)):
    mark_custom(db)
    s = crud.update_speaker(db, speaker_id, body)
    return ok(speaker_out(s, crud.speaker_session_ids(db).get(s.id, [])))


@router.delete("/speakers/{speaker_id}", tags=["speakers"])
def delete_speaker(speaker_id: int, db: Session = Depends(get_db)):
    mark_custom(db)
    crud.delete_speaker(db, speaker_id)
    return ok({"deleted": speaker_id})


# ----- sessions -----
@router.get("/sessions", tags=["sessions"])
def list_sessions(
    q: Optional[str] = Query(None, max_length=200, description="search in title/description"),
    speaker_id: Optional[int] = Query(None, ge=1),
    room_id: Optional[int] = Query(None, ge=1, description="assigned room"),
    slot_id: Optional[int] = Query(None, ge=1, description="assigned slot"),
    status: Optional[Literal["scheduled", "unscheduled"]] = None,
    min_attendance: Optional[int] = Query(None, ge=0),
    db: Session = Depends(get_db),
):
    rows = crud.list_sessions(db, q, speaker_id, room_id, slot_id, status, min_attendance)
    return ok([session_out(s) for s in rows])


@router.get("/sessions/{session_id}", tags=["sessions"])
def get_session(session_id: int, db: Session = Depends(get_db)):
    return ok(session_out(crud.get_session(db, session_id)))


@router.post("/sessions", status_code=201, tags=["sessions"])
def create_session(body: SessionIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(session_out(crud.create_session(db, body)))


@router.put("/sessions/{session_id}", tags=["sessions"])
def update_session(session_id: int, body: SessionIn, db: Session = Depends(get_db)):
    mark_custom(db)
    return ok(session_out(crud.update_session(db, session_id, body)))


@router.delete("/sessions/{session_id}", tags=["sessions"])
def delete_session(session_id: int, db: Session = Depends(get_db)):
    mark_custom(db)
    crud.delete_session(db, session_id)
    return ok({"deleted": session_id})

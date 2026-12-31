"""Small builders shared by tests (plain engine objects; no DB)."""
from engine.models import Problem, Room, Session, Speaker, TimeSlot

DAY1, DAY2 = "2025-03-10", "2025-03-11"


def slots(n: int = 2, day: str = DAY1) -> list[TimeSlot]:
    times = [("09:00", "10:30"), ("11:00", "12:30"), ("14:00", "15:30"), ("16:00", "17:30")]
    return [TimeSlot(i + 1, day, *times[i]) for i in range(n)]


def room(id_: int, cap: int, avail) -> Room:
    return Room(id_, f"R{id_}", cap, frozenset(avail))


def speaker(id_: int, avail, max_sessions: int = 3) -> Speaker:
    return Speaker(id_, f"S{id_}", frozenset(avail), max_sessions)


def session(id_: int, speaker_id: int, att: int = 10, dur: int = 60, prereq=(), pref_slots=(), pref_room=None):
    return Session(id_, f"Talk {id_}", speaker_id, att, dur, tuple(prereq), frozenset(pref_slots), pref_room)


def problem(sessions, speakers, rooms, slot_list) -> Problem:
    return Problem(sessions=sessions, speakers=speakers, rooms=rooms, slots=slot_list)

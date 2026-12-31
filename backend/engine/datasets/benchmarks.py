"""Small, hand-built benchmark datasets with documented purposes.

These are separate from the primary dataset. `greedy_trap` is deliberately constructed to expose a
known weakness of greedy (no look-ahead for dependents); it says so in its description.
"""
from __future__ import annotations

from typing import Callable

from engine.datasets import Dataset
from engine.models import Assignment, Problem, Room, Session, Speaker, TimeSlot

D1, D2 = "2025-03-10", "2025-03-11"


def _slots(n_per_day: int = 3, days: tuple[str, ...] = (D1,)) -> list[TimeSlot]:
    times = [("09:00", "10:30"), ("11:00", "12:30"), ("14:00", "15:30")][:n_per_day]
    out, i = [], 1
    for d in days:
        for s, e in times:
            out.append(TimeSlot(i, d, s, e))
            i += 1
    return out


def _rooms(caps: list[int], slot_ids: list[int]) -> list[Room]:
    return [Room(i + 1, f"Room {chr(65 + i)} ({c})", c, frozenset(slot_ids)) for i, c in enumerate(caps)]


def _speakers(n: int, slot_ids: list[int], overrides: dict[int, frozenset[int]] | None = None) -> list[Speaker]:
    overrides = overrides or {}
    return [Speaker(i, f"Speaker {i}", overrides.get(i, frozenset(slot_ids)), 3) for i in range(1, n + 1)]


def greedy_trap() -> Dataset:
    slots = _slots(3)
    ids = [t.id for t in slots]
    rooms = _rooms([100, 60], ids)
    speakers = _speakers(4, ids, {2: frozenset({2, 3})})
    sessions = [
        Session(1, "Intro to Graph Theory", 1, 80, 90, preferred_slot_ids=frozenset({3})),
        Session(2, "Advanced Graph Algorithms", 2, 80, 90, prerequisite_ids=(1,)),
        Session(3, "Hands-on Workshop", 3, 50, 60, preferred_slot_ids=frozenset({1})),
        Session(4, "Lightning Talks", 4, 40, 45),
    ]
    gt = [Assignment(1, 1, 1), Assignment(2, 1, 2), Assignment(3, 2, 1), Assignment(4, 2, 2)]
    return Dataset(
        "greedy_trap",
        "Deliberately constructed to expose greedy's lack of look-ahead: 'Intro to Graph Theory' prefers "
        "the last slot (+10), but its dependent can only run in slots 2-3 and only fits Room A. Greedy "
        "takes the preference and strands the dependent; a search with propagation recovers.",
        Problem(sessions, speakers, rooms, slots, name="greedy_trap"), gt, "feasible")


def tight_capacity() -> Dataset:
    slots = _slots(2)
    ids = [t.id for t in slots]
    rooms = _rooms([50, 100, 150, 200], ids)
    speakers = _speakers(8, ids)
    att = [190, 160, 140, 120, 95, 70, 45, 30]
    sessions = [Session(i + 1, f"Capacity Session {i + 1}", i + 1, a, 60) for i, a in enumerate(att)]
    gt = [Assignment(1, 4, 1), Assignment(2, 4, 2), Assignment(3, 3, 1), Assignment(4, 3, 2),
          Assignment(5, 2, 1), Assignment(6, 2, 2), Assignment(7, 1, 1), Assignment(8, 1, 2)]
    return Dataset(
        "tight_capacity",
        "8 sessions in 8 cells with attendance close to room capacities; every room is needed twice. "
        "Tests capacity reasoning.",
        Problem(sessions, speakers, rooms, slots, name="tight_capacity"), gt, "feasible")


def prerequisite_chain() -> Dataset:
    slots = _slots(3, (D1, D2))
    ids = [t.id for t in slots]
    rooms = _rooms([120, 80], ids)
    speakers = _speakers(6, ids)
    chain = [Session(i, f"Track Part {i}", i, 100, 90, prerequisite_ids=(i - 1,) if i > 1 else ())
             for i in range(1, 7)]
    fillers = [Session(6 + i, f"Elective {i}", ((i - 1) % 6) + 1, 60, 60) for i in range(1, 5)]
    gt = [Assignment(i, 1, i) for i in range(1, 7)] + [Assignment(7, 2, 2), Assignment(8, 2, 3),
                                                        Assignment(9, 2, 4), Assignment(10, 2, 5)]
    return Dataset(
        "prerequisite_chain",
        "A 6-part track where each part requires the previous one; the chain spans both days and uses "
        "every slot, so ordering must be exact across the day boundary.",
        Problem(chain + fillers, speakers, rooms, slots, name="prerequisite_chain"), gt, "feasible")


def impossible_capacity() -> Dataset:
    slots = _slots(2)
    ids = [t.id for t in slots]
    rooms = _rooms([100, 300], ids)
    speakers = _speakers(3, ids)
    sessions = [Session(1, "Keynote (too large)", 1, 500, 60), Session(2, "Talk A", 2, 80, 60),
                Session(3, "Talk B", 3, 200, 60)]
    return Dataset("impossible_capacity", "A keynote expects 500 attendees but the largest room holds 300.",
                   Problem(sessions, speakers, rooms, slots, name="impossible_capacity"), None,
                   "impossible_capacity")


def impossible_overload() -> Dataset:
    slots = _slots(2)
    ids = [t.id for t in slots]
    rooms = _rooms([100, 100], ids)
    speakers = _speakers(5, ids)
    sessions = [Session(i, f"Talk {i}", i, 50, 60) for i in range(1, 6)]
    return Dataset("impossible_overload", "5 sessions but only 2 rooms x 2 slots = 4 cells.",
                   Problem(sessions, speakers, rooms, slots, name="impossible_overload"), None,
                   "impossible_overload")


def impossible_speaker() -> Dataset:
    slots = _slots(3)
    ids = [t.id for t in slots]
    rooms = _rooms([100, 100], ids)
    speakers = _speakers(3, ids, {2: frozenset()})
    sessions = [Session(1, "Talk 1", 1, 50, 60), Session(2, "Talk by unavailable speaker", 2, 50, 60),
                Session(3, "Talk 3", 3, 50, 60)]
    return Dataset("impossible_speaker", "Speaker 2 has no available time slots.",
                   Problem(sessions, speakers, rooms, slots, name="impossible_speaker"), None,
                   "impossible_speaker")


def empty() -> Dataset:
    return Dataset("empty", "No sessions, speakers, rooms or time slots.",
                   Problem([], [], [], [], name="empty"), [], "empty")


BENCHMARKS: dict[str, Callable[[], Dataset]] = {
    "greedy_trap": greedy_trap,
    "tight_capacity": tight_capacity,
    "prerequisite_chain": prerequisite_chain,
    "impossible_capacity": impossible_capacity,
    "impossible_overload": impossible_overload,
    "impossible_speaker": impossible_speaker,
    "empty": empty,
}

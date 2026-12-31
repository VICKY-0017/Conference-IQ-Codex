"""Immutable problem representation used by both scheduling algorithms."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date as _date
from typing import Optional


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


@dataclass(frozen=True)
class TimeSlot:
    id: int
    date: str  # YYYY-MM-DD
    start: str  # HH:MM
    end: str  # HH:MM

    @property
    def abs_start(self) -> int:
        """Absolute minutes since epoch day 0, so slots on different dates compare correctly."""
        return _date.fromisoformat(self.date).toordinal() * 1440 + _to_minutes(self.start)

    @property
    def abs_end(self) -> int:
        return _date.fromisoformat(self.date).toordinal() * 1440 + _to_minutes(self.end)

    @property
    def length(self) -> int:
        return self.abs_end - self.abs_start

    def overlaps(self, other: "TimeSlot") -> bool:
        return self.abs_start < other.abs_end and other.abs_start < self.abs_end


@dataclass(frozen=True)
class Room:
    id: int
    name: str
    capacity: int
    availability: frozenset[int]
    equipment: tuple[str, ...] = ()


@dataclass(frozen=True)
class Speaker:
    id: int
    name: str
    availability: frozenset[int]
    max_sessions: int
    expertise: tuple[str, ...] = ()


@dataclass(frozen=True)
class Session:
    id: int
    title: str
    speaker_id: int
    attendance: int
    duration: int
    prerequisite_ids: tuple[int, ...] = ()
    preferred_slot_ids: frozenset[int] = frozenset()
    preferred_room_id: Optional[int] = None
    description: str = ""


@dataclass(frozen=True)
class Assignment:
    session_id: int
    room_id: int
    slot_id: int


@dataclass
class Problem:
    sessions: list[Session]
    speakers: list[Speaker]
    rooms: list[Room]
    slots: list[TimeSlot]
    name: str = "custom"

    def __post_init__(self) -> None:
        self.session_by_id = {s.id: s for s in self.sessions}
        self.speaker_by_id = {s.id: s for s in self.speakers}
        self.room_by_id = {r.id: r for r in self.rooms}
        self.slot_by_id = {t.id: t for t in self.slots}
        self.dependents: dict[int, list[int]] = {s.id: [] for s in self.sessions}
        for s in self.sessions:
            for p in s.prerequisite_ids:
                if p in self.dependents:
                    self.dependents[p].append(s.id)
        # time-overlap matrix between slots (slots may overlap if users define them that way)
        self.slot_overlap: dict[int, set[int]] = {
            a.id: {b.id for b in self.slots if a.overlaps(b)} for a in self.slots
        }

    def static_domain(self, session: Session) -> list[tuple[int, int]]:
        """Cells (room_id, slot_id) satisfying all unary hard constraints."""
        sp = self.speaker_by_id.get(session.speaker_id)
        if sp is None:
            return []
        cells = []
        for t in self.slots:
            if t.id not in sp.availability or session.duration > t.length:
                continue
            for r in self.rooms:
                if r.capacity >= session.attendance and t.id in r.availability:
                    cells.append((r.id, t.id))
        return cells

    def unary_failure_reason(self, session: Session) -> str:
        """Human readable reason why a session has no statically valid cell."""
        sp = self.speaker_by_id.get(session.speaker_id)
        if sp is None:
            return f"speaker {session.speaker_id} does not exist"
        if not sp.availability:
            return f"speaker '{sp.name}' has no available time slots"
        if not self.rooms or max(r.capacity for r in self.rooms) < session.attendance:
            return f"no room can hold {session.attendance} attendees"
        long_enough = [t for t in self.slots if t.length >= session.duration]
        if not long_enough:
            return f"no time slot is long enough for {session.duration} minutes"
        if not any(t.id in sp.availability for t in long_enough):
            return f"speaker '{sp.name}' is not available in any slot long enough"
        return "no room with enough capacity is available when the speaker is available"


@dataclass
class ScheduleResult:
    algorithm: str
    status: str  # greedy: feasible|partial ; backtracking: optimal|feasible|limit_reached|infeasible
    assignments: list[Assignment]
    unscheduled: list[dict]  # {session_id, reason}
    score: dict
    runtime_ms: float
    stats: dict = field(default_factory=dict)

    @property
    def scheduled_count(self) -> int:
        return len(self.assignments)

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "status": self.status,
            "assignments": [a.__dict__ for a in self.assignments],
            "unscheduled": self.unscheduled,
            "score": self.score,
            "runtime_ms": round(self.runtime_ms, 3),
            "stats": self.stats,
            "scheduled_count": self.scheduled_count,
            "unscheduled_count": len(self.unscheduled),
        }

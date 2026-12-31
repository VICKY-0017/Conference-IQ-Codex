"""Validation checks. Input is plain data (dicts/lists), output is a JSON-serializable report.

data = {
  "sessions":  [{"id", "title", "speaker_id", "estimated_attendance", "duration_minutes", "prerequisite_ids"}],
  "speakers":  [{"id", "name", "availability": [slot ids], "max_sessions"}],
  "rooms":     [{"id", "name", "capacity", "availability": [slot ids]}],
  "timeslots": [{"id", "date": "YYYY-MM-DD", "start_time": "HH:MM", "end_time": "HH:MM"}],
}
assignments = [{"session_id", "room_id", "slot_id"}]
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

CHECKS: list[tuple[str, str, str]] = [
    ("VAL_UNKNOWN_SESSION", "Unknown sessions", "Every assignment refers to an existing session."),
    ("VAL_INVALID_ROOM", "Valid rooms", "Every assignment refers to an existing room."),
    ("VAL_INVALID_SLOT", "Valid time slots", "Every assignment refers to an existing time slot with a valid time range."),
    ("VAL_DUPLICATE_SESSION", "No duplicate sessions", "Each session is scheduled at most once."),
    ("VAL_MISSING_SESSION", "No missing sessions", "Each session is scheduled at least once."),
    ("VAL_ROOM_COLLISION", "No room collisions", "A room never hosts two sessions at overlapping times."),
    ("VAL_SPEAKER_CLASH", "No speaker clashes", "A speaker never presents two sessions at overlapping times."),
    ("VAL_CAPACITY_EXCEEDED", "Room capacity", "Estimated attendance fits the room capacity."),
    ("VAL_SPEAKER_UNAVAILABLE", "Speaker availability", "The speaker is available for the whole assigned time."),
    ("VAL_ROOM_UNAVAILABLE", "Room availability", "The room is available for the whole assigned time."),
    ("VAL_SPEAKER_MAX_SESSIONS", "Speaker session limit", "A speaker does not exceed their maximum number of sessions."),
    ("VAL_PREREQUISITE_ORDER", "Prerequisite ordering", "Every prerequisite is scheduled and ends before the dependent session starts."),
    ("VAL_DURATION_EXCEEDS_SLOT", "Session fits slot", "The session duration fits within the assigned slot."),
]
CONFLICT_CODES = {c for c, _, _ in CHECKS} - {"VAL_MISSING_SESSION"}


@dataclass(frozen=True)
class _Interval:
    start: datetime
    end: datetime

    def overlaps(self, o: "_Interval") -> bool:
        return self.start < o.end and o.start < self.end

    def contains(self, o: "_Interval") -> bool:
        return self.start <= o.start and o.end <= self.end

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60


def _parse_interval(slot: dict) -> Optional[_Interval]:
    try:
        d = str(slot["date"])
        start = datetime.strptime(f"{d} {str(slot['start_time'])[:5]}", "%Y-%m-%d %H:%M")
        end = datetime.strptime(f"{d} {str(slot['end_time'])[:5]}", "%Y-%m-%d %H:%M")
    except (KeyError, ValueError, TypeError):
        return None
    return _Interval(start, end) if end > start else None


def _label(slot: Optional[dict]) -> str:
    if not slot:
        return "?"
    return f"{slot.get('date')} {slot.get('start_time')}-{slot.get('end_time')}"


def validate_schedule(data: dict, assignments: list[dict]) -> dict[str, Any]:
    sessions = {int(s["id"]): s for s in data.get("sessions", [])}
    speakers = {int(s["id"]): s for s in data.get("speakers", [])}
    rooms = {int(r["id"]): r for r in data.get("rooms", [])}
    slots = {int(t["id"]): t for t in data.get("timeslots", [])}
    intervals = {sid: _parse_interval(t) for sid, t in slots.items()}
    issues: list[dict] = []

    def add(code: str, message: str, session_ids=(), room_id=None, slot_id=None, severity="error"):
        issues.append({"code": code, "severity": severity, "session_ids": list(session_ids),
                       "room_id": room_id, "slot_id": slot_id, "message": message})

    def title(sid: int) -> str:
        s = sessions.get(sid)
        return f"'{s.get('title', sid)}' (#{sid})" if s else f"#{sid}"

    # structural checks; keep only the first well-formed assignment per session
    placed: dict[int, tuple[int, int]] = {}
    counts: dict[int, int] = {}
    for a in assignments:
        try:
            sid, rid, tid = int(a["session_id"]), int(a["room_id"]), int(a["slot_id"])
        except (KeyError, TypeError, ValueError):
            add("VAL_UNKNOWN_SESSION", f"Malformed assignment {a!r}: session_id, room_id and slot_id are required.")
            continue
        bad = False
        if sid not in sessions:
            add("VAL_UNKNOWN_SESSION", f"Assignment refers to session #{sid}, which does not exist.", [sid], rid, tid)
            bad = True
        if rid not in rooms:
            add("VAL_INVALID_ROOM", f"Session {title(sid)} is assigned to room #{rid}, which does not exist.", [sid], rid, tid)
            bad = True
        if tid not in slots:
            add("VAL_INVALID_SLOT", f"Session {title(sid)} is assigned to time slot #{tid}, which does not exist.", [sid], rid, tid)
            bad = True
        elif intervals[tid] is None:
            add("VAL_INVALID_SLOT", f"Time slot #{tid} has an invalid date/time range ({_label(slots[tid])}).", [sid], rid, tid)
            bad = True
        if sid in sessions:
            counts[sid] = counts.get(sid, 0) + 1
        if not bad and sid not in placed:
            placed[sid] = (rid, tid)

    for sid, n in counts.items():
        if n > 1:
            add("VAL_DUPLICATE_SESSION", f"Session {title(sid)} is scheduled {n} times; it must be scheduled exactly once.", [sid])
    for sid in sessions:
        if sid not in counts:
            add("VAL_MISSING_SESSION", f"Session {title(sid)} is not scheduled.", [sid])

    items = sorted(placed.items())
    # pairwise collisions computed from real time intervals (not slot ids)
    for i in range(len(items)):
        s1, (r1, t1) = items[i]
        iv1 = intervals[t1]
        for j in range(i + 1, len(items)):
            s2, (r2, t2) = items[j]
            if not iv1.overlaps(intervals[t2]):
                continue
            if r1 == r2:
                add("VAL_ROOM_COLLISION",
                    f"Room '{rooms[r1].get('name', r1)}' hosts {title(s1)} ({_label(slots[t1])}) and {title(s2)} "
                    f"({_label(slots[t2])}) at overlapping times.", [s1, s2], r1, t1)
            sp1, sp2 = sessions[s1].get("speaker_id"), sessions[s2].get("speaker_id")
            if sp1 is not None and sp1 == sp2:
                name = speakers.get(int(sp1), {}).get("name", sp1)
                add("VAL_SPEAKER_CLASH",
                    f"Speaker '{name}' presents {title(s1)} and {title(s2)} at overlapping times "
                    f"({_label(slots[t1])} / {_label(slots[t2])}).", [s1, s2], None, t1)

    per_speaker: dict[int, list[int]] = {}
    for sid, (rid, tid) in items:
        s, room, iv = sessions[sid], rooms[rid], intervals[tid]
        att, cap = int(s.get("estimated_attendance", 0)), int(room.get("capacity", 0))
        if att > cap:
            add("VAL_CAPACITY_EXCEEDED",
                f"Session {title(sid)} expects {att} attendees but room '{room.get('name', rid)}' holds {cap}.",
                [sid], rid, tid)
        dur = int(s.get("duration_minutes", 0))
        if dur > iv.minutes:
            add("VAL_DURATION_EXCEEDS_SLOT",
                f"Session {title(sid)} lasts {dur} min but slot {_label(slots[tid])} is {iv.minutes:.0f} min long.",
                [sid], rid, tid)
        room_av = [intervals.get(int(x)) for x in room.get("availability", [])]
        if not any(a is not None and a.contains(iv) for a in room_av):
            add("VAL_ROOM_UNAVAILABLE",
                f"Room '{room.get('name', rid)}' is not available during {_label(slots[tid])} for {title(sid)}.",
                [sid], rid, tid)
        spid = s.get("speaker_id")
        sp = speakers.get(int(spid)) if spid is not None else None
        if sp is None:
            add("VAL_SPEAKER_UNAVAILABLE", f"Session {title(sid)} has no valid speaker (#{spid}).", [sid], rid, tid)
        else:
            sp_av = [intervals.get(int(x)) for x in sp.get("availability", [])]
            if not any(a is not None and a.contains(iv) for a in sp_av):
                add("VAL_SPEAKER_UNAVAILABLE",
                    f"Speaker '{sp.get('name', spid)}' is not available during {_label(slots[tid])} for {title(sid)}.",
                    [sid], rid, tid)
            per_speaker.setdefault(int(spid), []).append(sid)
        for p in s.get("prerequisite_ids", []) or []:
            p = int(p)
            if p not in sessions:
                add("VAL_PREREQUISITE_ORDER", f"Session {title(sid)} requires unknown session #{p}.", [sid, p], rid, tid)
            elif p not in placed:
                add("VAL_PREREQUISITE_ORDER",
                    f"Session {title(sid)} requires {title(p)}, which is not scheduled.", [sid, p], rid, tid)
            else:
                piv = intervals[placed[p][1]]
                if piv.end > iv.start:
                    add("VAL_PREREQUISITE_ORDER",
                        f"Session {title(sid)} starts {_label(slots[tid])} but its prerequisite {title(p)} ends "
                        f"{piv.end:%Y-%m-%d %H:%M}; the prerequisite must finish first.", [sid, p], rid, tid)

    for spid, sids in per_speaker.items():
        mx = int(speakers[spid].get("max_sessions", 0))
        if len(sids) > mx:
            add("VAL_SPEAKER_MAX_SESSIONS",
                f"Speaker '{speakers[spid].get('name', spid)}' has {len(sids)} sessions scheduled but the maximum is {mx}.",
                sorted(sids))

    by_code: dict[str, int] = {}
    for it in issues:
        by_code[it["code"]] = by_code.get(it["code"], 0) + 1
    checks = [{"code": c, "name": n, "description": d, "passed": by_code.get(c, 0) == 0,
               "issue_count": by_code.get(c, 0)} for c, n, d in CHECKS]
    conflicts = sum(v for k, v in by_code.items() if k in CONFLICT_CODES)
    return {
        "valid": not issues,
        "summary": {
            "total_checks": len(checks),
            "passed": sum(c["passed"] for c in checks),
            "failed": sum(not c["passed"] for c in checks),
            "issue_count": len(issues),
            "conflict_count": conflicts,
            "missing_count": by_code.get("VAL_MISSING_SESSION", 0),
            "sessions": len(sessions),
            "assignments": len(assignments),
        },
        "checks": checks,
        "issues": issues,
    }

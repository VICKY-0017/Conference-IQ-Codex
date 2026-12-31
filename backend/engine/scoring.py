"""Transparent preference scoring.

Per placed session (unary terms):
  * preferred slot   : +W_PREF_SLOT if the slot is in the session's preferred slots
  * preferred room   : +W_PREF_ROOM if the room is the session's preferred room
  * capacity fit     : +W_CAPACITY_FIT * attendance / capacity   (0..W_CAPACITY_FIT; fuller rooms score higher)
Global penalties:
  * attendance overlap: -W_HIGH_OVERLAP for every pair of high-attendance sessions (top quartile by
    attendance) whose time slots overlap -- attendees of popular talks should not have to choose.
  * room balance     : -W_ROOM_BALANCE * population std-dev of sessions per room.

Unscheduled sessions contribute 0. The normalized score is 100 * total / upper_bound, where the
upper bound is the sum over sessions of their best achievable unary score (static domain), minus the
smallest possible balance penalty. Interactions are ignored in the bound, so it is optimistic.
"""
from __future__ import annotations

import math
from statistics import pstdev
from typing import Iterable

from engine.models import Assignment, Problem, Session

W_PREF_SLOT = 10.0
W_PREF_ROOM = 5.0
W_CAPACITY_FIT = 5.0
W_HIGH_OVERLAP = 3.0
W_ROOM_BALANCE = 2.0

WEIGHTS = {
    "preferred_slot": W_PREF_SLOT,
    "preferred_room": W_PREF_ROOM,
    "capacity_fit_max": W_CAPACITY_FIT,
    "high_attendance_overlap_penalty_per_pair": W_HIGH_OVERLAP,
    "room_balance_penalty_per_stddev": W_ROOM_BALANCE,
}


def high_attendance_ids(problem: Problem) -> frozenset[int]:
    """Top quartile by attendance (at least one session when n >= 4; ties included)."""
    n = len(problem.sessions)
    if n < 4:
        return frozenset()
    k = math.ceil(n / 4)
    threshold = sorted((s.attendance for s in problem.sessions), reverse=True)[k - 1]
    return frozenset(s.id for s in problem.sessions if s.attendance >= threshold)


def unary_parts(problem: Problem, session: Session, room_id: int, slot_id: int) -> dict:
    room = problem.room_by_id[room_id]
    return {
        "preferred_slot": W_PREF_SLOT if slot_id in session.preferred_slot_ids else 0.0,
        "preferred_room": W_PREF_ROOM if session.preferred_room_id == room_id else 0.0,
        "capacity_fit": W_CAPACITY_FIT * min(1.0, session.attendance / room.capacity) if room.capacity else 0.0,
    }


def unary_score(problem: Problem, session: Session, room_id: int, slot_id: int) -> float:
    return sum(unary_parts(problem, session, room_id, slot_id).values())


def balance_penalty(counts: Iterable[int]) -> float:
    counts = list(counts)
    if len(counts) < 2:
        return 0.0
    return W_ROOM_BALANCE * pstdev(counts)


def min_balance_penalty(n_sessions: int, n_rooms: int) -> float:
    """Smallest possible balance penalty when n sessions are spread over n rooms (even split)."""
    if n_rooms < 2:
        return 0.0
    q, r = divmod(n_sessions, n_rooms)
    return balance_penalty([q + 1] * r + [q] * (n_rooms - r))


def upper_bound(problem: Problem) -> float:
    total = 0.0
    placeable = 0
    for s in problem.sessions:
        dom = problem.static_domain(s)
        if dom:
            placeable += 1
            total += max(unary_score(problem, s, r, t) for r, t in dom)
    return total - min_balance_penalty(placeable, len(problem.rooms))


def score_schedule(problem: Problem, assignments: list[Assignment]) -> dict:
    """Full transparent breakdown. Assumes each session appears at most once (first one wins)."""
    seen: dict[int, Assignment] = {}
    for a in assignments:
        if a.session_id in problem.session_by_id and a.room_id in problem.room_by_id \
                and a.slot_id in problem.slot_by_id and a.session_id not in seen:
            seen[a.session_id] = a

    per_session = []
    comp = {"preferred_slot": 0.0, "preferred_room": 0.0, "capacity_fit": 0.0}
    pref_slot_hits = pref_slot_total = pref_room_hits = pref_room_total = 0
    fits = []
    for sid, a in seen.items():
        s = problem.session_by_id[sid]
        parts = unary_parts(problem, s, a.room_id, a.slot_id)
        for k, v in parts.items():
            comp[k] += v
        if s.preferred_slot_ids:
            pref_slot_total += 1
            pref_slot_hits += parts["preferred_slot"] > 0
        if s.preferred_room_id is not None:
            pref_room_total += 1
            pref_room_hits += parts["preferred_room"] > 0
        fits.append(s.attendance / problem.room_by_id[a.room_id].capacity)
        per_session.append({"session_id": sid, **{k: round(v, 4) for k, v in parts.items()},
                            "total": round(sum(parts.values()), 4)})

    high = high_attendance_ids(problem)
    placed_high = [seen[i] for i in high if i in seen]
    overlap_pairs = 0
    for i in range(len(placed_high)):
        for j in range(i + 1, len(placed_high)):
            if placed_high[j].slot_id in problem.slot_overlap[placed_high[i].slot_id]:
                overlap_pairs += 1
    overlap_pen = W_HIGH_OVERLAP * overlap_pairs

    room_counts = {r.id: 0 for r in problem.rooms}
    for a in seen.values():
        room_counts[a.room_id] += 1
    bal_pen = balance_penalty(room_counts.values()) if seen else 0.0

    total = comp["preferred_slot"] + comp["preferred_room"] + comp["capacity_fit"] - overlap_pen - bal_pen
    ub = upper_bound(problem)
    normalized = 0.0 if ub <= 0 else max(0.0, min(100.0, 100.0 * total / ub))
    return {
        "total": round(total, 4),
        "normalized": round(normalized, 2),
        "upper_bound": round(ub, 4),
        "components": {
            "preferred_slot": round(comp["preferred_slot"], 4),
            "preferred_room": round(comp["preferred_room"], 4),
            "capacity_fit": round(comp["capacity_fit"], 4),
            "high_attendance_overlap_penalty": round(-overlap_pen, 4),
            "room_balance_penalty": round(-bal_pen, 4),
        },
        "metrics": {
            "preferred_slot_satisfied": pref_slot_hits,
            "preferred_slot_requested": pref_slot_total,
            "preferred_room_satisfied": pref_room_hits,
            "preferred_room_requested": pref_room_total,
            "avg_capacity_fit": round(sum(fits) / len(fits), 4) if fits else 0.0,
            "high_attendance_sessions": len(high),
            "high_attendance_overlap_pairs": overlap_pairs,
            "sessions_per_room": room_counts,
        },
        "weights": WEIGHTS,
        "per_session": sorted(per_session, key=lambda x: x["session_id"]),
    }

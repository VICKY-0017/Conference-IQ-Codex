"""Algorithm A: greedy constraint-aware scheduling.

1. Compute each session's static domain (cells passing capacity, speaker/room availability, duration).
2. Process sessions in prerequisite (topological) order. Among sessions whose prerequisites are all
   decided, pick the one with the fewest static cells, then the highest attendance, then lowest id.
3. Place it in the currently feasible cell with the best incremental score (ties -> earliest slot,
   then lowest room id). Placements are never revised.
4. A session with no feasible cell is recorded as unscheduled with a reason. Dependents of an
   unscheduled session are unscheduled too (a prerequisite must take place first).
Sessions in a prerequisite cycle never become ready and are reported as such.
"""
from __future__ import annotations

import heapq
import time

from engine.models import Assignment, Problem, ScheduleResult
from engine.scoring import W_HIGH_OVERLAP, balance_penalty, high_attendance_ids, score_schedule, unary_score


def schedule_greedy(problem: Problem) -> ScheduleResult:
    t0 = time.perf_counter()
    sessions = problem.session_by_id
    domains = {s.id: problem.static_domain(s) for s in problem.sessions}
    high = high_attendance_ids(problem)

    # Only prerequisites that refer to existing sessions are considered.
    prereqs = {s.id: [p for p in s.prerequisite_ids if p in sessions] for s in problem.sessions}
    indeg = {sid: len(ps) for sid, ps in prereqs.items()}
    heap: list[tuple] = []

    def push(sid: int) -> None:
        heapq.heappush(heap, (len(domains[sid]), -sessions[sid].attendance, sid))

    for sid, d in indeg.items():
        if d == 0:
            push(sid)

    placed: dict[int, Assignment] = {}
    room_busy: dict[int, set[int]] = {r.id: set() for r in problem.rooms}  # room -> slot ids used
    speaker_slots: dict[int, set[int]] = {sp.id: set() for sp in problem.speakers}
    room_counts = {r.id: 0 for r in problem.rooms}
    high_in_slot: dict[int, int] = {t.id: 0 for t in problem.slots}
    unscheduled: dict[int, str] = {}
    decided: set[int] = set()
    cells_evaluated = 0

    while heap:
        _, _, sid = heapq.heappop(heap)
        s = sessions[sid]
        decided.add(sid)
        missing = [p for p in prereqs[sid] if p not in placed]
        if missing:
            unscheduled[sid] = f"prerequisite session(s) {missing} could not be scheduled"
        elif not domains[sid]:
            unscheduled[sid] = problem.unary_failure_reason(s)
        else:
            sp = problem.speaker_by_id[s.speaker_id]
            best = None
            reasons = {"room": 0, "speaker": 0, "prerequisite": 0, "max_sessions": 0}
            if len(speaker_slots[sp.id]) >= sp.max_sessions:
                reasons["max_sessions"] = len(domains[sid])
            else:
                earliest = max((problem.slot_by_id[placed[p].slot_id].abs_end for p in prereqs[sid]), default=None)
                bal_before = balance_penalty(room_counts.values())
                for rid, tid in domains[sid]:
                    cells_evaluated += 1
                    slot = problem.slot_by_id[tid]
                    if any(u in problem.slot_overlap[tid] for u in room_busy[rid]):
                        reasons["room"] += 1
                        continue
                    if any(u in problem.slot_overlap[tid] for u in speaker_slots[sp.id]):
                        reasons["speaker"] += 1
                        continue
                    if earliest is not None and slot.abs_start < earliest:
                        reasons["prerequisite"] += 1
                        continue
                    delta = unary_score(problem, s, rid, tid)
                    if sid in high:
                        delta -= W_HIGH_OVERLAP * sum(high_in_slot[u] for u in problem.slot_overlap[tid])
                    room_counts[rid] += 1
                    delta -= balance_penalty(room_counts.values()) - bal_before
                    room_counts[rid] -= 1
                    key = (round(delta, 9), -slot.abs_start, -rid)
                    if best is None or key > best[0]:
                        best = (key, rid, tid)
            if best is None:
                blocked = ", ".join(f"{k}: {v}" for k, v in reasons.items() if v)
                unscheduled[sid] = f"all {len(domains[sid])} candidate cells blocked by earlier placements ({blocked})"
            else:
                _, rid, tid = best
                placed[sid] = Assignment(sid, rid, tid)
                room_busy[rid].add(tid)
                speaker_slots[sp.id].add(tid)
                room_counts[rid] += 1
                if sid in high:
                    high_in_slot[tid] += 1
        for dep in problem.dependents.get(sid, []):
            indeg[dep] -= 1
            if indeg[dep] == 0:
                push(dep)

    for s in problem.sessions:
        if s.id not in decided:
            unscheduled[s.id] = "part of a prerequisite cycle (or depends on one)"

    assignments = sorted(placed.values(), key=lambda a: a.session_id)
    score = score_schedule(problem, assignments)
    status = "feasible" if not unscheduled else "partial"
    return ScheduleResult(
        algorithm="greedy",
        status=status,
        assignments=assignments,
        unscheduled=[{"session_id": k, "reason": v} for k, v in sorted(unscheduled.items())],
        score=score,
        runtime_ms=(time.perf_counter() - t0) * 1000,
        stats={"cells_evaluated": cells_evaluated, "sessions": len(problem.sessions)},
    )

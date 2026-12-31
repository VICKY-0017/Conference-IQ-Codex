"""Algorithm B: backtracking search with constraint propagation and branch-and-bound.

Pipeline
  1. Static domains: cells passing capacity, speaker/room availability and duration.
  2. Pre-search propagation (each step is a sound proof):
       * sessions with an empty static domain cannot be placed;
       * sessions in a prerequisite cycle cannot be placed;
       * precedence bounds-consistency: a session's cells must start after the earliest possible
         end of each prerequisite (and vice versa), iterated to a fixpoint;
       * dependents of unplaceable sessions cannot be placed;
       * a speaker with more remaining sessions than max_sessions makes the instance infeasible;
       * pigeonhole: more sessions than distinct candidate cells makes the instance infeasible.
  3. Depth-first search over the remaining sessions:
       * variable ordering: MRV (fewest remaining cells), ties by constraint degree, then attendance;
       * value ordering: best incremental preference score first;
       * forward checking after every placement removes room collisions, speaker clashes,
         prerequisite-order violations and exhausted speaker quotas from unplaced sessions; an empty
         domain triggers a backtrack;
       * branch-and-bound: once a complete schedule exists, a branch is pruned when
         score_so_far + sum(best remaining unary score) - min_balance_penalty <= best_complete_score.
         All penalties are non-negative and only grow, so the bound is optimistic (admissible).
  4. Time and node limits stop the search.

Statuses (never claims more than was proven):
  optimal       complete schedule found AND search exhausted: no strictly better schedule exists
  feasible      complete schedule found but a limit stopped the search before exhaustion
  limit_reached a limit stopped the search before any complete schedule was found
  infeasible    proven impossible (pre-search proof or exhausted search without a complete schedule)
"""
from __future__ import annotations

import time
from typing import Optional

from engine.models import Assignment, Problem, ScheduleResult
from engine.scoring import (
    W_HIGH_OVERLAP,
    balance_penalty,
    high_attendance_ids,
    min_balance_penalty,
    score_schedule,
    unary_score,
)

EPS = 1e-9


class _LimitHit(Exception):
    pass


class _Done(Exception):
    pass


def _find_cycle_members(ids: list[int], prereqs: dict[int, list[int]], dependents: dict[int, list[int]]) -> set[int]:
    indeg = {i: len(prereqs[i]) for i in ids}
    queue = [i for i in ids if indeg[i] == 0]
    seen = set()
    while queue:
        i = queue.pop()
        seen.add(i)
        for d in dependents.get(i, []):
            if d in indeg:
                indeg[d] -= 1
                if indeg[d] == 0:
                    queue.append(d)
    return set(ids) - seen


def schedule_backtracking(problem: Problem, time_limit_s: float = 10.0, node_limit: int = 200_000) -> ScheduleResult:
    t0 = time.perf_counter()
    deadline = t0 + time_limit_s
    S = problem.session_by_id
    slot = problem.slot_by_id
    overlap = problem.slot_overlap
    prereqs = {s.id: [p for p in s.prerequisite_ids if p in S] for s in problem.sessions}
    dependents = {sid: [d for d in ds if d in S] for sid, ds in problem.dependents.items()}
    high = high_attendance_ids(problem)
    proofs: list[str] = []
    unplaceable: dict[int, str] = {}

    domains: dict[int, set[tuple[int, int]]] = {s.id: set(problem.static_domain(s)) for s in problem.sessions}
    for s in problem.sessions:
        if not domains[s.id]:
            unplaceable[s.id] = problem.unary_failure_reason(s)
    for sid in _find_cycle_members([s.id for s in problem.sessions], prereqs, dependents):
        unplaceable.setdefault(sid, "part of a prerequisite cycle (or depends on one)")

    def propagate_unplaceable() -> None:
        stack = list(unplaceable)
        while stack:
            x = stack.pop()
            for d in dependents.get(x, []):
                if d not in unplaceable:
                    unplaceable[d] = f"prerequisite session {x} cannot be scheduled"
                    stack.append(d)

    propagate_unplaceable()

    # precedence bounds-consistency to a fixpoint
    changed = True
    while changed:
        changed = False
        for sid in S:
            if sid in unplaceable:
                continue
            for p in prereqs[sid]:
                if p in unplaceable:
                    continue
                min_end_p = min(slot[t].abs_end for _, t in domains[p])
                keep = {c for c in domains[sid] if slot[c[1]].abs_start >= min_end_p}
                if len(keep) != len(domains[sid]):
                    domains[sid], changed = keep, True
                if not keep:
                    unplaceable[sid] = f"no slot starts after prerequisite {p} can finish"
                    break
                max_start_s = max(slot[t].abs_start for _, t in domains[sid])
                keep_p = {c for c in domains[p] if slot[c[1]].abs_end <= max_start_s}
                if len(keep_p) != len(domains[p]):
                    domains[p], changed = keep_p, True
                if not keep_p:
                    unplaceable[p] = f"no slot ends early enough before dependent {sid}"
                    break
        if changed:
            propagate_unplaceable()
    if unplaceable:
        proofs.append(f"{len(unplaceable)} session(s) have no valid placement (domain/cycle/precedence)")

    active = [s.id for s in problem.sessions if s.id not in unplaceable]

    # speaker quota proof
    by_speaker: dict[int, list[int]] = {}
    for sid in active:
        by_speaker.setdefault(S[sid].speaker_id, []).append(sid)
    for spid, sids in by_speaker.items():
        mx = problem.speaker_by_id[spid].max_sessions
        if len(sids) > mx:
            proofs.append(f"speaker {spid} has {len(sids)} sessions but max_sessions={mx}")
            for extra in sorted(sids)[mx:]:
                unplaceable[extra] = f"speaker {spid} exceeds max_sessions ({mx})"
    propagate_unplaceable()
    active = [s.id for s in problem.sessions if s.id not in unplaceable]

    union_cells = set().union(*(domains[i] for i in active)) if active else set()
    max_depth = len(active)
    if len(active) > len(union_cells):
        proofs.append(f"pigeonhole: {len(active)} sessions but only {len(union_cells)} candidate cells")
        max_depth = len(union_cells)
    proven_infeasible = bool(proofs)

    unary = {sid: {c: unary_score(problem, S[sid], c[0], c[1]) for c in domains[sid]} for sid in active}
    speaker_of = {sid: S[sid].speaker_id for sid in active}
    same_speaker = {sid: [o for o in by_speaker.get(speaker_of[sid], []) if o != sid and o in unary] for sid in active}
    degree = {sid: len(same_speaker[sid]) + len(prereqs[sid]) + len(dependents.get(sid, [])) for sid in active}
    room_ids = [r.id for r in problem.rooms]
    bal_lb = min_balance_penalty(len(active), len(room_ids))

    # mutable search state
    unplaced = set(active)
    assign: dict[int, tuple[int, int]] = {}
    room_counts = {r: 0 for r in room_ids}
    speaker_count: dict[int, int] = {}
    high_in_slot = {t.id: 0 for t in problem.slots}
    st = {"nodes": 0, "backtracks": 0, "pruned": 0, "fc_failures": 0, "solutions": 0, "max_depth_reached": 0}
    best: dict = {"total": None, "assign": None}
    deepest: dict = {"depth": -1, "score": float("-inf"), "assign": {}}
    cur = [0.0]

    def place(sid: int, cell: tuple[int, int]) -> tuple[bool, list[tuple[int, tuple[int, int]]]]:
        r, t = cell
        removed: list[tuple[int, tuple[int, int]]] = []
        ok = True
        ov = overlap[t]
        sp = speaker_of[sid]
        quota_full = speaker_count.get(sp, 0) + 1 >= problem.speaker_by_id[sp].max_sessions
        t_start, t_end = slot[t].abs_start, slot[t].abs_end
        for u in unplaced:
            if u == sid:
                continue
            du = domains[u]
            for t2 in ov:  # room collision
                c = (r, t2)
                if c in du:
                    du.discard(c)
                    removed.append((u, c))
            if speaker_of[u] == sp:
                if quota_full:
                    for c in list(du):
                        du.discard(c)
                        removed.append((u, c))
                else:
                    for c in [c for c in du if c[1] in ov]:
                        du.discard(c)
                        removed.append((u, c))
            if not du:
                ok = False
        for d in dependents.get(sid, []):
            if d in unplaced:
                for c in [c for c in domains[d] if slot[c[1]].abs_start < t_end]:
                    domains[d].discard(c)
                    removed.append((d, c))
                if not domains[d]:
                    ok = False
        for p in prereqs[sid]:
            if p in unplaced:
                for c in [c for c in domains[p] if slot[c[1]].abs_end > t_start]:
                    domains[p].discard(c)
                    removed.append((p, c))
                if not domains[p]:
                    ok = False
        return ok, removed

    def incremental(sid: int, cell: tuple[int, int]) -> float:
        v = unary[sid][cell]
        if sid in high:
            v -= W_HIGH_OVERLAP * sum(high_in_slot[u] for u in overlap[cell[1]])
        return v

    def check_limits() -> None:
        if st["nodes"] >= node_limit or time.perf_counter() > deadline:
            raise _LimitHit()

    def search(depth: int) -> None:
        if depth > deepest["depth"] or (depth == deepest["depth"] and cur[0] > deepest["score"]):
            deepest.update(depth=depth, score=cur[0], assign=dict(assign))
        st["max_depth_reached"] = max(st["max_depth_reached"], depth)
        if proven_infeasible and depth >= max_depth:
            raise _Done()  # best possible partial reached; nothing more to learn
        if not unplaced:
            total = cur[0] - balance_penalty(room_counts.values())
            st["solutions"] += 1
            if best["total"] is None or total > best["total"] + EPS:
                best.update(total=total, assign=dict(assign))
            return
        if best["total"] is not None:
            optimistic = cur[0] + sum(max(unary[u][c] for c in domains[u]) for u in unplaced) - bal_lb
            if optimistic <= best["total"] + EPS:
                st["pruned"] += 1
                return
        sid = min(unplaced, key=lambda u: (len(domains[u]), -degree[u], -S[u].attendance, u))
        cells = sorted(domains[sid], key=lambda c: (-incremental(sid, c), slot[c[1]].abs_start, c[0]))
        for cell in cells:
            st["nodes"] += 1
            check_limits()
            inc = incremental(sid, cell)
            ok, removed = place(sid, cell)
            r, t = cell
            unplaced.discard(sid)
            assign[sid] = cell
            room_counts[r] += 1
            speaker_count[speaker_of[sid]] = speaker_count.get(speaker_of[sid], 0) + 1
            if sid in high:
                high_in_slot[t] += 1
            cur[0] += inc
            try:
                if ok:
                    search(depth + 1)
                else:
                    st["fc_failures"] += 1
                    # the placement itself is consistent; only the future is doomed. Keep it as a
                    # candidate partial schedule (matters for proven-infeasible instances).
                    if depth + 1 > deepest["depth"] or (depth + 1 == deepest["depth"] and cur[0] > deepest["score"]):
                        deepest.update(depth=depth + 1, score=cur[0], assign=dict(assign))
                    if proven_infeasible and depth + 1 >= max_depth:
                        raise _Done()
            finally:
                cur[0] -= inc
                if sid in high:
                    high_in_slot[t] -= 1
                speaker_count[speaker_of[sid]] -= 1
                room_counts[r] -= 1
                del assign[sid]
                unplaced.add(sid)
                for u, c in removed:
                    domains[u].add(c)
        st["backtracks"] += 1

    exhausted = False
    limit_hit = False
    try:
        search(0)
        exhausted = True
    except _LimitHit:
        limit_hit = True
    except _Done:
        exhausted = False

    if best["assign"] is not None:
        final = best["assign"]
    else:
        final = dict(deepest["assign"])
        # a partial schedule must not contain a session whose prerequisite is missing
        changed = True
        while changed:
            changed = False
            for sid in list(final):
                if any(p not in final for p in prereqs[sid]):
                    del final[sid]
                    changed = True

    if proven_infeasible:
        status = "infeasible"
    elif best["assign"] is not None:
        status = "optimal" if exhausted else "feasible"
    elif exhausted:
        status = "infeasible"
        proofs.append("exhaustive search found no complete schedule")
    else:
        status = "limit_reached"

    assignments = sorted((Assignment(sid, c[0], c[1]) for sid, c in final.items()), key=lambda a: a.session_id)
    placed_ids = {a.session_id for a in assignments}
    unscheduled = []
    for s in problem.sessions:
        if s.id in placed_ids:
            continue
        if s.id in unplaceable:
            reason = unplaceable[s.id]
        elif status == "limit_reached":
            reason = "search limit reached before this session could be placed in a complete schedule"
        else:
            reason = "no placement compatible with the other sessions was found"
        unscheduled.append({"session_id": s.id, "reason": reason})

    elapsed = time.perf_counter() - t0
    stats = {
        **st,
        "exhausted": exhausted,
        "limit_hit": limit_hit,
        "time_limit_s": time_limit_s,
        "node_limit": node_limit,
        "proofs": proofs,
        "best_complete_found": best["assign"] is not None,
        "sessions": len(problem.sessions),
    }
    return ScheduleResult(
        algorithm="backtracking",
        status=status,
        assignments=assignments,
        unscheduled=unscheduled,
        score=score_schedule(problem, assignments),
        runtime_ms=elapsed * 1000,
        stats=stats,
    )


def run(problem: Problem, time_limit_s: Optional[float] = None, node_limit: Optional[int] = None) -> ScheduleResult:
    return schedule_backtracking(problem, time_limit_s or 10.0, node_limit or 200_000)

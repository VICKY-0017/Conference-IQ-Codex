"""Reproducible randomized instances for stress testing.

`generate_random_case(seed)`:
  * seeds with seed % 4 != 3 (75%) are FEASIBLE by construction: a random ground-truth schedule is
    built first and every constraint is derived so that the ground truth satisfies it;
  * seeds with seed % 4 == 3 (25%) are deliberately IMPOSSIBLE; the kind cycles through
    capacity, overload, speaker and prerequisite (cycle or time-impossible precedence).
"""
from __future__ import annotations

import random

from engine.datasets import Dataset
from engine.models import Assignment, Problem, Room, Session, Speaker, TimeSlot

IMPOSSIBLE_KINDS = ["capacity", "overload", "speaker", "prerequisite"]
TIMES = [("09:00", "10:30"), ("11:00", "12:30"), ("14:00", "15:30")]
DAYS = ["2025-03-10", "2025-03-11"]


def expected_class(seed: int) -> str:
    if seed % 4 != 3:
        return "feasible"
    return "impossible_" + IMPOSSIBLE_KINDS[(seed // 4) % 4]


def generate_random_case(seed: int) -> Dataset:
    rng = random.Random(10_000 + seed)
    n_days = rng.choice([1, 2])
    per_day = rng.randint(2, 3)
    slots = [TimeSlot(i * per_day + j + 1, DAYS[i], *TIMES[j]) for i in range(n_days) for j in range(per_day)]
    slot_ids = [t.id for t in slots]
    n_rooms = rng.randint(1, 4)
    caps = sorted(rng.randint(30, 300) for _ in range(n_rooms))
    cells = [(r + 1, t) for r in range(n_rooms) for t in slot_ids]
    n_sessions = max(1, round(len(cells) * rng.uniform(0.5, 1.0)))
    gt_cells = rng.sample(cells, n_sessions)
    gt_cells.sort(key=lambda c: (c[1], c[0]))

    n_speakers = rng.randint(n_rooms, n_rooms + 6)
    pool = list(range(1, n_speakers + 1))
    speaker_of: list[int] = []
    by_slot: dict[int, list[int]] = {}
    for idx, (_, t) in enumerate(gt_cells):
        by_slot.setdefault(t, []).append(idx)
    speaker_of = [0] * n_sessions
    for t, idxs in by_slot.items():
        for idx, sp in zip(idxs, rng.sample(pool, len(idxs))):
            speaker_of[idx] = sp

    slot_by_id = {t.id: t for t in slots}
    sessions_raw = []
    for idx, (rid, tid) in enumerate(gt_cells):
        cap = caps[rid - 1]
        sessions_raw.append({
            "id": idx + 1, "speaker": speaker_of[idx], "room": rid, "slot": tid,
            "att": rng.randint(max(1, int(cap * 0.3)), cap), "dur": rng.randint(30, 90), "prereq": [],
        })
    for s in sessions_raw:
        earlier = [p for p in sessions_raw if slot_by_id[p["slot"]].abs_end <= slot_by_id[s["slot"]].abs_start]
        if earlier and rng.random() < 0.2:
            s["prereq"] = sorted({rng.choice(earlier)["id"]})

    used_speakers = sorted({s["speaker"] for s in sessions_raw})
    speakers = []
    for sp in used_speakers:
        own = {s["slot"] for s in sessions_raw if s["speaker"] == sp}
        extra = {t for t in slot_ids if t not in own and rng.random() < 0.4}
        n_own = sum(1 for s in sessions_raw if s["speaker"] == sp)
        speakers.append(Speaker(sp, f"Speaker {sp}", frozenset(own | extra), n_own + rng.randint(0, 1)))

    rooms = []
    for r in range(1, n_rooms + 1):
        own = {s["slot"] for s in sessions_raw if s["room"] == r}
        extra = {t for t in slot_ids if t not in own and rng.random() < 0.8}
        rooms.append(Room(r, f"Room {r}", caps[r - 1], frozenset(own | extra)))

    expected = expected_class(seed)
    kind = expected.removeprefix("impossible_") if expected != "feasible" else None
    next_speaker = max(used_speakers) + 1
    ground_truth: list[Assignment] | None = [Assignment(s["id"], s["room"], s["slot"]) for s in sessions_raw]

    if kind == "capacity":
        victim = rng.choice(sessions_raw)
        victim["att"] = max(caps) + rng.randint(1, 100)
    elif kind == "overload":
        rooms = [Room(r.id, r.name, r.capacity, frozenset(slot_ids)) for r in rooms]
        total_cells = len(rooms) * len(slot_ids)
        nid = len(sessions_raw) + 1
        while len(sessions_raw) <= total_cells:
            speakers.append(Speaker(next_speaker, f"Speaker {next_speaker}", frozenset(slot_ids), 3))
            sessions_raw.append({"id": nid, "speaker": next_speaker, "room": None, "slot": None,
                                 "att": 1, "dur": 30, "prereq": []})
            nid += 1
            next_speaker += 1
    elif kind == "speaker":
        victim = rng.choice(sessions_raw)
        speakers.append(Speaker(next_speaker, f"Speaker {next_speaker} (unavailable)", frozenset(), 3))
        victim["speaker"] = next_speaker
    elif kind == "prerequisite":
        if len(sessions_raw) >= 2 and (seed // 16) % 2 == 0:
            a, b = rng.sample(sessions_raw, 2)
            a["prereq"] = sorted(set(a["prereq"]) | {b["id"]})
            b["prereq"] = sorted(set(b["prereq"]) | {a["id"]})
        else:
            # a session that can only run in the very first slot but has a prerequisite
            first = slots[0].id
            nid = len(sessions_raw) + 1
            speakers.append(Speaker(next_speaker, f"Speaker {next_speaker}", frozenset({first}), 3))
            rooms = [Room(r.id, r.name, r.capacity, r.availability | {first}) for r in rooms]
            sessions_raw.append({"id": nid, "speaker": next_speaker, "room": None, "slot": None,
                                 "att": 1, "dur": 30, "prereq": [sessions_raw[0]["id"]]})
    if kind is not None:
        ground_truth = None

    sessions = []
    for s in sessions_raw:
        sp_av = next(x.availability for x in speakers if x.id == s["speaker"])
        pref = frozenset(rng.sample(sorted(sp_av), min(len(sp_av), rng.randint(0, 2)))) if sp_av else frozenset()
        pref_room = rng.choice([None, rng.randint(1, n_rooms)])
        sessions.append(Session(s["id"], f"Random Session {s['id']}", s["speaker"], s["att"], s["dur"],
                                tuple(s["prereq"]), pref, pref_room))

    problem = Problem(sessions, sorted(speakers, key=lambda x: x.id), rooms, slots, name=f"random_{seed}")
    return Dataset(f"random_{seed}", f"randomized case seed={seed} ({expected})", problem, ground_truth, expected,
                   {"seed": seed, "cells": n_rooms * len(slots)})

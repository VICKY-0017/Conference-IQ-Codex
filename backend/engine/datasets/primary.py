"""Primary sample dataset: 24 sessions, 12 speakers, 4 rooms, 6 slots over two days (seed 42).

Construction (ground truth first, then constraints derived from it):
  1. Fix the calendar (2 days x 3 slots) and rooms (capacities 40/80/150/300, available all slots).
  2. Give each of 12 speakers exactly two sessions in two different slots, four per slot.
  3. Randomly permute the four sessions of each slot over the four rooms -> ground-truth cell.
  4. Attendance is drawn in [40%, 95%] of the ground-truth room capacity, so it always fits there.
  5. Speaker availability = ground-truth slots + 0..3 random extra slots.
  6. Prerequisites only point from a session in an earlier slot to one in a later slot; one
     prerequisite edge is forced to cross from day 1 to day 2.
  7. Preferred slots (1-2 from the speaker's availability) and preferred room (50% of sessions, any
     room large enough) are random and not tuned towards either algorithm.

Note: 24 sessions in 4 x 6 = 24 room-slot cells is inherently tight. That comes from the project
specification, not from tuning. Every cell must be used in any complete schedule.
"""
from __future__ import annotations

import random

from engine.datasets import Dataset
from engine.models import Assignment, Problem, Room, Session, Speaker, TimeSlot

DAYS = ["2025-03-10", "2025-03-11"]
TIMES = [("09:00", "10:30"), ("11:00", "12:30"), ("14:00", "15:30")]

ROOM_SPECS = [
    ("Seminar Room A", 40, ("whiteboard", "tv screen")),
    ("Workshop Lab B", 80, ("projector", "workstations")),
    ("Lecture Hall C", 150, ("projector", "microphone")),
    ("Main Auditorium", 300, ("projector", "microphone", "stage lighting", "recording")),
]

SPEAKER_SPECS = [
    ("Dr. Aisha Rahman", ("machine learning", "nlp")),
    ("Prof. Marco Bellini", ("distributed systems",)),
    ("Priya Natarajan", ("frontend", "accessibility")),
    ("Dr. Kenji Watanabe", ("databases", "query optimization")),
    ("Sofia Martinez", ("devops", "kubernetes")),
    ("Dr. Liam O'Connor", ("security", "cryptography")),
    ("Fatima Zahra", ("data engineering",)),
    ("Arjun Mehta", ("mobile", "ux")),
    ("Dr. Elena Petrova", ("operations research", "optimization")),
    ("Noah Williams", ("cloud architecture",)),
    ("Grace Kim", ("product management", "analytics")),
    ("Dr. Samuel Okafor", ("computer vision", "robotics")),
]

TOPICS = {
    "machine learning": ["Foundations of Machine Learning", "Production ML Pipelines"],
    "distributed systems": ["Consensus Algorithms in Practice", "Designing Fault-Tolerant Services"],
    "frontend": ["Modern Frontend Architecture", "Building Accessible Web Apps"],
    "databases": ["Database Internals 101", "Advanced Query Optimization"],
    "devops": ["Kubernetes Essentials", "GitOps and Continuous Delivery"],
    "security": ["Applied Cryptography Basics", "Threat Modeling Workshop"],
    "data engineering": ["Streaming Data Architectures", "Data Quality at Scale"],
    "mobile": ["Cross-Platform Mobile Development", "Mobile UX Patterns"],
    "operations research": ["Introduction to Optimization", "Constraint Programming for Scheduling"],
    "cloud architecture": ["Cloud Cost Engineering", "Multi-Region Cloud Design"],
    "product management": ["Data-Driven Product Decisions", "Metrics that Matter"],
    "computer vision": ["Computer Vision Fundamentals", "Robotics Perception Systems"],
}

SEED = 42


def build_calendar() -> list[TimeSlot]:
    slots, sid = [], 1
    for d in DAYS:
        for start, end in TIMES:
            slots.append(TimeSlot(id=sid, date=d, start=start, end=end))
            sid += 1
    return slots


def generate_primary(seed: int = SEED) -> Dataset:
    rng = random.Random(seed)
    slots = build_calendar()
    slot_ids = [t.id for t in slots]
    rooms = [Room(id=i + 1, name=n, capacity=c, availability=frozenset(slot_ids), equipment=e)
             for i, (n, c, e) in enumerate(ROOM_SPECS)]

    # Step 2: each speaker gets two distinct slots; every slot gets exactly 4 speakers.
    n_speakers = len(SPEAKER_SPECS)
    while True:
        pool = [sp for sp in range(1, n_speakers + 1) for _ in range(2)]
        rng.shuffle(pool)
        per_slot = [pool[i * 4:(i + 1) * 4] for i in range(len(slots))]
        if all(len(set(g)) == 4 for g in per_slot):
            break

    # Step 3: rooms within slot; build ground truth.
    gt_cells: list[tuple[int, int, int]] = []  # (speaker, room, slot)
    for slot, speakers in zip(slots, per_slot):
        room_order = [r.id for r in rooms]
        rng.shuffle(room_order)
        for sp, rid in zip(speakers, room_order):
            gt_cells.append((sp, rid, slot.id))

    # sessions ordered by speaker then slot for stable ids
    gt_cells.sort(key=lambda x: (x[0], x[2]))
    speaker_topic_idx = {sp: 0 for sp in range(1, n_speakers + 1)}
    room_cap = {r.id: r.capacity for r in rooms}
    slot_of: dict[int, int] = {}
    raw_sessions = []
    for sess_id, (sp, rid, tid) in enumerate(gt_cells, start=1):
        name, expertise = SPEAKER_SPECS[sp - 1]
        topic = TOPICS[expertise[0]][speaker_topic_idx[sp]]
        speaker_topic_idx[sp] += 1
        cap = room_cap[rid]
        attendance = rng.randint(max(10, int(cap * 0.40)), int(cap * 0.95))
        duration = rng.choice([45, 60, 75, 90])
        raw_sessions.append(dict(id=sess_id, title=topic, speaker_id=sp, attendance=attendance,
                                 duration=duration, room=rid, slot=tid))
        slot_of[sess_id] = tid

    # Step 5: speaker availability
    speakers = []
    for sp in range(1, n_speakers + 1):
        own = {s["slot"] for s in raw_sessions if s["speaker_id"] == sp}
        others = [t for t in slot_ids if t not in own]
        extra = set(rng.sample(others, rng.randint(0, 3)))
        name, expertise = SPEAKER_SPECS[sp - 1]
        speakers.append(Speaker(id=sp, name=name, availability=frozenset(own | extra),
                                max_sessions=rng.choice([2, 3]), expertise=expertise))
    avail = {s.id: s.availability for s in speakers}
    slot_by_id = {t.id: t for t in slots}

    # Step 6: prerequisites (earlier ground-truth slot -> later ground-truth slot)
    prereqs: dict[int, list[int]] = {s["id"]: [] for s in raw_sessions}
    day1 = [s for s in raw_sessions if slot_by_id[s["slot"]].date == DAYS[0]]
    day2 = [s for s in raw_sessions if slot_by_id[s["slot"]].date == DAYS[1]]
    a, b = rng.choice(day1), rng.choice(day2)  # forced cross-day edge
    prereqs[b["id"]].append(a["id"])
    candidates = [s for s in raw_sessions if s["slot"] > 1 and s["id"] != b["id"]]
    for s in rng.sample(candidates, 5):
        earlier = [p for p in raw_sessions if slot_by_id[p["slot"]].abs_end <= slot_by_id[s["slot"]].abs_start]
        p = rng.choice(earlier)
        if p["id"] not in prereqs[s["id"]]:
            prereqs[s["id"]].append(p["id"])

    # Step 7: preferences
    sessions = []
    for s in raw_sessions:
        sp_avail = sorted(avail[s["speaker_id"]])
        pref_slots = frozenset(rng.sample(sp_avail, min(len(sp_avail), rng.randint(1, 2))))
        pref_room = None
        if rng.random() < 0.5:
            fitting = [r.id for r in rooms if r.capacity >= s["attendance"]]
            pref_room = rng.choice(fitting)
        name = SPEAKER_SPECS[s["speaker_id"] - 1][0]
        sessions.append(Session(
            id=s["id"], title=s["title"], speaker_id=s["speaker_id"], attendance=s["attendance"],
            duration=s["duration"], prerequisite_ids=tuple(sorted(prereqs[s["id"]])),
            preferred_slot_ids=pref_slots, preferred_room_id=pref_room,
            description=f"{s['title']} presented by {name}.",
        ))

    ground_truth = [Assignment(s["id"], s["room"], s["slot"]) for s in raw_sessions]
    problem = Problem(sessions=sessions, speakers=speakers, rooms=rooms, slots=slots, name="primary")
    return Dataset(
        name="primary",
        description="Primary sample dataset: 24 sessions, 12 speakers, 4 rooms, 6 slots over two days. "
                    "Generated with seed 42 from a hidden valid schedule; not tuned for either algorithm.",
        problem=problem,
        ground_truth=ground_truth,
        expected="feasible",
        notes={"seed": seed, "cells": len(rooms) * len(slots)},
    )

"""Reproducible dataset generators (pure Python).

Each generator returns a `Dataset` with the problem, an optional ground-truth schedule (used only by
tests as feasibility proof, never as algorithm input) and a description.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from engine.models import Assignment, Problem


@dataclass
class Dataset:
    name: str
    description: str
    problem: Problem
    ground_truth: Optional[list[Assignment]] = None
    expected: str = "feasible"  # feasible | impossible_<kind> | empty
    notes: dict = field(default_factory=dict)


def get_dataset(name: str) -> Dataset:
    from engine.datasets.benchmarks import BENCHMARKS
    from engine.datasets.primary import generate_primary

    if name == "primary":
        return generate_primary()
    if name in BENCHMARKS:
        return BENCHMARKS[name]()
    raise KeyError(name)


def list_datasets() -> list[dict]:
    from engine.datasets.benchmarks import BENCHMARKS

    out = []
    for name in ["primary", *BENCHMARKS]:
        d = get_dataset(name)
        out.append({
            "name": d.name,
            "description": d.description,
            "expected": d.expected,
            "sessions": len(d.problem.sessions),
            "speakers": len(d.problem.speakers),
            "rooms": len(d.problem.rooms),
            "timeslots": len(d.problem.slots),
        })
    return out

"""Stage 3b/3c: greedy and backtracking schedulers, judged by the independent validator."""
import itertools

import pytest

from app.adapter import assignments_to_dicts, validator_data_from_problem
from engine.backtracking import schedule_backtracking
from engine.datasets import get_dataset
from engine.greedy import schedule_greedy
from engine.models import Assignment, Problem
from engine.scoring import score_schedule
from tests.helpers import problem, room, session, slots, speaker
from validator import validate_schedule

ALGOS = {
    "greedy": schedule_greedy,
    "backtracking": lambda p: schedule_backtracking(p, time_limit_s=5, node_limit=100_000),
}


def check(p: Problem, result):
    rep = validate_schedule(validator_data_from_problem(p), assignments_to_dicts(result.assignments))
    assert rep["summary"]["conflict_count"] == 0, rep["issues"]
    placed = {a.session_id for a in result.assignments}
    unsched = {u["session_id"] for u in result.unscheduled}
    assert placed.isdisjoint(unsched)
    assert placed | unsched == {s.id for s in p.sessions}  # every session placed or explained
    assert all(u["reason"] for u in result.unscheduled)
    return rep


def small_feasible():
    return problem(
        [session(1, 1, att=40), session(2, 2, att=80, prereq=[1]), session(3, 1, att=20, pref_slots=[2])],
        [speaker(1, [1, 2]), speaker(2, [1, 2])],
        [room(1, 100, [1, 2]), room(2, 50, [1, 2])],
        slots(2),
    )


@pytest.mark.parametrize("algo", ALGOS)
def test_small_feasible_input_gets_valid_complete_schedule(algo):
    p = small_feasible()
    r = ALGOS[algo](p)
    rep = check(p, r)
    assert rep["valid"] and not r.unscheduled
    assert r.status in ("feasible", "optimal")


@pytest.mark.parametrize("algo", ALGOS)
@pytest.mark.parametrize("name, bad_session", [("impossible_capacity", 1), ("impossible_speaker", 2),
                                               ("impossible_overload", None)])
def test_impossible_inputs_report_unscheduled_instead_of_crashing(algo, name, bad_session):
    p = get_dataset(name).problem
    r = ALGOS[algo](p)
    check(p, r)
    assert r.unscheduled
    if bad_session is not None:
        assert bad_session in {u["session_id"] for u in r.unscheduled}
    if algo == "backtracking":
        assert r.status == "infeasible"
    else:
        assert r.status == "partial"


@pytest.mark.parametrize("algo", ALGOS)
def test_empty_dataset(algo):
    p = Problem([], [], [], [])
    r = ALGOS[algo](p)
    assert r.assignments == [] and r.unscheduled == []
    assert r.status == ("optimal" if algo == "backtracking" else "feasible")
    assert validate_schedule(validator_data_from_problem(p), [])["valid"]


@pytest.mark.parametrize("algo", ALGOS)
def test_boundary_attendance_equals_capacity_and_duration_equals_slot(algo):
    p = problem([session(1, 1, att=100, dur=90)], [speaker(1, [1])], [room(1, 100, [1])], slots(1))
    r = ALGOS[algo](p)
    assert check(p, r)["valid"] and r.assignments == [Assignment(1, 1, 1)]
    # one more attendee / one more minute -> impossible
    for s in (session(1, 1, att=101, dur=90), session(1, 1, att=100, dur=91)):
        p2 = problem([s], [speaker(1, [1])], [room(1, 100, [1])], slots(1))
        r2 = ALGOS[algo](p2)
        assert r2.assignments == [] and len(r2.unscheduled) == 1


@pytest.mark.parametrize("algo", ALGOS)
def test_prerequisite_cycle_and_speaker_quota(algo):
    cyc = problem([session(1, 1, prereq=[2]), session(2, 2, prereq=[1]), session(3, 1)],
                  [speaker(1, [1, 2]), speaker(2, [1, 2])], [room(1, 100, [1, 2])], slots(2))
    r = ALGOS[algo](cyc)
    check(cyc, r)
    assert {u["session_id"] for u in r.unscheduled} >= {1, 2}
    quota = problem([session(1, 1), session(2, 1), session(3, 1)], [speaker(1, [1, 2, 3], max_sessions=2)],
                    [room(1, 100, [1, 2, 3])], slots(3))
    r = ALGOS[algo](quota)
    check(quota, r)
    assert len(r.assignments) == 2 and len(r.unscheduled) == 1


def test_greedy_trap_backtracking_recovers_where_greedy_gets_stuck():
    p = get_dataset("greedy_trap").problem
    g, b = schedule_greedy(p), schedule_backtracking(p)
    check(p, g)
    check(p, b)
    assert g.status == "partial" and [u["session_id"] for u in g.unscheduled] == [2]
    assert b.status == "optimal" and not b.unscheduled


def test_node_limit_never_claims_optimal():
    p = get_dataset("primary").problem
    r = schedule_backtracking(p, time_limit_s=30, node_limit=30)
    check(p, r)
    assert r.status in ("feasible", "limit_reached")
    assert r.stats["exhausted"] is False and r.stats["limit_hit"] is True


def test_limit_reached_before_first_solution():
    p = get_dataset("primary").problem
    r = schedule_backtracking(p, time_limit_s=30, node_limit=5)  # cannot place 24 sessions in 5 nodes
    check(p, r)
    assert r.status == "limit_reached" and r.unscheduled


def _brute_force_best(p: Problem) -> float:
    vdata = validator_data_from_problem(p)
    cells = [(r.id, t.id) for r in p.rooms for t in p.slots]
    best = None
    for combo in itertools.product(cells, repeat=len(p.sessions)):
        assign = [Assignment(s.id, c[0], c[1]) for s, c in zip(p.sessions, combo)]
        if validate_schedule(vdata, assignments_to_dicts(assign))["valid"]:
            total = score_schedule(p, assign)["total"]
            best = total if best is None else max(best, total)
    return best


def test_optimal_claim_matches_brute_force():
    p = problem(
        [session(1, 1, att=60, pref_slots=[3], pref_room=2), session(2, 2, att=90, prereq=[1]),
         session(3, 3, att=30, pref_slots=[1]), session(4, 1, att=45, pref_room=1)],
        [speaker(1, [1, 2, 3]), speaker(2, [2, 3]), speaker(3, [1, 2, 3])],
        [room(1, 100, [1, 2, 3]), room(2, 60, [1, 2, 3])],
        slots(3),
    )
    r = schedule_backtracking(p, time_limit_s=10, node_limit=1_000_000)
    check(p, r)
    assert r.status == "optimal" and r.stats["exhausted"]
    assert r.score["total"] == pytest.approx(_brute_force_best(p), abs=1e-6)


def test_infeasible_proven_by_exhaustive_search():
    # 2 sessions of the same speaker, both only possible in slot 1 (speaker availability) -> clash
    p = problem([session(1, 1), session(2, 1)], [speaker(1, [1])], [room(1, 100, [1]), room(2, 100, [1])], slots(1))
    r = schedule_backtracking(p)
    check(p, r)
    assert r.status == "infeasible" and len(r.assignments) == 1


def test_primary_dataset_both_algorithms_valid():
    p = get_dataset("primary").problem
    g, b = schedule_greedy(p), schedule_backtracking(p, time_limit_s=10, node_limit=200_000)
    check(p, g)
    rep_b = check(p, b)
    assert b.status in ("optimal", "feasible")
    assert rep_b["valid"] and len(b.assignments) == 24
    if b.status == "optimal" and not g.unscheduled:
        assert b.score["total"] >= g.score["total"] - 1e-9

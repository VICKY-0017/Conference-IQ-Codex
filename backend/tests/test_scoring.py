"""Stage 3a: transparent scoring, hand-calculated."""
import pytest

from engine.models import Assignment, Problem
from engine.scoring import score_schedule
from tests.helpers import problem, room, session, slots, speaker


@pytest.fixture
def two_by_two():
    ts = slots(2)
    return problem(
        [session(1, 1, att=50, pref_slots=[1], pref_room=1), session(2, 2, att=50)],
        [speaker(1, [1, 2]), speaker(2, [1, 2])],
        [room(1, 100, [1, 2]), room(2, 50, [1, 2])],
        ts,
    )


def test_hand_calculated_best_schedule(two_by_two):
    # s1 @ R1/T1: 10 (slot) + 5 (room) + 5*50/100 = 17.5 ; s2 @ R2/T2: 5*50/50 = 5 ; balance [1,1] -> 0
    sc = score_schedule(two_by_two, [Assignment(1, 1, 1), Assignment(2, 2, 2)])
    assert sc["total"] == pytest.approx(22.5)
    assert sc["upper_bound"] == pytest.approx(22.5)
    assert sc["normalized"] == pytest.approx(100.0)
    assert sc["components"]["preferred_slot"] == 10 and sc["components"]["preferred_room"] == 5
    assert sc["metrics"]["preferred_slot_satisfied"] == 1 and sc["metrics"]["preferred_slot_requested"] == 1


def test_hand_calculated_room_balance_penalty(two_by_two):
    # both in R1: 17.5 + 2.5 - 2*pstdev([2,0]) = 20 - 2 = 18 -> 80% of 22.5
    sc = score_schedule(two_by_two, [Assignment(1, 1, 1), Assignment(2, 1, 2)])
    assert sc["components"]["room_balance_penalty"] == pytest.approx(-2.0)
    assert sc["total"] == pytest.approx(18.0)
    assert sc["normalized"] == pytest.approx(80.0)


def test_high_attendance_overlap_penalty():
    ts = slots(2)
    p = problem(
        [session(1, 1, att=100), session(2, 2, att=100), session(3, 3, att=10), session(4, 4, att=10)],
        [speaker(i, [1, 2]) for i in range(1, 5)],
        [room(1, 100, [1, 2]), room(2, 100, [1, 2])],
        ts,
    )
    together = score_schedule(p, [Assignment(1, 1, 1), Assignment(2, 2, 1), Assignment(3, 1, 2), Assignment(4, 2, 2)])
    apart = score_schedule(p, [Assignment(1, 1, 1), Assignment(2, 2, 2), Assignment(3, 2, 1), Assignment(4, 1, 2)])
    assert together["metrics"]["high_attendance_overlap_pairs"] == 1
    assert together["components"]["high_attendance_overlap_penalty"] == pytest.approx(-3.0)
    assert apart["metrics"]["high_attendance_overlap_pairs"] == 0
    assert apart["total"] - together["total"] == pytest.approx(3.0)


def test_empty_and_partial_schedules_are_clean(two_by_two):
    empty = score_schedule(Problem([], [], [], []), [])
    assert empty["total"] == 0 and empty["normalized"] == 0 and empty["per_session"] == []
    none_placed = score_schedule(two_by_two, [])
    assert none_placed["total"] == 0 and 0 <= none_placed["normalized"] <= 100
    partial = score_schedule(two_by_two, [Assignment(2, 2, 2)])
    assert 0 <= partial["normalized"] < 100

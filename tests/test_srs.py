from __future__ import annotations

from hypothesis import given, strategies as st

from offerpilot.srs.sm2 import ReviewState, review


def test_sm2_known_answer_sequence():
    first = review(ReviewState(), 5)
    second = review(first, 5)
    third = review(second, 5)
    assert first == ReviewState(1, 1, 2.6)
    assert second == ReviewState(2, 6, 2.7)
    assert third.repetitions == 3
    assert third.interval_days == 17
    assert round(third.easiness, 10) == 2.8


def test_lapse_resets_interval_and_repetitions():
    result = review(ReviewState(8, 120, 2.4), 2)
    assert result.repetitions == 0
    assert result.interval_days == 1
    assert result.easiness == 2.08


@given(st.lists(st.integers(min_value=0, max_value=5), min_size=1, max_size=100))
def test_easiness_never_below_floor(grades):
    state = ReviewState()
    for grade in grades:
        state = review(state, grade)
        assert state.easiness >= 1.3


@given(st.lists(st.integers(min_value=3, max_value=5), min_size=3, max_size=50))
def test_successful_intervals_are_monotonic(grades):
    state = ReviewState()
    intervals = []
    for grade in grades:
        state = review(state, grade); intervals.append(state.interval_days)
    assert intervals == sorted(intervals)


@given(st.integers(min_value=0, max_value=2), st.integers(min_value=1, max_value=500), st.floats(min_value=1.3, max_value=4.0))
def test_every_lapse_resets(quality, interval, easiness):
    result = review(ReviewState(5, interval, easiness), quality)
    assert (result.repetitions, result.interval_days) == (0, 1)


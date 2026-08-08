from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class ReviewState:
    repetitions: int = 0
    interval_days: int = 0
    easiness: float = 2.5


def review(state: ReviewState, quality: int) -> ReviewState:
    """Apply the SM-2 update for a quality grade from 0 through 5.

    EF' = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02)), clamped at 1.3.
    Grades below 3 are lapses and reset the repetition count and interval.
    """
    if quality < 0 or quality > 5:
        raise ValueError("quality must be between 0 and 5")
    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    easiness = max(1.3, state.easiness + delta)
    if quality < 3:
        return ReviewState(repetitions=0, interval_days=1, easiness=easiness)
    repetitions = state.repetitions + 1
    if repetitions == 1:
        interval = 1
    elif repetitions == 2:
        interval = 6
    else:
        interval = max(state.interval_days, round(state.interval_days * easiness))
    return ReviewState(repetitions=repetitions, interval_days=interval, easiness=easiness)


def next_due(on_date: date, state: ReviewState) -> date:
    return on_date + timedelta(days=state.interval_days)


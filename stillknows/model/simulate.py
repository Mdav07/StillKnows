"""SIMULATION ONLY. Nothing here is data from real students.

The outputs follow from the model and its hand-set parameters; they are not
evidence that the model is right.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from stillknows.contracts import Attempt, SkillState

from .core import Params, recall, update

LABEL = "SIMULATION: illustrative model output, not student data"

# Days at which each correct answer is given.
EVENING = (0.0, 5 / 1440, 10 / 1440, 15 / 1440)   # four answers, 5 minutes apart
SPACED_GAPS = (0.0, 1.0, 3.0, 7.0, 14.0)          # five answers, gaps of 1, 2, 4, 7
SPACED_FOUR = (0.0, 1.0, 3.0, 7.0)                # four answers, gaps of 1, 2, 4
EVENING_FIVE = EVENING + (20 / 1440,)


@dataclass(frozen=True)
class ScheduleResult:
    half_life_days: float
    recall_later: float  # forecast recall ``later_days`` after the last answer
    n_answers: int
    label: str = LABEL


def run_schedule(
    times: Sequence[float],
    params: Params = Params(),
    later_days: float = 7.0,
    confidence: float = 0.8,
    response_s: float = 15.0,
) -> ScheduleResult:
    """SIMULATION: every answer is correct, at the given times."""
    state: SkillState | None = None
    for n, t in enumerate(times):
        attempt = Attempt("sim", f"q{n}", t, 1.0, confidence, confidence, response_s)
        state = update(state, attempt, params)
    if state is None:
        raise ValueError("times is empty")
    return ScheduleResult(
        state.half_life_days,
        recall(state, state.last_t_days + later_days),
        state.n_attempts,
    )


def maya_dev(params: Params = Params(), later_days: float = 7.0, **answer) -> dict[str, ScheduleResult]:
    """SIMULATION of the proposal's example: same number of correct answers,
    crammed in one evening (Maya) or spread out at gaps of 1, 2, 4, 7 days (Dev).
    """
    return {
        "maya": run_schedule(EVENING_FIVE, params, later_days, **answer),
        "dev": run_schedule(SPACED_GAPS, params, later_days, **answer),
    }


def simulate_logs(
    n_students: int,
    rng: np.random.Generator,
    params: Params = Params(),
    n_skills: int = 3,
    n_attempts: int = 30,
) -> list[list[Attempt]]:
    """SIMULATION: synthetic attempt logs whose outcomes are drawn from the
    model itself with ``params``. For testing the fit, not for claims.
    """
    logs = []
    for _ in range(n_students):
        states: dict[str, SkillState] = {}
        log: list[Attempt] = []
        t = 0.0
        for n in range(n_attempts):
            t += float(rng.choice([0.003, 0.1, 0.5, 1.0, 3.0, 7.0]))
            skill = f"s{rng.integers(n_skills)}"
            state = states.get(skill)
            p = 0.5 if state is None else recall(state, t)
            correct = float(rng.random() < p)
            confidence = float(np.clip(0.2 + 0.6 * p + rng.normal(0, 0.15), 0, 1))
            response_s = float(rng.lognormal(np.log(35 - 20 * p), 0.4))
            attempt = Attempt(skill, f"q{n}", t, correct, confidence, confidence, response_s)
            states[skill] = update(state, attempt, params)
            log.append(attempt)
        logs.append(log)
    return logs

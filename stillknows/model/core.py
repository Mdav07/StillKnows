"""Half-life forecast and review scheduling. Pure functions, no I/O.

p = 2 ** (-delta / h): delta is days since the last practice, h the half-life.

The defaults in ``Params`` are hand-set starting values, not fitted to any
student data. See ``stillknows.model.fit`` to fit them on attempt logs.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

from stillknows.contracts import TARGET_RECALL, Attempt, SkillState


@dataclass(frozen=True)
class Params:
    # Half-life in days after the first answer on a skill.
    h_first_right: float = 1.0   # quick, sure, unaided, correct
    h_first_wrong: float = 0.25  # unsure and wrong
    # A success multiplies h by 1 + quality * (growth_massed + growth_spaced * (1 - p)),
    # so a harder recall (low p) raises h more.
    growth_massed: float = 0.15
    growth_spaced: float = 3.0
    # A failure multiplies h by fail_factor, shrunk further if the answer was
    # confident, which brings the recheck earlier.
    fail_factor: float = 0.5
    confident_wrong_penalty: float = 0.6
    # Quality of a success: how much confidence, speed and help matter.
    confidence_floor: float = 0.4   # quality factor at confidence 0
    speed_floor: float = 0.7        # quality factor for a very slow answer
    quick_response_s: float = 20.0  # answers this fast get full speed credit
    assisted_factor: float = 0.5
    # Limits on h, in days.
    h_min: float = 0.02
    h_max: float = 365.0
    # Brain nudge. gamma = 0 means the connectome adds nothing.
    gamma: float = 0.0
    practice_tau_days: float = 7.0  # half-life of "recent practice" e_j


def _unit(x: float) -> float:
    return min(1.0, max(0.0, float(x)))


def quality(attempt: Attempt, params: Params = Params()) -> float:
    """How much a success counts, in (0, 1]. 1 = quick, sure and unaided."""
    conf = params.confidence_floor + (1 - params.confidence_floor) * _unit(attempt.confidence)
    ratio = min(1.0, params.quick_response_s / max(attempt.response_s, 1e-9))
    speed = params.speed_floor + (1 - params.speed_floor) * ratio
    help_ = params.assisted_factor if attempt.assisted else 1.0
    return conf * speed * help_


def recall(state: SkillState, t_days: float) -> float:
    """Forecast chance of recall at ``t_days``."""
    delta = max(0.0, t_days - state.last_t_days)
    return 2.0 ** (-delta / state.half_life_days)


def update(state: SkillState | None, attempt: Attempt, params: Params = Params()) -> SkillState:
    """Return the new state after ``attempt``. The input state is not changed.

    ``attempt.jol`` is not used by the forecast. Partial credit blends the
    success and failure updates in log space.
    """
    if state is not None and state.skill_id != attempt.skill_id:
        raise ValueError(f"attempt is for {attempt.skill_id!r}, state is for {state.skill_id!r}")

    score = _unit(attempt.correct)
    q = quality(attempt, params)
    wrong_scale = 1.0 - params.confident_wrong_penalty * _unit(attempt.confidence)

    if state is None:
        h_right = params.h_first_wrong + (params.h_first_right - params.h_first_wrong) * q
        h_wrong = params.h_first_wrong * wrong_scale
        log_h = score * math.log(h_right) + (1 - score) * math.log(h_wrong)
    else:
        difficulty = 1.0 - recall(state, attempt.t_days)
        gain = math.log1p(q * (params.growth_massed + params.growth_spaced * difficulty))
        loss = math.log(params.fail_factor * wrong_scale)
        log_h = math.log(state.half_life_days) + score * gain + (1 - score) * loss

    h = min(params.h_max, max(params.h_min, math.exp(log_h)))
    return SkillState(
        skill_id=attempt.skill_id,
        half_life_days=h,
        last_t_days=attempt.t_days if state is None else max(state.last_t_days, attempt.t_days),
        n_attempts=(0 if state is None else state.n_attempts) + 1,
        n_correct=(0.0 if state is None else state.n_correct) + score,
        misconceptions=[] if state is None else list(state.misconceptions),
    )


def brain_half_life(
    state: SkillState,
    states: Mapping[str, SkillState],
    K: Sequence[Sequence[float]],
    skill_ids: Sequence[str],
    t_days: float,
    params: Params = Params(),
) -> float:
    """log2 h_i' = log2 h_i + gamma * sum_{j != i} K[i][j] * e_j.

    ``K`` is ordered like ``skill_ids``. e_j is the number of attempts on skill
    j, halved every ``practice_tau_days`` since its last practice (SkillState
    keeps no history, so all of j's attempts are dated to the last one).
    The result is capped at ``h_max``.
    """
    h = state.half_life_days
    if params.gamma == 0.0 or state.skill_id not in skill_ids:
        return h
    ids = list(skill_ids)
    i = ids.index(state.skill_id)
    boost = 0.0
    for j, skill_id in enumerate(ids):
        other = states.get(skill_id)
        if j == i or other is None:
            continue
        age = max(0.0, t_days - other.last_t_days)
        boost += float(K[i][j]) * other.n_attempts * 2.0 ** (-age / params.practice_tau_days)
    log2_h = min(math.log2(h) + params.gamma * boost, math.log2(max(params.h_max, h)))
    return 2.0 ** log2_h


def next_review_t(
    state: SkillState,
    params: Params = Params(),
    target: float = TARGET_RECALL,
    half_life: float | None = None,
) -> float:
    """Time (days) at which forecast recall falls to ``target``.

    Pass ``half_life`` to schedule from a brain-nudged half-life.
    """
    if not 0.0 < target <= 1.0:
        raise ValueError("target must be in (0, 1]")
    h = state.half_life_days if half_life is None else half_life
    return state.last_t_days - h * math.log2(target)

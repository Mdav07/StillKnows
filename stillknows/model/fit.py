"""Fit ``Params`` to attempt logs by minimising log loss.

A log is one student's attempts. Each attempt after the first on a skill is
predicted from the attempts before it; the first one has nothing to go on.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

import numpy as np
from scipy.optimize import minimize

from stillknows.contracts import Attempt, SkillState

from .core import Params, brain_half_life, recall, update

# name: (low, high, searched on a log scale)
BOUNDS: dict[str, tuple[float, float, bool]] = {
    "h_first_right": (0.05, 30.0, True),
    "h_first_wrong": (0.02, 10.0, True),
    "growth_massed": (0.001, 3.0, True),
    "growth_spaced": (0.01, 30.0, True),
    "fail_factor": (0.05, 1.0, False),
    "confident_wrong_penalty": (0.0, 0.95, False),
    "confidence_floor": (0.0, 1.0, False),
    "speed_floor": (0.0, 1.0, False),
    "assisted_factor": (0.0, 1.0, False),
    "gamma": (0.0, 1.0, False),
}
DEFAULT_NAMES = (
    "h_first_right",
    "h_first_wrong",
    "growth_massed",
    "growth_spaced",
    "fail_factor",
)
# Predictions are clipped so one miss minutes after practice cannot dominate.
CLIP = 0.01


@dataclass(frozen=True)
class FitResult:
    params: Params
    log_loss: float        # training loss at the fitted params
    start_log_loss: float  # training loss at the starting params
    n_predictions: int
    success: bool
    message: str


def predict(
    logs: Sequence[Sequence[Attempt]],
    params: Params = Params(),
    K=None,
    skill_ids: Sequence[str] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (forecast recall, observed score) for every predictable attempt.

    With ``K`` and ``skill_ids`` the forecast includes the brain nudge.
    """
    if (K is None) != (skill_ids is None):
        raise ValueError("pass K and skill_ids together")
    forecasts, observed = [], []
    for log in logs:
        states: dict[str, SkillState] = {}
        for attempt in sorted(log, key=lambda a: a.t_days):
            state = states.get(attempt.skill_id)
            if state is not None:
                forecast_state = state
                if K is not None:
                    h = brain_half_life(state, states, K, skill_ids, attempt.t_days, params)
                    forecast_state = replace(state, half_life_days=h)
                forecasts.append(recall(forecast_state, attempt.t_days))
                observed.append(attempt.correct)
            states[attempt.skill_id] = update(state, attempt, params)
    return np.asarray(forecasts, dtype=float), np.asarray(observed, dtype=float)


def log_loss(
    logs: Sequence[Sequence[Attempt]],
    params: Params = Params(),
    K=None,
    skill_ids: Sequence[str] | None = None,
) -> float:
    """Mean log loss (natural log) over predictable attempts."""
    p, y = predict(logs, params, K, skill_ids)
    if p.size == 0:
        raise ValueError("no skill has two or more attempts, so there is nothing to score")
    p = np.clip(p, CLIP, 1 - CLIP)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit(
    logs: Sequence[Sequence[Attempt]],
    params: Params = Params(),
    names: Sequence[str] = DEFAULT_NAMES,
    K=None,
    skill_ids: Sequence[str] | None = None,
    max_iter: int = 200,
) -> FitResult:
    """Fit the fields in ``names``, starting from ``params``; others stay fixed.

    Add "gamma" to ``names`` (with ``K`` and ``skill_ids``) to fit the brain
    nudge. Losses are on the training logs; hold data out to judge the model.
    """
    unknown = [n for n in names if n not in BOUNDS]
    if unknown:
        raise ValueError(f"cannot fit {unknown}")
    if "gamma" in names and K is None:
        raise ValueError("fitting gamma needs K and skill_ids")

    def encode(name: str, value: float) -> float:
        low, high, is_log = BOUNDS[name]
        value = min(high, max(low, value))
        return float(np.log(value)) if is_log else value

    def decode(x: np.ndarray) -> Params:
        values = {
            n: float(np.exp(v)) if BOUNDS[n][2] else float(v) for n, v in zip(names, x)
        }
        return replace(params, **values)

    x0 = np.array([encode(n, getattr(params, n)) for n in names])
    bounds = [(encode(n, BOUNDS[n][0]), encode(n, BOUNDS[n][1])) for n in names]
    start = log_loss(logs, params, K, skill_ids)
    result = minimize(
        lambda x: log_loss(logs, decode(x), K, skill_ids),
        x0,
        method="Powell",
        bounds=bounds,
        options={"maxiter": max_iter, "xtol": 1e-4, "ftol": 1e-7},
    )
    improved = float(result.fun) <= start
    fitted = decode(result.x) if improved else params
    return FitResult(
        params=fitted,
        log_loss=float(result.fun) if improved else start,
        start_log_loss=start,
        n_predictions=int(predict(logs, params, K, skill_ids)[0].size),
        success=bool(result.success),
        message=str(result.message),
    )

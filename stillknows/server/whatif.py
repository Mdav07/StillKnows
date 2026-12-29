"""What-if explorer: cram or space it? SIMULATION only, no student data.

A made-up learner answers one idea correctly on the chosen days, and
``stillknows.model`` forecasts what follows. No storage and no auth.
"""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from stillknows import model
from stillknows.contracts import SkillState

LAST_DAY = 14          # practice days are 0..LAST_DAY
MAX_PER_DAY = 5
DELAYS = (7, 28)       # days after the last practice
CURVE_STEPS_PER_DAY = 2
MINUTES_APART = 5      # between answers given on the same day

DAYS_PATTERN = r"^[0-9]{1,2}(,[0-9]{1,2})*$"
DAYS_MAX_LENGTH = 3 * (LAST_DAY + 1)

router = APIRouter()


def parse_days(text: str) -> list[int]:
    """'0,3,1' -> [0, 1, 3]. ``text`` has already matched ``DAYS_PATTERN``."""
    days = [int(part) for part in text.split(",")]
    if any(day > LAST_DAY for day in days):
        raise ValueError(f"days: each day must be from 0 to {LAST_DAY}")
    if len(set(days)) != len(days):
        raise ValueError("days: list each day once")
    return sorted(days)


def answer_times(days: list[int], per_day: int) -> list[float]:
    return [day + n * MINUTES_APART / 1440 for day in days for n in range(per_day)]


def forecast(days: list[int], per_day: int) -> dict:
    """SIMULATION of one practice plan. Times ahead count from the last answer."""
    result = model.run_schedule(answer_times(days, per_day))
    state = SkillState("sim", result.half_life_days, last_t_days=0.0)
    steps = DELAYS[-1] * CURVE_STEPS_PER_DAY
    return {
        "days": days,
        "per_day": per_day,
        "answers": result.n_answers,
        "half_life_days": float(result.half_life_days),
        **{f"recall_{d}": float(model.recall(state, d)) for d in DELAYS},
        "curve": [{"t": i / CURVE_STEPS_PER_DAY,
                   "recall": float(model.recall(state, i / CURVE_STEPS_PER_DAY))}
                  for i in range(steps + 1)],
    }


def payload(days: list[int], per_day: int) -> dict:
    plan = forecast(days, per_day)
    # The comparison: just as many answers, all on one evening.
    return {"label": model.LABEL, "plan": plan, "crammed": forecast([0], plan["answers"])}


@router.get("/api/simulation/whatif")
def simulation_whatif(
    days: Annotated[str, Query(max_length=DAYS_MAX_LENGTH, pattern=DAYS_PATTERN)],
    per_day: Annotated[int, Query(ge=1, le=MAX_PER_DAY)] = 1,
):
    try:
        chosen = parse_days(days)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return payload(chosen, per_day)

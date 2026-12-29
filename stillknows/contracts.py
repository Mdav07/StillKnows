"""Shared types. Change only through the lead. See docs/CONTRACTS.md."""
from __future__ import annotations

from dataclasses import dataclass, field

TARGET_RECALL = 0.7


@dataclass(frozen=True)
class Attempt:
    skill_id: str
    question_id: str
    t_days: float            # days since an arbitrary epoch
    correct: float           # 0..1
    confidence: float        # 0..1, how sure of this answer
    jol: float               # 0..1, "will I know this next week?"
    response_s: float
    assisted: bool = False   # hint or explanation used before answering
    mode: str = "practice"   # practice | check7 | check28


@dataclass
class SkillState:
    skill_id: str
    half_life_days: float
    last_t_days: float
    n_attempts: int = 0
    n_correct: float = 0.0
    misconceptions: list[str] = field(default_factory=list)

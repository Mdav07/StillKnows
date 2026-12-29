"""Server settings, read from the environment. See docs/CONTRACTS.md."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    db_path: Path = Path("stillknows.db")
    content_dir: Path = ROOT / "content"
    relatedness_path: Path = ROOT / "data" / "brain" / "relatedness.json"
    web_dir: Path = ROOT / "web"
    gamma: float = 0.0
    demo: bool = False
    llm_grader: bool = False
    api_key: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        gamma = float(env.get("STILLKNOWS_GAMMA") or 0)
        if not math.isfinite(gamma):
            raise ValueError("STILLKNOWS_GAMMA must be finite")
        key = env.get("ANTHROPIC_API_KEY") or None
        return cls(
            db_path=Path(env.get("STILLKNOWS_DB") or "stillknows.db"),
            content_dir=Path(env.get("STILLKNOWS_CONTENT") or ROOT / "content"),
            relatedness_path=Path(env.get("STILLKNOWS_RELATEDNESS")
                                  or ROOT / "data" / "brain" / "relatedness.json"),
            gamma=gamma,
            demo=env.get("STILLKNOWS_DEMO") == "1",
            # Both are required: a key alone never sends student answers anywhere.
            llm_grader=env.get("STILLKNOWS_LLM_GRADER") == "1" and key is not None,
            api_key=key,
        )

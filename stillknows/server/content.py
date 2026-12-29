"""Load the JSON content and the optional relatedness matrix."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)


class ContentError(RuntimeError):
    pass


@dataclass
class Content:
    skills: dict[str, dict]          # in file order
    questions: dict[str, dict]
    processes: dict[str, dict]
    misconceptions: dict[str, dict]

    @property
    def skill_ids(self) -> list[str]:
        return list(self.skills)

    def questions_for(self, skill_id: str, holdout: bool) -> list[dict]:
        return [q for q in self.questions.values()
                if q["skill_id"] == skill_id and bool(q.get("holdout")) == holdout]

    def misconception(self, mid: str | None) -> dict | None:
        m = self.misconceptions.get(mid) if mid else None
        if m is None:
            return None
        return {"id": m["id"], "name": m["name"], "confrontation": m["confrontation"]}


def _by_id(path: Path) -> dict[str, dict]:
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
        out = {item["id"]: item for item in items}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ContentError(f"cannot load {path.name}: {type(exc).__name__}") from exc
    if len(out) != len(items):
        raise ContentError(f"duplicate ids in {path.name}")
    return out


def load_content(directory: Path) -> Content:
    content = Content(
        skills=_by_id(directory / "skills.json"),
        questions=_by_id(directory / "questions.json"),
        processes=_by_id(directory / "processes.json"),
        misconceptions=_by_id(directory / "misconceptions.json"),
    )
    for q in content.questions.values():
        if q.get("skill_id") not in content.skills:
            raise ContentError(f"question {q['id']} has an unknown skill_id")
        if q.get("kind") not in ("mc", "written"):
            raise ContentError(f"question {q['id']} has an unknown kind")
    return content


def load_relatedness(path: Path, skill_ids: list[str]) -> np.ndarray:
    """K aligned to skill_ids. A missing or unreadable file means no relatedness (zeros)."""
    K = np.zeros((len(skill_ids), len(skill_ids)))
    if not path.is_file():
        return K
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        index = {sid: i for i, sid in enumerate(data["skill_ids"])}
        matrix = np.asarray(data["matrix"], dtype=float)
        if matrix.shape != (len(index), len(index)):
            raise ValueError("matrix shape does not match skill_ids")
    except (OSError, ValueError, KeyError, TypeError):
        log.warning("ignoring unreadable relatedness file %s", path)
        return K
    for i, a in enumerate(skill_ids):
        for j, b in enumerate(skill_ids):
            if i != j and a in index and b in index:
                value = matrix[index[a], index[b]]
                K[i, j] = value if np.isfinite(value) else 0.0
    return K

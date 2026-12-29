"""Build the real and scrambled relatedness from ``stillknows.brain``."""
from __future__ import annotations

import json
from pathlib import Path

from .evaluate import Wiring


def brain_wiring(skills_json, processes_json, n_regions: int = 82,
                 scramble_kind: str = "length") -> Wiring:
    """``skills_json`` uses the content/skills.json shape, with ``id`` equal to
    the DATASET's skill key. These tags must be written before outcomes are seen.

    ``scramble_kind``: "length" (degree preserving, similar link lengths; the
    stricter control) or "degree".
    """
    from stillknows.brain import load_connectome, load_lengths, relatedness, scramble

    if scramble_kind not in ("length", "degree"):
        raise ValueError("scramble_kind must be 'length' or 'degree'")
    skills = json.loads(Path(skills_json).read_text(encoding="utf-8"))
    processes = json.loads(Path(processes_json).read_text(encoding="utf-8"))
    skill_ids = [str(s["id"]) for s in skills]
    if len(set(skill_ids)) != len(skill_ids):
        raise ValueError("duplicate skill ids")
    skill_processes = {str(s["id"]): s["processes"] for s in skills}
    process_regions = {p["id"]: p["regions"] for p in processes}
    W, region_ids = load_connectome(n_regions)
    lengths = load_lengths(region_ids) if scramble_kind == "length" else None

    def K(matrix):
        return relatedness(skill_ids, skill_processes, process_regions, matrix, region_ids)

    used = {p for s in skills for p in s["processes"]}
    return Wiring(
        skill_ids=skill_ids,
        real=K(W),
        scrambled=lambda rng: K(scramble(W, rng, lengths=lengths)),
        description=(f"{n_regions} regions, {scramble_kind}-matched scrambles, "
                     f"{len(used)} processes used"),
    )

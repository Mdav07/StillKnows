"""Do real and scrambled wiring give different skill-relatedness scores for the app's skills?

Run from the repository root:  python docs/submission/check_relatedness.py
Uses the group-average connectome and content/. No student data is involved.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from stillknows.brain.core import relatedness, scramble  # noqa: E402
from stillknows.brain.data import load_connectome  # noqa: E402

N_SCRAMBLES = 100
SEED = 20261228


def read(name):
    return json.loads((ROOT / "content" / f"{name}.json").read_text(encoding="utf-8"))


W, ids = load_connectome(82)
skills = {s["id"]: s["processes"] for s in read("skills")}
regions = {p["id"]: p["regions"] for p in read("processes")}
names = list(skills)
upper = np.triu_indices(len(names), 1)


def scores(wiring):
    return relatedness(names, skills, regions, wiring, ids)[upper]


real = scores(W)

# Same definition of link length as the wiring check: distance between centroids.
rows = np.loadtxt(ROOT / "data" / "brain" / "centroids.csv", delimiter=",", skiprows=1, dtype=str)
xyz = {r[0]: np.array(r[-3:], dtype=float) for r in rows}
points = np.array([xyz[i] for i in ids])
lengths = np.linalg.norm(points[:, None] - points[None], axis=2)

print(f"{len(names)} skills, {len(real)} pairs, {N_SCRAMBLES} scrambles, seed {SEED}")
for label, ln in (("same links per region", None), ("plus similar lengths", lengths)):
    rng = np.random.default_rng(SEED)
    r = [np.corrcoef(real, scores(scramble(W, rng, ln)))[0, 1] for _ in range(N_SCRAMBLES)]
    print(f"real vs scrambled ({label}): median r = {np.median(r):.4f}, "
          f"lowest = {min(r):.4f}, highest = {max(r):.4f}")
print(f"real vs no wiring at all: r = {np.corrcoef(real, scores(W * 0))[0, 1]:.4f}")

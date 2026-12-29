"""Does scrambling the wiring change skill relatedness? Structure only, no outcomes.

Writes data/brain/relatedness_check.json and refreshes wiring_check.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from stillknows.brain import load_connectome, load_lengths, relatedness, scramble  # noqa: E402

import wiring_check  # noqa: E402

N_SCRAMBLES = 200


def main() -> None:
    def read(name):
        return json.loads((ROOT / "content" / f"{name}.json").read_text(encoding="utf-8"))

    regions = {p["id"]: p["regions"] for p in read("processes")}
    uses = {s["id"]: s["processes"] for s in read("skills")}
    skills = list(uses)
    iu = np.triu_indices(len(skills), 1)
    W, ids = load_connectome(82)
    sizes = [len({r for p in uses[s] for r in regions[p]}) for s in skills]
    out = {"n_skills": len(skills), "n_pairs": len(iu[0]), "n_scrambles": N_SCRAMBLES,
           "regions_per_skill_min": min(sizes), "regions_per_skill_max": max(sizes), "modes": {}}

    lengths = load_lengths(ids)
    wirings = {
        control: [scramble(W, np.random.default_rng([wiring_check.SEED, i]), l)
                  for i in range(N_SCRAMBLES)]
        for control, l in (("degree", None), ("degree_length", lengths))
    }
    for mode in ("include", "exclude"):
        def rel(M):
            return relatedness(skills, uses, regions, M, ids, shared=mode)[iu]

        real = rel(W)
        entry = {"range": [float(real.min()), float(real.max())]}
        for control, matrices in wirings.items():
            S = [rel(M) for M in matrices]
            r = [np.corrcoef(real, s)[0, 1] for s in S]
            rank = [np.corrcoef(rankdata(real), rankdata(s))[0, 1] for s in S]
            entry[control] = {
                "r_mean": float(np.mean(r)), "r_min": float(min(r)), "r_max": float(max(r)),
                "rank_r_mean": float(np.mean(rank)),
                "change_over_sd": float(np.mean([np.abs(real - s).mean() for s in S]) / real.std()),
            }
        out["modes"][mode] = entry

    data = ROOT / "data" / "brain"
    (data / "relatedness_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    saved = json.loads((data / "wiring_check.json").read_text(encoding="utf-8"))
    wiring_check.CLAIMED = {int(k): v for k, v in saved["proposal_claims"].items()}
    md = wiring_check.markdown(saved)
    (data / "wiring_check.md").write_text(md, encoding="utf-8")
    print("\n".join(wiring_check.relatedness_section(out)))


if __name__ == "__main__":
    main()

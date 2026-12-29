"""python -m stillknows.brain.build: content/ -> data/brain/relatedness.json"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .core import ALPHA, BETA, relatedness
from .data import DATA_DIR, load_connectome

ROOT = Path(__file__).resolve().parents[2]


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _by_id(items, name: str) -> dict:
    out = {x["id"]: x for x in items}
    if len(out) != len(items):
        raise ValueError(f"duplicate ids in {name}")
    return out


def build(content_dir, out_path, n_regions: int = 82, alpha: float = ALPHA,
          beta: float = BETA) -> dict:
    content_dir, out_path = Path(content_dir), Path(out_path)
    processes = _by_id(_read(content_dir / "processes.json"), "processes.json")
    skills = _by_id(_read(content_dir / "skills.json"), "skills.json")
    for sid, s in skills.items():
        missing = [p for p in s["processes"] if p not in processes]
        if missing:
            raise ValueError(f"skill {sid!r}: unknown process ids {missing}")
    W, region_ids = load_connectome(n_regions)
    skill_ids = list(skills)
    K = relatedness(
        skill_ids,
        {sid: s["processes"] for sid, s in skills.items()},
        {pid: p["regions"] for pid, p in processes.items()},
        W, region_ids, alpha=alpha, beta=beta,
    )
    used = {p for s in skills.values() for p in s["processes"]}
    result = {
        "skill_ids": skill_ids,
        "matrix": [[round(float(v), 6) for v in row] for row in K],
        "meta": {
            "n_regions": n_regions,
            "alpha": alpha,
            "beta": beta,
            "model": "steady state of leaky diffusion on the normalized Laplacian; mean "
                     "normalised coupling between the regions two skills do not share",
            "shared_regions": "exclude",
            "connectome": "ENIGMA Toolbox HCP structural connectivity (BSD-3), group average",
            "n_processes_used": len(used),
            "tested_on_learning": False,
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--content", default=ROOT / "content")
    ap.add_argument("--out", default=DATA_DIR / "relatedness.json")
    ap.add_argument("--n-regions", type=int, choices=[68, 82], default=82)
    ap.add_argument("--alpha", type=float, default=ALPHA)
    ap.add_argument("--beta", type=float, default=BETA)
    a = ap.parse_args(argv)
    r = build(a.content, a.out, a.n_regions, a.alpha, a.beta)
    n = r["meta"]["n_processes_used"]
    print(f"wrote {a.out}: {len(r['skill_ids'])} skills, {n} processes used")
    if n < 10:
        print("warning: fewer than 10 distinct processes; real and scrambled wiring may not separate")


if __name__ == "__main__":
    main()

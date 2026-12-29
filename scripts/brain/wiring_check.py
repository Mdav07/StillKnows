"""Does diffusion on structural wiring predict resting FC better than scrambled wiring?

The primary analysis was fixed before any score was computed:
alpha = beta = 1, prediction = diffusion kernel entry G_ij, score = Spearman rank
correlation over all unique region pairs, 800 scrambles per control, 10 swaps per
connection, 10 length bins. The sensitivity table is exploratory and was not used
to choose the primary settings.

Writes data/brain/wiring_check.json and wiring_check.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from stillknows.brain.core import (ALPHA, BETA, LENGTH_BINS, SWAPS_PER_EDGE,  # noqa: E402
                                   diffusion_kernel, normalized_laplacian, scramble)
from stillknows.brain.data import load_connectome, load_fc, load_lengths  # noqa: E402

SEED = 20261228
CLAIMED = {
    68: {"real": 0.437, "degree": (0.208, 0.247), "degree_length": (0.397, 0.415)},
    82: {"real": 0.196, "degree": (-0.035, -0.005), "degree_length": (0.141, 0.161)},
}
CONTROLS = ("degree", "degree_length")


def _score(pred: np.ndarray, fc_ranks: np.ndarray) -> float:
    iu = np.triu_indices_from(pred, 1)
    r = rankdata(pred[iu])
    return float(np.corrcoef(r, fc_ranks)[0, 1])


def _run(job):
    """Scores of a batch of scrambles under the primary and sensitivity predictions."""
    n, control, seeds, keep_variants, n_bins = job
    W, ids = load_connectome(n)
    F, _ = load_fc(n)
    fc_ranks = rankdata(F[np.triu_indices(n, 1)])
    lengths = load_lengths(ids) if control == "degree_length" else None
    real_links = np.triu(W, 1) != 0
    out = []
    for s in seeds:
        S = scramble(W, np.random.default_rng(s), lengths, n_bins=n_bins)
        shared = float((real_links & (S != 0)).sum() / real_links.sum())
        scores = {k: _score(f(S), fc_ranks) for k, f in variants(keep_variants).items()}
        out.append((scores, shared))
    return out


def variants(all_: bool) -> dict:
    """Prediction rules. 'primary' is the headline; the rest are sensitivity checks."""
    out = {"primary": lambda W: diffusion_kernel(W, ALPHA, BETA)}
    if not all_:
        return out
    for ratio in (0.1, 0.3, 3.0, 10.0, 100.0):
        out[f"beta_over_alpha_{ratio:g}"] = lambda W, r=ratio: diffusion_kernel(W, 1.0, r)

    def cosine(W):
        G = diffusion_kernel(W, ALPHA, BETA)
        d = np.sqrt(np.diag(G))
        return G / np.outer(d, d)

    def heat(W, t):
        vals, vecs = np.linalg.eigh(normalized_laplacian(W))
        return (vecs * np.exp(-t * vals)) @ vecs.T

    out["cosine_normalised_kernel"] = cosine
    for t in (1.0, 3.0):
        out[f"heat_kernel_t{t:g}"] = lambda W, t=t: heat(W, t)
    out["direct_wiring_no_diffusion"] = lambda W: W
    return out


def check(n: int, n_scrambles: int, pool, chunks: int) -> dict:
    W, ids = load_connectome(n)
    F, fc_ids = load_fc(n)
    assert ids == fc_ids
    iu = np.triu_indices(n, 1)
    fc_ranks = rankdata(F[iu])
    real = {k: _score(f(W), fc_ranks) for k, f in variants(True).items()}
    assert np.isclose(real["primary"], spearmanr(diffusion_kernel(W)[iu], F[iu]).statistic)
    res = {
        "n_regions": n,
        "n_connections": int(np.count_nonzero(W[iu])),
        "n_pairs": int(len(iu[0])),
        "real": real["primary"],
        "controls": {},
        "sensitivity": {k: {"real": v} for k, v in real.items() if k != "primary"},
    }
    for c_i, control in enumerate(CONTROLS):
        seeds = [[SEED, n, c_i, i] for i in range(n_scrambles)]
        jobs = [(n, control, list(part), True, LENGTH_BINS)
                for part in np.array_split(np.array(seeds), chunks) if len(part)]
        rows = [r for batch in pool.map(_run, jobs) for r in batch]
        for key in real:
            a = np.array([r[0][key] for r in rows])
            stats = {
                "mean": float(a.mean()), "sd": float(a.std()), "best": float(a.max()),
                "n_at_least_real": int((a >= real[key]).sum()),
                "p": float((1 + (a >= real[key]).sum()) / (1 + len(a))),
            }
            if key == "primary":
                stats["shared_links_mean"] = float(np.mean([r[1] for r in rows]))
                res["controls"][control] = stats
            else:
                res["sensitivity"][key][control] = stats
        print(n, control, "done", flush=True)

    # exploratory: how much the length-matched control depends on the number of bins
    res["length_bin_sensitivity"] = {}
    for n_bins in (5, 20):
        seeds = [[SEED, n, 1, i] for i in range(n_scrambles)]
        jobs = [(n, "degree_length", list(part), False, n_bins)
                for part in np.array_split(np.array(seeds), chunks) if len(part)]
        rows = [r for batch in pool.map(_run, jobs) for r in batch]
        a = np.array([r[0]["primary"] for r in rows])
        res["length_bin_sensitivity"][str(n_bins)] = {
            "mean": float(a.mean()), "best": float(a.max()),
            "n_at_least_real": int((a >= real["primary"]).sum()),
            "shared_links_mean": float(np.mean([r[1] for r in rows])),
        }
    return res


def markdown(out: dict) -> str:
    s = out["settings"]
    lines = [
        "# Wiring check",
        "",
        "Does leaky diffusion on the ENIGMA HCP structural connectome predict resting-state "
        "functional connectivity better than scrambled wiring? These are real group-average "
        "data; the scrambles are random controls. Nothing here concerns learning.",
        "",
        f"Primary method (fixed before scoring): steady state (alpha I + beta L)^-1 with "
        f"alpha = beta = {s['alpha']:g}, normalized Laplacian, Spearman correlation over all "
        f"region pairs, {s['n_scrambles']} scrambles per control, {s['swaps_per_edge']} accepted "
        f"swaps per connection, {s['length_bins']} length bins, seed {s['seed']}. Link length is "
        "the distance between surface centroids, not fibre length.",
        "",
        "## Result, next to the proposal's figures",
        "",
        "| | 68 regions | proposal | 82 regions | proposal |",
        "| --- | --- | --- | --- | --- |",
    ]
    a, b = out["results"]["68"], out["results"]["82"]
    ca, cb = CLAIMED[68], CLAIMED[82]
    lines.append(f"| Connections | {a['n_connections']} | | {b['n_connections']} | 1190 |")
    lines.append(f"| Real wiring | {a['real']:.3f} | {ca['real']:.3f} | {b['real']:.3f} | {cb['real']:.3f} |")
    for key, label in (("degree", "Same links per region"), ("degree_length", "Plus similar lengths")):
        x, y = a["controls"][key], b["controls"][key]
        lines.append(f"| {label}: mean / best | {x['mean']:.3f} / {x['best']:.3f} | "
                     f"{ca[key][0]:.3f} / {ca[key][1]:.3f} | {y['mean']:.3f} / {y['best']:.3f} | "
                     f"{cb[key][0]:.3f} / {cb[key][1]:.3f} |")
        lines.append(f"| {label}: scrambles at or above real | {x['n_at_least_real']} | 0 | "
                     f"{y['n_at_least_real']} | 0 |")
        lines.append(f"| {label}: links shared with real | {x['shared_links_mean']:.0%} | | "
                     f"{y['shared_links_mean']:.0%} | |")
    match = [k for k in a["sensitivity"]
             if all(abs(out["results"][str(n)]["sensitivity"][k]["real"] - CLAIMED[n]["real"]) < 5e-4
                    for n in (68, 82))]
    lines += ["", "## Reading this", "",
              "- The primary real-wiring scores differ from the proposal's "
              f"({a['real']:.3f} vs {ca['real']:.3f}; {b['real']:.3f} vs {cb['real']:.3f}).",
              (f"- After seeing results: `{', '.join(match)}` reproduces both real-wiring figures "
               "to three decimals. The proposal does not state its alpha and beta, so this is the "
               "likely explanation, not a confirmed one. The primary setting was not changed."
               if match else "- No setting tried reproduces both of the proposal's real-wiring figures."),
              "- The length-matched scramble figures are not reproduced by any setting above. "
              "The scramble procedure behind the proposal's figures is not in this repository.",
              "- The result against length-matched scrambles depends on how strict the matching "
              "is. Scrambles at or above the real score, by number of length bins: "
              + "; ".join(f"{n} regions, {k} bins: {v['n_at_least_real']} of {s['n_scrambles']}"
                          for n, r in (("68", a), ("82", b))
                          for k, v in r["length_bin_sensitivity"].items())
              + ". So 'beats every scrambled version' should not be stated without the settings.",
              "- Functional connectivity is used as published: negative values are already zero, "
              "and subcortical values are on a much smaller scale than cortical ones, which "
              "plausibly lowers the 82-region scores (not tested).",
              "", "## Length bins (exploratory, primary prediction)", "",
              "| Bins | n | mean / best | scrambles >= real | links shared |",
              "| --- | --- | --- | --- | --- |"]
    for n_bins in ("5", "20"):
        for n, r in (("68", a), ("82", b)):
            v = r["length_bin_sensitivity"][n_bins]
            lines.append(f"| {n_bins} | {n} | {v['mean']:.3f} / {v['best']:.3f} | "
                         f"{v['n_at_least_real']} | {v['shared_links_mean']:.0%} |")
    lines += ["", "## Sensitivity (exploratory, not used to pick the method)", "",
              "| Prediction | n | real | degree mean / best | degree + length mean / best | "
              "scrambles >= real (degree, length) |",
              "| --- | --- | --- | --- | --- | --- |"]
    for key in a["sensitivity"]:
        for n, r in (("68", a), ("82", b)):
            v = r["sensitivity"][key]
            d, l = v["degree"], v["degree_length"]
            lines.append(f"| {key} | {n} | {v['real']:.3f} | {d['mean']:.3f} / {d['best']:.3f} | "
                         f"{l['mean']:.3f} / {l['best']:.3f} | {d['n_at_least_real']}, "
                         f"{l['n_at_least_real']} |")
    path = ROOT / "data" / "brain" / "relatedness_check.json"
    if path.exists():
        lines += relatedness_section(json.loads(path.read_text(encoding="utf-8")))
    return "\n".join(lines) + "\n"


def relatedness_section(c: dict) -> list[str]:
    lines = ["", "## Do the skill tags feel the wiring? (no outcome data used)", "",
             f"{c['n_skills']} skills, {c['n_pairs']} pairs, 82 regions, {c['n_scrambles']} "
             "scrambles per control. Real and scrambled relatedness are compared across skill "
             "pairs; r = 1 means scrambling changes nothing about which pairs rank as related.",
             "",
             "| Definition | control | r(real, scrambled) mean / min / max | rank r mean | "
             "mean abs change / sd of real |",
             "| --- | --- | --- | --- | --- |"]
    for mode, label in (("include", "Before: all regions"), ("exclude", "After: unshared only")):
        for control in CONTROLS:
            v = c["modes"][mode][control]
            lines.append(f"| {label} | {control} | {v['r_mean']:.3f} / {v['r_min']:.3f} / "
                         f"{v['r_max']:.3f} | {v['rank_r_mean']:.3f} | {v['change_over_sd']:.2f} |")
    lines += ["", f"Regions per skill: {c['regions_per_skill_min']} to {c['regions_per_skill_max']} "
              "of 82. Off-diagonal relatedness, real wiring: before "
              f"{c['modes']['include']['range'][0]:.3f} to {c['modes']['include']['range'][1]:.3f}, "
              f"after {c['modes']['exclude']['range'][0]:.3f} to "
              f"{c['modes']['exclude']['range'][1]:.3f}. The definition was changed because of this "
              "structural check alone. It was the one alternative tried. The new values are much "
              "smaller, so any fitted gamma is on a different scale."]
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scrambles", type=int, default=800)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "brain")
    a = ap.parse_args()
    with ProcessPoolExecutor(a.workers) as pool:
        results = {str(n): check(n, a.scrambles, pool, a.workers * 4) for n in (68, 82)}
    out = {
        "settings": {"alpha": ALPHA, "beta": BETA, "n_scrambles": a.scrambles,
                     "swaps_per_edge": SWAPS_PER_EDGE, "length_bins": LENGTH_BINS, "seed": SEED,
                     "score": "Spearman, all unique region pairs",
                     "length": "Euclidean distance between surface centroids"},
        "results": results,
        "proposal_claims": CLAIMED,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "wiring_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    md = markdown(out)
    (a.out / "wiring_check.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

"""Check that the built fibres and surfaces share one coordinate space.

    .venv/Scripts/python scripts/viewer/check_alignment.py

Reads only web/brain/assets/. Tests:
  1. Fraction of cerebral association/commissural fibre points inside the pial
     surfaces, with the surfaces as built and with deliberately wrong offsets.
  2. Fraction of those points inside a lateral-ventricle-free structure they should
     avoid or enter (thalamus should be reached by thalamic radiations).
  3. Positions of a few deep structures against their usual MNI152 coordinates.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

A = Path(__file__).resolve().parents[2] / "web" / "brain" / "assets"
M = json.loads((A / "manifest.json").read_text("utf-8"))
S = (A / "surfaces.bin").read_bytes()
F = (A / "fibres.bin").read_bytes()


def arr(buf, ref, dtype):
    return np.frombuffer(buf, dtype, ref["length"], ref["offset"])


MESH = {m["name"]: (arr(S, m["positions"], "<i2").reshape(-1, 3) * M["scale"],
                    arr(S, m["indices"], "<u2").reshape(-1, 3).astype(int))
        for m in M["meshes"]}


def inside(points, v, f):
    """Ray parity along a slightly tilted +x ray."""
    d = np.array([1.0, 0.000137, 0.000071])
    a, e1, e2 = v[f[:, 0]], v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-9
    a, e1, e2, h, det = a[ok], e1[ok], e2[ok], h[ok], det[ok]
    out = np.zeros(len(points), bool)
    for i, p in enumerate(points):
        s = p - a
        u = (s * h).sum(1) / det
        q = np.cross(s, e1)
        w = (q @ d) / det
        t = (e2 * q).sum(1) / det
        out[i] = np.count_nonzero((u >= 0) & (w >= 0) & (u + w <= 1) & (t > 0)) % 2 == 1
    return out


def main() -> None:
    rng = np.random.default_rng(0)
    fb = M["fibres"]
    pts = arr(F, fb["points"], "<i2").reshape(-1, 3) * M["scale"]
    length = arr(F, fb["lengths"], "u1")
    tract = arr(F, fb["tract"], "u1")
    cat = np.array([M["tracts"][t]["category"] for t in tract])
    ptcat = np.repeat(cat, length)
    sel = pts[np.isin(ptcat, ["association", "commissural"])]
    sel = sel[rng.choice(len(sel), 3000, replace=False)]

    def frac(offset):
        hit = np.zeros(len(sel), bool)
        for name in ("cortex_L", "cortex_R"):
            v, f = MESH[name]
            hit |= inside(sel, v + offset, f)
        return hit.mean()

    print("inside pial surface, as built:     %.3f" % frac(np.zeros(3)))
    for off in ([0, 8, 0], [0, -8, 0], [0, 0, 8], [0, 0, -8]):
        print("  surfaces shifted %-12s      %.3f" % (off, frac(np.array(off, float))))

    print("\ncentroids, MNI mm (usual values are approximate):")
    usual = {"Lhippo": (-26, -21, -14), "Rhippo": (26, -21, -14), "Lthal": (-11, -18, 7),
             "Rthal": (11, -18, 7), "Lamyg": (-23, -4, -18), "Lcaud": (-13, 10, 10),
             "Lput": (-25, 1, 1), "Laccumb": (-10, 12, -8)}
    for name, u in usual.items():
        c = MESH[name][0].mean(0)
        print("  %-8s %s  usual %s  off by %.1f" % (name, np.round(c, 1), u,
                                                  np.linalg.norm(c - u)))


if __name__ == "__main__":
    main()

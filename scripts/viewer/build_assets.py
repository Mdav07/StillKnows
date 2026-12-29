"""Convert the raw public data into the compact assets in web/brain/assets/.

Needs numpy and nibabel (install nibabel into .venv). Run after fetch_data.py:

    .venv/Scripts/python scripts/viewer/build_assets.py

Coordinate space of the output: MNI152 RAS millimetres.
  * HCP1065 streamlines are distributed in ICBM152 space (used as is).
  * ENIGMA fsaverage5 / subcortical meshes are in fsaverage (MNI305) space and are
    mapped with FreeSurfer's MNI305 -> MNI152 affine.
check_alignment.py tests the result.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import zipfile
from pathlib import Path

import nibabel as nib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "web" / "brain" / "assets"

# FreeSurfer CoordinateSystems documentation: MNI305 (fsaverage) -> MNI152.
MNI305_TO_152 = np.array([
    [0.9975, -0.0073, 0.0176, -0.0429],
    [0.0146, 1.0009, -0.0024, 1.5496],
    [-0.0130, -0.0093, 0.9971, 1.1840],
    [0.0, 0.0, 0.0, 1.0],
])
SCALE = 0.01          # int16 units -> mm
N_PATHS = 10_000
STEP_MM = 3.0         # target spacing when resampling a streamline
MAX_POINTS = 48
MIN_PER_TRACT = 20
SEED = 1065
SKIP_CATEGORIES = {"cranial nerve"}   # leave the brain; no surface to sit in

# Vertex counts per structure in ENIGMA's sctx meshes, in file order
# (enigmatoolbox.utils.parcellation.subcorticalvertices). None = lateral ventricle.
SCTX_NAMES = ["accumb", "amyg", "caud", "hippo", "pal", "put", "thal", None]
SCTX_COUNTS = {"L": [867, 1419, 3012, 3784, 1446, 4003, 3726, 7653],
               "R": [838, 1457, 3208, 3742, 1373, 3871, 3699, 7180]}


def to_mni152(v: np.ndarray) -> np.ndarray:
    return v @ MNI305_TO_152[:3, :3].T + MNI305_TO_152[:3, 3]


def quantise(v: np.ndarray) -> np.ndarray:
    q = np.round(v / SCALE)
    assert np.abs(q).max() < 32767
    return q.astype("<i2")


def load_mesh(path: Path):
    g = nib.load(path)
    return to_mni152(np.asarray(g.darrays[0].data, float)), np.asarray(g.darrays[1].data, int)


def surfaces():
    """Return (regions, meshes). Each mesh: name, kind, vertices, faces, vertex region index."""
    regions: list[dict] = []
    meshes: list[dict] = []

    for hemi, h in (("L", "lh"), ("R", "rh")):
        v, f = load_mesh(RAW / "enigma" / f"fsa5_{h}.gii")
        labels, _, names = nib.freesurfer.read_annot(RAW / "enigma" / f"fsa5_{h}_aparc.annot")
        assert len(labels) == len(v)
        vreg = np.full(len(v), 255, np.uint8)
        for i, raw_name in enumerate(names):
            name = raw_name.decode()
            if name in ("unknown", "corpuscallosum"):   # medial wall
                continue
            vreg[labels == i] = len(regions)
            regions.append({"id": f"{hemi}_{name}", "hemi": hemi, "kind": "cortex"})
        meshes.append({"name": f"cortex_{hemi}", "kind": "cortex", "v": v, "f": f, "r": vreg})
    assert len(regions) == 68, len(regions)

    for hemi, h in (("L", "lh"), ("R", "rh")):
        v, f = load_mesh(RAW / "enigma" / f"sctx_{h}.gii")
        counts = SCTX_COUNTS[hemi]
        assert sum(counts) == len(v), (hemi, sum(counts), len(v))
        block = np.repeat(np.arange(8), counts)
        # the block layout is only right if no triangle spans two structures
        assert (block[f] == block[f][:, :1]).all(), "sctx vertex blocks do not match faces"
        for k, name in enumerate(SCTX_NAMES):
            if name is None:
                continue
            keep = block == k
            remap = np.cumsum(keep) - 1
            faces = remap[f[keep[f[:, 0]]]]
            meshes.append({"name": f"{hemi}{name}", "kind": "subcortex", "v": v[keep], "f": faces,
                           "r": np.full(keep.sum(), len(regions), np.uint8)})
            regions.append({"id": f"{hemi}{name}", "hemi": hemi, "kind": "subcortex"})
    assert len(regions) == 82

    # label anchor: the region vertex nearest the region's mean position
    allv = np.vstack([m["v"] for m in meshes])
    allr = np.concatenate([m["r"] for m in meshes])
    for i, reg in enumerate(regions):
        pts = allv[allr == i]
        assert len(pts), reg["id"]
        a = pts[np.argmin(((pts - pts.mean(0)) ** 2).sum(1))]
        reg["anchor"] = [round(float(x), 2) for x in a]
    return regions, meshes


def resample(p: np.ndarray) -> np.ndarray:
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = int(np.clip(round(d[-1] / STEP_MM) + 1, 2, MAX_POINTS))
    s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, p[:, k]) for k in range(3)], axis=1)


def allocate(counts: np.ndarray, total: int) -> np.ndarray:
    """Paths per tract, proportional to sqrt(atlas count) so small tracts stay visible."""
    w = np.sqrt(counts.astype(float))
    lo, hi = 0.0, total / w.min()
    for _ in range(100):
        k = (lo + hi) / 2
        n = np.minimum(counts, np.maximum(MIN_PER_TRACT, np.round(k * w)))
        lo, hi = (k, hi) if n.sum() < total else (lo, k)
    return n.astype(int)


def fibres():
    rng = np.random.default_rng(SEED)
    z = zipfile.ZipFile(RAW / "hcp1065" / "hcp1065_avg_tracts_trk.zip")
    names = sorted(n for n in z.namelist()
                   if n.endswith(".trk.gz") and n.split("/")[0] not in SKIP_CATEGORIES)

    def load(name):
        data = gzip.decompress(z.read(name))
        return nib.streamlines.load(io.BytesIO(data)).streamlines   # RAS mm

    counts = []
    for n in names:
        counts.append(len(load(n)))
        print(f"  {n}: {counts[-1]}")
    take = allocate(np.array(counts), N_PATHS)

    tracts, paths, path_tract = [], [], []
    for t, (name, k) in enumerate(zip(names, take)):
        s = load(name)
        for i in np.sort(rng.choice(len(s), k, replace=False)):
            p = np.asarray(s[i], float)
            if len(p) >= 2:
                paths.append(resample(p))
                path_tract.append(t)
        cat, file = name.split("/")
        tracts.append({"name": file.removesuffix(".trk.gz"), "category": cat,
                       "atlas_paths": int(counts[t]), "kept": int(k)})
    return tracts, paths, np.array(path_tract, np.uint8)


class Blob:
    def __init__(self):
        self.parts, self.n = [], 0

    def add(self, a: np.ndarray) -> dict:
        b = a.tobytes()
        ref = {"offset": self.n, "length": int(a.size)}
        pad = -len(b) % 4
        self.parts += [b, b"\0" * pad]
        self.n += len(b) + pad
        return ref

    def write(self, path: Path):
        path.write_bytes(b"".join(self.parts))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    regions, meshes = surfaces()

    sblob, mesh_refs = Blob(), []
    for m in meshes:
        assert len(m["v"]) < 65536
        mesh_refs.append({"name": m["name"], "kind": m["kind"],
                          "positions": sblob.add(quantise(m["v"])),
                          "indices": sblob.add(m["f"].astype("<u2")),
                          "region": sblob.add(m["r"])})
    sblob.write(OUT / "surfaces.bin")

    tracts, paths, path_tract = fibres()
    fblob = Blob()
    fibre_refs = {
        "points": fblob.add(quantise(np.vstack(paths))),
        "lengths": fblob.add(np.array([len(p) for p in paths], np.uint8)),
        "tract": fblob.add(path_tract),
        "count": len(paths),
    }
    fblob.write(OUT / "fibres.bin")

    sources = ["enigma/fsa5_lh.gii", "enigma/fsa5_rh.gii", "enigma/sctx_lh.gii",
               "enigma/sctx_rh.gii", "enigma/fsa5_lh_aparc.annot",
               "enigma/fsa5_rh_aparc.annot", "hcp1065/hcp1065_avg_tracts_trk.zip"]
    manifest = {
        "space": "MNI152 RAS mm",
        "scale": SCALE,
        "regions": regions,
        "meshes": mesh_refs,
        "fibres": fibre_refs,
        "tracts": tracts,
        "source_sha256": {s: sha256(RAW / s) for s in sources},
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, separators=(",", ":")), "utf-8")

    lic = (RAW / "enigma" / "LICENSE").read_text("utf-8")
    (OUT / "LICENSE-ENIGMA.txt").write_text(lic, "utf-8")

    for f in sorted(OUT.iterdir()):
        print(f.name, f.stat().st_size)
    print("paths", len(paths), "points", sum(len(p) for p in paths))


if __name__ == "__main__":
    main()

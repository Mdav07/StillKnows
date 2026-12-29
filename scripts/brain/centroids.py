"""Derive 82 region centroids from ENIGMA's fsaverage5 surfaces -> data/brain/centroids.csv."""
from __future__ import annotations

import base64
import csv
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from stillknows.brain.data import load_connectome  # noqa: E402

RAW = ROOT / "data" / "raw" / "enigma"
OUT = ROOT / "data" / "brain" / "centroids.csv"
# aparc_fsa5 codes of the 68 regions, in matrix order (0, 4, 39 are unknown / corpus callosum),
# following parcel_to_surface in the ENIGMA Toolbox.
CTX_CODES = [*range(1, 4), *range(5, 39), *range(40, 71)]
# Codes 71-78 (left) and 79-86 (right): accumbens, amygdala, caudate, hippocampus,
# pallidum, putamen, thalamus, lateral ventricle. The ventricle is not used.
SCTX_CODES = [*range(71, 78), *range(79, 86)]


def vertices(path: Path) -> np.ndarray:
    for arr in ET.parse(path).getroot().iter("DataArray"):
        if arr.get("Intent") == "NIFTI_INTENT_POINTSET":
            assert arr.get("Encoding") == "GZipBase64Binary" and arr.get("Endian") == "LittleEndian"
            assert arr.get("ArrayIndexingOrder") == "RowMajorOrder"
            raw = zlib.decompress(base64.b64decode(arr.find("Data").text), 32 + 15)
            return np.frombuffer(raw, "<f4").reshape(int(arr.get("Dim0")), int(arr.get("Dim1")))
    raise ValueError(f"no point set in {path}")


def main() -> None:
    _, ids = load_connectome(82)
    rows = []
    for surf, parc, codes, names in (
        ("fsa5", "aparc_fsa5", CTX_CODES, ids[:68]),
        ("fsa5_with_sctx", "aparc_aseg_fsa5_with_sctx", SCTX_CODES, ids[68:]),
    ):
        V = np.vstack([vertices(RAW / f"{surf}_{h}.gii") for h in ("lh", "rh")])
        lab = np.loadtxt(RAW / f"{parc}.csv").astype(int)
        assert len(lab) == len(V), (surf, len(lab), len(V))
        for name, code in zip(names, codes, strict=True):
            c = V[lab == code].mean(axis=0)
            # hemisphere sanity check: left is negative x
            assert (c[0] < 0) == name.startswith("L"), (name, c)
            rows.append([name, *(f"{v:.3f}" for v in c)])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["region_id", "x", "y", "z"])
        w.writerows(rows)
    print(f"wrote {OUT} ({len(rows)} regions)")
    xyz = {r[0]: np.array(r[1:], float) for r in rows}
    for r in ("Lthal", "Lhippo", "Lamyg", "Laccumb", "L_precentral", "L_pericalcarine", "L_frontalpole"):
        print(r, xyz[r].round(1))


if __name__ == "__main__":
    main()

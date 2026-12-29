"""Download the needed ENIGMA Toolbox data files (data only, pinned commit).

Raw files go to data/raw/enigma/ (git-ignored); the connectivity matrices, labels
and licence are copied to data/brain/.
"""
from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

COMMIT = "4f4ff060aed4ce66e181988116385d5a21b47cd8"
BASE = f"https://raw.githubusercontent.com/MICA-MNI/ENIGMA/{COMMIT}/"
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "enigma"
OUT = ROOT / "data" / "brain"

MATRICES = [f"{k}{t}_{v}.csv" for k in ("struc", "func") for t in ("Matrix", "Labels")
            for v in ("ctx", "with_sctx")]
FILES = (
    ["LICENSE"]
    + [f"enigmatoolbox/datasets/matrices/hcp_connectivity/{f}" for f in MATRICES]
    + [f"enigmatoolbox/datasets/surfaces/{f}.gii" for f in
       ("fsa5_lh", "fsa5_rh", "fsa5_with_sctx_lh", "fsa5_with_sctx_rh")]
    + [f"enigmatoolbox/datasets/parcellations/{f}.csv" for f in
       ("aparc_fsa5", "aparc_aseg_fsa5_with_sctx")]
)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        name = f.rsplit("/", 1)[-1]
        with urllib.request.urlopen(BASE + f, timeout=60) as r:
            (RAW / name).write_bytes(r.read())
        print("downloaded", name)
    for name in MATRICES:
        shutil.copyfile(RAW / name, OUT / name)
    shutil.copyfile(RAW / "LICENSE", OUT / "LICENSE-ENIGMA.txt")


if __name__ == "__main__":
    main()

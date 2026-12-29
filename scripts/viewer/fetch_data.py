"""Download the public source data for the brain viewer into data/raw/ (git-ignored).

Everything fetched here is treated as data only; nothing downloaded is executed.

    .venv/Scripts/python scripts/viewer/fetch_data.py
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"

ENIGMA = "https://raw.githubusercontent.com/MICA-MNI/ENIGMA/master/"
_SURF = "enigmatoolbox/datasets/surfaces/"
_ANNOT = "enigmatoolbox/permutation_testing/annot/"
HCP = "https://github.com/data-others/atlas/releases/download/hcp1065/"

SOURCES = {
    **{f"enigma/{n}": ENIGMA + _SURF + n
       for n in ("fsa5_lh.gii", "fsa5_rh.gii", "sctx_lh.gii", "sctx_rh.gii")},
    **{f"enigma/{n}": ENIGMA + _ANNOT + n
       for n in ("fsa5_lh_aparc.annot", "fsa5_rh_aparc.annot")},
    "enigma/LICENSE": ENIGMA + "LICENSE",
    # about 590 MB
    "hcp1065/hcp1065_avg_tracts_trk.zip": HCP + "hcp1065_avg_tracts_trk.zip",
}


def main() -> None:
    for rel, url in SOURCES.items():
        dest = RAW / rel
        if dest.exists():
            print("have   ", rel)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        print("fetch  ", rel, "<-", url)
        part = dest.with_name(dest.name + ".part")
        urllib.request.urlretrieve(url, part)
        part.replace(dest)


if __name__ == "__main__":
    main()

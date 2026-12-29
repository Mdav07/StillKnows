"""Load the ENIGMA Toolbox HCP matrices stored in data/brain/."""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "brain"
_SUFFIX = {68: "ctx", 82: "with_sctx"}


def _load(kind: str, n_regions: int, data_dir) -> tuple[np.ndarray, list[str]]:
    if n_regions not in _SUFFIX:
        raise ValueError("n_regions must be 68 or 82")
    d = Path(data_dir or DATA_DIR)
    suffix = _SUFFIX[n_regions]
    M = np.loadtxt(d / f"{kind}Matrix_{suffix}.csv", delimiter=",")
    ids = (d / f"{kind}Labels_{suffix}.csv").read_text(encoding="utf-8").strip().split(",")
    if M.shape != (n_regions, n_regions) or len(ids) != n_regions:
        raise ValueError(f"unexpected shape for {kind} {suffix}: {M.shape}, {len(ids)} labels")
    return M, ids


def load_connectome(n_regions: int = 82, data_dir=None):
    """(structural connectivity, region ids), values as published by ENIGMA."""
    return _load("struc", n_regions, data_dir)


def load_fc(n_regions: int = 82, data_dir=None):
    """(resting-state functional connectivity, region ids)."""
    return _load("func", n_regions, data_dir)


def load_lengths(region_ids: list[str], data_dir=None) -> np.ndarray:
    """Euclidean distance (mm) between region surface centroids.

    A proxy for link length, derived by scripts/brain/centroids.py. It is not
    the length of the fibres themselves.
    """
    with open(Path(data_dir or DATA_DIR) / "centroids.csv", newline="", encoding="utf-8") as f:
        xyz = {r["region_id"]: [float(r[k]) for k in "xyz"] for r in csv.DictReader(f)}
    P = np.array([xyz[r] for r in region_ids])
    return np.linalg.norm(P[:, None, :] - P[None, :, :], axis=2)

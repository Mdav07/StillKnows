"""Vectorized replay of ``stillknows.model`` over a whole log.

Same equations as ``model.update``, ``model.recall`` and
``model.brain_half_life`` (equivalence is tested in tests/gates). Two facts make
1,000 wirings cheap: the state updates do not depend on gamma or K, and the
recent practice e_j does not depend on them either. So each wiring only needs
``sum_j K[i][j] * e_j``.

Public logs have no confidence or help flag: confidence is fixed at
``CONFIDENCE`` and ``assisted`` is False for every attempt and every wiring.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from stillknows.model import Params

from .data import Logs

CONFIDENCE = 0.5


@dataclass
class Sequences:
    """Attempts grouped by (student, skill), for stepping through them."""

    order: np.ndarray   # log row indices, longest group first, time order inside
    start: np.ndarray   # start of each group in ``order``
    length: np.ndarray  # group sizes, non-increasing


def sequences(logs: Logs) -> Sequences:
    key = logs.student * len(logs.skill_ids) + logs.skill
    by_key = np.argsort(key, kind="stable")
    _, first, length = np.unique(key[by_key], return_index=True, return_counts=True)
    longest = np.argsort(-length, kind="stable")
    return Sequences(by_key, first[longest], length[longest])


def scored_rows(logs: Logs, seq: Sequences) -> np.ndarray:
    """Boolean mask: attempts with an earlier attempt on the same skill."""
    mask = np.ones(len(logs), dtype=bool)
    mask[seq.order[seq.start]] = False
    return mask


def replay_states(logs: Logs, seq: Sequences, params: Params,
                  confidence: float = CONFIDENCE) -> tuple[np.ndarray, np.ndarray]:
    """Per row, the pre-attempt half-life and days since last practice
    (NaN on a skill's first attempt).
    """
    p = params
    conf = p.confidence_floor + (1 - p.confidence_floor) * confidence
    ratio = np.minimum(1.0, p.quick_response_s / np.maximum(logs.response_s, 1e-9))
    quality = conf * (p.speed_floor + (1 - p.speed_floor) * ratio)
    wrong_scale = 1.0 - p.confident_wrong_penalty * confidence
    loss = np.log(p.fail_factor * wrong_scale)

    half_life = np.full(len(logs), np.nan)
    delta = np.full(len(logs), np.nan)

    rows = seq.order[seq.start]
    score, q = logs.correct[rows], quality[rows]
    h_right = p.h_first_wrong + (p.h_first_right - p.h_first_wrong) * q
    log_h = score * np.log(h_right) + (1 - score) * np.log(p.h_first_wrong * wrong_scale)
    h = np.clip(np.exp(log_h), p.h_min, p.h_max)
    last = logs.t_days[rows].copy()

    negated = -seq.length
    for k in range(1, int(seq.length[0])):
        n = np.searchsorted(negated, -k, side="left")  # groups longer than k
        rows = seq.order[seq.start[:n] + k]
        d = np.maximum(0.0, logs.t_days[rows] - last[:n])
        half_life[rows] = h[:n]
        delta[rows] = d
        difficulty = 1.0 - 2.0 ** (-d / h[:n])
        gain = np.log1p(quality[rows] * (p.growth_massed + p.growth_spaced * difficulty))
        score = logs.correct[rows]
        h[:n] = np.clip(np.exp(np.log(h[:n]) + score * gain + (1 - score) * loss),
                        p.h_min, p.h_max)
        last[:n] = np.maximum(last[:n], logs.t_days[rows])
    return half_life, delta


@dataclass
class Practice:
    """Sparse e_j: one entry per (scored row, other skill practised before)."""

    n_rows: int           # number of selected rows
    row: np.ndarray       # position within the selection
    pair: np.ndarray      # target_skill * n_wired + other_skill
    e: np.ndarray
    n_wired: int


def recent_practice(logs: Logs, select: np.ndarray, wired_index: np.ndarray,
                    n_wired: int, tau_days: float) -> Practice:
    """e_j for the rows in ``select`` (boolean mask).

    ``wired_index[skill code]`` is the skill's row in K, or -1 if it has none.
    """
    position = np.cumsum(select) - 1
    bounds = np.flatnonzero(np.diff(logs.student)) + 1
    starts = np.concatenate(([0], bounds))
    ends = np.concatenate((bounds, [len(logs)]))
    out_row, out_pair, out_e = [], [], []
    wired = wired_index[logs.skill]
    for a, b in zip(starts, ends):
        target = wired[a:b]
        rows = np.flatnonzero(select[a:b] & (target >= 0))
        if not rows.size:
            continue
        present = np.unique(target[target >= 0])
        onehot = target[:, None] == present[None, :]
        t = logs.t_days[a:b][:, None]
        count = np.cumsum(onehot, axis=0) - onehot            # attempts before row
        last = np.maximum.accumulate(np.where(onehot, t, -np.inf), axis=0)
        count, age_from = count[rows], last[rows]  # own column is masked below
        use = (count > 0) & (present[None, :] != target[rows][:, None])
        r, c = np.nonzero(use)
        age = np.maximum(0.0, t[rows[r], 0] - age_from[r, c])
        out_row.append(position[a + rows[r]].astype(np.int32))
        out_pair.append((target[rows[r]] * n_wired + present[c]).astype(np.int32))
        out_e.append((count[r, c] * 2.0 ** (-age / tau_days)).astype(np.float64))

    def cat(parts, dtype):
        return np.concatenate(parts) if parts else np.empty(0, dtype=dtype)

    return Practice(int(select.sum()), cat(out_row, np.int32), cat(out_pair, np.int32),
                    cat(out_e, np.float64), n_wired)


def nudge(practice: Practice, K: np.ndarray) -> np.ndarray:
    """sum_{j != i} K[i][j] * e_j for every selected row."""
    K = np.asarray(K, dtype=float)
    if K.shape != (practice.n_wired, practice.n_wired):
        raise ValueError(f"K is {K.shape}, expected {(practice.n_wired,) * 2}")
    return np.bincount(practice.row, weights=practice.e * K.ravel()[practice.pair],
                       minlength=practice.n_rows)


def forecast(half_life: np.ndarray, delta: np.ndarray, boost: np.ndarray | None = None,
             gamma: float = 0.0, h_max: float = Params().h_max) -> np.ndarray:
    """Forecast recall (unclipped), with the brain nudge when gamma != 0."""
    if boost is None or gamma == 0.0:
        return 2.0 ** (-delta / half_life)
    log2_h = np.minimum(np.log2(half_life) + gamma * boost,
                        np.log2(np.maximum(h_max, half_life)))
    return 2.0 ** (-delta / 2.0 ** log2_h)

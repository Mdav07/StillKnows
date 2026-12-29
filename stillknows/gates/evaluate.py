"""Gate A: fit on training students, score held-out students, apply the rule.

The rule (StillKnows-proposal.md, "Evaluation"): keep the learner model only if
it beats a simple logistic baseline; keep the wiring only if it beats no wiring
and 95% of 1,000 scrambles. "Beats" means strictly lower held-out log loss.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Callable

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from stillknows.model import BOUNDS, DEFAULT_NAMES, Params
from stillknows.model.fit import CLIP

from .data import Logs
from .replay import (CONFIDENCE, forecast, nudge, recent_practice, replay_states,
                     scored_rows, sequences)

N_SCRAMBLES = 1000
SCRAMBLE_SHARE = 0.95
TEST_FRACTION = 0.2
# Fixed before any result was seen. Not in the proposal: if the median Pearson
# correlation between real and scrambled off-diagonal relatedness reaches this,
# the two cannot be told apart and the wiring question is "untestable".
UNTESTABLE_CORRELATION = 0.98


@dataclass
class Wiring:
    """Relatedness for the real connectome and a generator of scrambled ones."""

    skill_ids: list[str]                                   # order of K
    real: np.ndarray
    scrambled: Callable[[np.random.Generator], np.ndarray]
    description: str = "unspecified"


def split_students(n_students: int, test_fraction: float, seed: int) -> np.ndarray:
    """Boolean array: True for test students."""
    if n_students < 2:
        raise ValueError("need at least two students")
    n_test = min(n_students - 1, max(1, round(n_students * test_fraction)))
    test = np.zeros(n_students, dtype=bool)
    test[np.random.default_rng(seed).permutation(n_students)[:n_test]] = True
    return test


def point_losses(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, CLIP, 1 - CLIP)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def mean_loss(p: np.ndarray, y: np.ndarray) -> float:
    return float(point_losses(p, y).mean())


def auc(p: np.ndarray, y: np.ndarray) -> float | None:
    """Area under the ROC curve (average ranks for ties); None if one class."""
    pos = y >= 0.5
    n1 = int(pos.sum())
    n0 = len(y) - n1
    if not n1 or not n0:
        return None
    _, inverse, counts = np.unique(p, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(counts) - (counts - 1) / 2)[inverse]
    return float((ranks[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# --- logistic baseline -----------------------------------------------------

def baseline_features(logs: Logs, seq, train_rows: np.ndarray) -> np.ndarray:
    """1, log(1+earlier right), log(1+earlier wrong), log(1+days since last),
    and the skill's log-odds of a right answer on TRAINING students.
    """
    n = len(logs)
    lengths = seq.length
    ends = np.cumsum(lengths)
    offset = np.repeat(ends - lengths, lengths)
    idx = np.repeat(seq.start, lengths) + np.arange(n) - offset
    rows = seq.order[idx]                    # group by group, in time order
    y = logs.correct[rows]
    total = np.concatenate(([0.0], np.cumsum(y)))
    wins, fails, gap = np.empty(n), np.empty(n), np.zeros(n)
    wins[rows] = total[np.arange(n)] - total[offset]
    fails[rows] = np.arange(n) - offset - wins[rows]
    later = np.flatnonzero(np.arange(n) > offset)
    gap[rows[later]] = np.maximum(0.0, logs.t_days[rows[later]] - logs.t_days[rows[later - 1]])

    k = len(logs.skill_ids)
    right = np.bincount(logs.skill[train_rows], weights=logs.correct[train_rows], minlength=k)
    seen = np.bincount(logs.skill[train_rows], minlength=k)
    overall = (logs.correct[train_rows].sum() + 1) / (train_rows.sum() + 2)
    rate = (right + 10 * overall) / (seen + 10)
    logit = np.log(rate / (1 - rate))
    return np.column_stack([np.ones(n), np.log1p(np.maximum(wins, 0)),
                            np.log1p(np.maximum(fails, 0)), np.log1p(gap), logit[logs.skill]])


def fit_logistic(X: np.ndarray, y: np.ndarray, ridge: float = 1e-6) -> np.ndarray:
    def objective(w):
        z = X @ w
        value = np.mean(np.logaddexp(0, z) - y * z) + 0.5 * ridge * w @ w
        grad = X.T @ (1 / (1 + np.exp(-np.clip(z, -500, 500))) - y) / len(y) + ridge * w
        return value, grad

    return minimize(objective, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x


# --- learner model ---------------------------------------------------------

def fit_params(logs: Logs, start: Params, names=DEFAULT_NAMES,
               max_iter: int = 200) -> tuple[Params, dict]:
    """Fit the learner model (gamma = 0) to ``logs``, which hold training
    students only. Same objective and bounds as ``stillknows.model.fit``.
    """
    seq = sequences(logs)
    mask = scored_rows(logs, seq)
    y = logs.correct[mask]

    def encode(name, value):
        low, high, is_log = BOUNDS[name]
        value = min(high, max(low, value))
        return float(np.log(value)) if is_log else float(value)

    def decode(x):
        return replace(start, **{n: float(np.exp(v)) if BOUNDS[n][2] else float(v)
                                 for n, v in zip(names, x)})

    def loss(params):
        h, d = replay_states(logs, seq, params)
        return mean_loss(forecast(h[mask], d[mask]), y)

    begin = loss(start)
    if not names:
        return start, {"train_log_loss": begin, "start_log_loss": begin, "fitted": []}
    result = minimize(lambda x: loss(decode(x)),
                      np.array([encode(n, getattr(start, n)) for n in names]),
                      method="Powell",
                      bounds=[(encode(n, BOUNDS[n][0]), encode(n, BOUNDS[n][1])) for n in names],
                      options={"maxiter": max_iter, "xtol": 1e-4, "ftol": 1e-7})
    better = float(result.fun) <= begin
    return (decode(result.x) if better else start), {
        "train_log_loss": float(result.fun) if better else begin,
        "start_log_loss": begin, "fitted": list(names),
        "success": bool(result.success), "message": str(result.message)}


def fit_gamma(half_life, delta, boost, y, h_max: float) -> tuple[float, float]:
    """(gamma, training log loss): 0 and a log grid, then a bounded refine."""
    low, high, _ = BOUNDS["gamma"]

    def loss(g):
        return mean_loss(forecast(half_life, delta, boost, g, h_max), y)

    grid = np.concatenate(([0.0], np.logspace(-6, np.log10(high), 13)))
    values = [loss(g) for g in grid]
    i = int(np.argmin(values))
    best_g, best = float(grid[i]), values[i]
    lo, hi = float(grid[max(i - 1, 0)]), float(grid[min(i + 1, len(grid) - 1)])
    if hi > lo:
        r = minimize_scalar(loss, bounds=(max(lo, low), hi), method="bounded",
                            options={"xatol": max(hi * 1e-3, 1e-9)})
        if r.fun < best:
            best_g, best = float(r.x), float(r.fun)
    return best_g, best


# --- testability -----------------------------------------------------------

def similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson correlation of the off-diagonal entries (1.0 if flat)."""
    off = ~np.eye(len(a), dtype=bool)
    x, y = a[off], b[off]
    if x.size < 2 or np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return 1.0
    return float(np.corrcoef(x, y)[0, 1])


def bootstrap_ci(diff_sum: np.ndarray, count: np.ndarray, rng, n: int = 2000) -> list[float]:
    """95% interval of the mean loss difference, resampling test students."""
    draws = []
    for _ in range(n):
        pick = rng.integers(len(count), size=len(count))
        draws.append(diff_sum[pick].sum() / count[pick].sum())
    return [float(v) for v in np.percentile(draws, [2.5, 97.5])]


# --- the gate --------------------------------------------------------------

def run_gate_a(logs: Logs, wiring: Wiring | None = None, *, data_label: str,
               n_scrambles: int = N_SCRAMBLES, test_fraction: float = TEST_FRACTION,
               seed: int = 0, params: Params = Params(), fit_names=DEFAULT_NAMES,
               fit_max_students: int | None = None, progress=None) -> dict:
    """Run Gate A and return the report as a JSON-ready dict.

    ``data_label`` says what the data are (mark synthetic data as synthetic).
    ``wiring`` supplies relatedness and scrambles; without it only the learner
    model is judged.
    """
    say = progress or (lambda message: None)
    n_students = len(logs.student_ids)
    test_student = split_students(n_students, test_fraction, seed)
    seq = sequences(logs)
    scored = scored_rows(logs, seq)
    is_test = test_student[logs.student]
    train, test = scored & ~is_test, scored & is_test
    if not train.any() or not test.any():
        raise ValueError("train and test students both need a skill practised twice")

    notes = []
    deviations = []
    if n_scrambles != N_SCRAMBLES:
        deviations.append(f"{n_scrambles} scrambles instead of {N_SCRAMBLES}")

    # Testability is decided from the wiring alone, before any outcome is scored.
    wired_skills: list[str] = []
    testability = None
    scrambles: list[np.ndarray] = []
    if wiring is not None:
        in_data = [i for i, s in enumerate(wiring.skill_ids) if s in set(logs.skill_ids)]
        wired_skills = [wiring.skill_ids[i] for i in in_data]
        if len(wired_skills) < 2:
            notes.append("Fewer than two skills in the data have relatedness scores.")
        else:
            take = np.ix_(in_data, in_data)
            real = np.asarray(wiring.real, dtype=float)[take]
            rng = np.random.default_rng([seed, 1])
            for n in range(n_scrambles):
                scrambles.append(np.asarray(wiring.scrambled(rng), dtype=float)[take])
                if (n + 1) % 100 == 0:
                    say(f"generated {n + 1}/{n_scrambles} scrambles")
            r = np.array([similarity(real, K) for K in scrambles])
            testability = {
                "median_correlation_real_vs_scrambled": float(np.median(r)),
                "min_correlation": float(r.min()), "max_correlation": float(r.max()),
                "threshold": UNTESTABLE_CORRELATION,
                "testable": bool(np.median(r) < UNTESTABLE_CORRELATION),
            }

    say("fitting learner model on training students")
    fit_students = np.flatnonzero(~test_student)
    if fit_max_students is not None and fit_max_students < len(fit_students):
        fit_students = np.random.default_rng([seed, 2]).choice(
            fit_students, fit_max_students, replace=False)
        notes.append(f"Learner model parameters fitted on {fit_max_students} training students.")
    fitted, fit_info = fit_params(_take(logs, np.isin(logs.student, fit_students)),
                                  replace(params, gamma=0.0), fit_names)
    half_life, delta = replay_states(logs, seq, fitted)

    say("fitting logistic baseline")
    X = baseline_features(logs, seq, ~is_test)
    weights = fit_logistic(X[train], logs.correct[train])
    y = logs.correct[test]
    predictions = {
        "logistic_baseline": 1 / (1 + np.exp(-(X[test] @ weights))),
        "learner_no_wiring": forecast(half_life[test], delta[test]),
    }
    gammas: dict[str, float] = {}
    scramble_losses = np.array([])
    wiring_report = None

    if scrambles and testability["testable"]:
        say("replaying recent practice")
        index = {s: k for k, s in enumerate(wired_skills)}
        wired_index = np.array([index.get(s, -1) for s in logs.skill_ids])
        tau = fitted.practice_tau_days
        on_train = recent_practice(logs, train, wired_index, len(wired_skills), tau)
        on_test = recent_practice(logs, test, wired_index, len(wired_skills), tau)

        def evaluate(K):
            g, _ = fit_gamma(half_life[train], delta[train], nudge(on_train, K),
                             logs.correct[train], fitted.h_max)
            p = forecast(half_life[test], delta[test], nudge(on_test, K), g, fitted.h_max)
            return g, p

        gammas["real"], predictions["learner_real_wiring"] = evaluate(real)
        losses, scramble_gammas = [], []
        for n, K in enumerate(scrambles):
            g, p = evaluate(K)
            scramble_gammas.append(g)
            losses.append(mean_loss(p, y))
            if (n + 1) % 100 == 0:
                say(f"scored {n + 1}/{n_scrambles} scrambles")
        scramble_losses = np.array(losses)
        wiring_report = {
            "gamma_real": gammas["real"],
            "gamma_scrambled_median": float(np.median(scramble_gammas)),
            "n_skills_wired": len(wired_skills),
            "test_rows_with_nonzero_nudge": float(np.mean(nudge(on_test, real) > 0)),
        }

    models = {name: {"test_log_loss": mean_loss(p, y), "test_auc": auc(p, y)}
              for name, p in predictions.items()}

    # Uncertainty, for information only: the pre-written rule does not use it.
    students = logs.student[test]
    count = np.bincount(students, minlength=n_students)[test_student]

    def interval(a, b):
        d = point_losses(predictions[a], y) - point_losses(predictions[b], y)
        total = np.bincount(students, weights=d, minlength=n_students)[test_student]
        return bootstrap_ci(total[count > 0], count[count > 0], np.random.default_rng([seed, 3]))

    base = models["logistic_baseline"]["test_log_loss"]
    none = models["learner_no_wiring"]["test_log_loss"]
    learner = {
        "keep": bool(none < base),
        "loss_minus_baseline": none - base,
        "ci95_loss_minus_baseline": interval("learner_no_wiring", "logistic_baseline"),
    }
    if wiring is None or len(wired_skills) < 2:
        verdict = {"status": "not_run", "reason": "no relatedness scores for the data's skills"}
    elif not testability["testable"]:
        verdict = {"status": "untestable",
                   "reason": "real and scrambled relatedness are nearly identical"}
    else:
        real_loss = models["learner_real_wiring"]["test_log_loss"]
        share = float(np.mean(real_loss < scramble_losses))
        beats_none = bool(real_loss < none)
        keep = beats_none and share >= SCRAMBLE_SHARE
        verdict = {
            "status": "keep" if keep else "drop",
            "beats_no_wiring": beats_none,
            "share_of_scrambles_beaten": share,
            "required_share": SCRAMBLE_SHARE,
            "loss_minus_no_wiring": real_loss - none,
            "ci95_loss_minus_no_wiring": interval("learner_real_wiring", "learner_no_wiring"),
            **wiring_report,
        }
        if deviations:
            verdict["status"] = f"{verdict['status']} (not the pre-written test)"
        if not learner["keep"]:
            notes.append("The learner model lost to the baseline, so the wiring result "
                         "does not by itself justify using it.")

    return {
        "gate": "A",
        "data_label": data_label,
        "data": {**logs.meta, "n_students": n_students, "n_interactions": len(logs),
                 "n_skills": len(logs.skill_ids),
                 "train_students": int((~test_student).sum()),
                 "test_students": int(test_student.sum()),
                 "train_scored_rows": int(train.sum()), "test_scored_rows": int(test.sum())},
        "settings": {
            "seed": seed, "test_fraction": test_fraction, "n_scrambles": n_scrambles,
            "clip": CLIP, "fixed_confidence": CONFIDENCE,
            "wiring": None if wiring is None else wiring.description,
            "scored": "attempts with an earlier attempt on the same skill",
        },
        "params": asdict(fitted),
        "param_fit": fit_info,
        "baseline_weights": dict(zip(
            ["intercept", "log1p_right", "log1p_wrong", "log1p_days", "skill_logit"],
            map(float, weights))),
        "models": models,
        "testability": testability,
        "scrambles": None if not scramble_losses.size else {
            "test_log_loss_mean": float(scramble_losses.mean()),
            "test_log_loss_min": float(scramble_losses.min()),
            "test_log_loss_max": float(scramble_losses.max()),
            "test_log_losses": [float(v) for v in scramble_losses],
        },
        "decision": {"learner_model": learner, "wiring": verdict},
        "deviations_from_rule": deviations,
        "notes": notes,
    }


def _take(logs: Logs, mask: np.ndarray) -> Logs:
    return Logs(logs.student[mask], logs.skill[mask], logs.correct[mask], logs.t_days[mask],
                logs.response_s[mask], logs.student_ids, logs.skill_ids, logs.meta)

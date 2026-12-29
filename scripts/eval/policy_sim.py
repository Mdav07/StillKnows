"""SIMULATION ONLY: compare review schedules at an equal practice count.

Nothing here is data from real students. Run from the project root:

    .venv/Scripts/python scripts/eval/policy_sim.py

A simulated learner holds the "true" memory. A schedule sees only what a tutor
would see (right or wrong, confidence, response time) and picks review times.
Scores are the learner's true chance of recall on the test day.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from stillknows.model import Attempt, Params, next_review_t, recall, update  # noqa: E402

LABEL = "SIMULATION: not student data"
WINDOW = 14.0             # days available for practice; the quiz is at the end
GAP = 5 / 1440            # shortest time between two practices of one skill
HORIZONS = (1, 7, 28)     # test days, counted from the quiz
BASELINES = ("cram", "even", "expanding")
# "reserve" is the scheduler told the quiz date: its last practice waits for quiz day.
# That rule was fixed before its first run. It exists only here, not in the app.
POLICIES = (*BASELINES, "scheduler", "reserve")
SKILLS = 6


@dataclass(frozen=True)
class Traits:
    """One simulated student on one skill."""
    memory: float = 1.0   # multiplies how long memories last
    growth: float = 1.0   # multiplies how much a success strengthens them


# ---------------------------------------------------------------- learners ----
# Each learner has p(t), the true chance of recall, and practice(t, correct).

class OurModel:
    """The tutor's own model with its own settings. Circular by construction."""

    def __init__(self, traits: Traits):
        self.state = None

    def p(self, t: float) -> float:
        return 0.5 if self.state is None else recall(self.state, t)

    def practice(self, t: float, correct: float) -> None:
        self.state = update(self.state, Attempt("s", "q", t, correct, 0.6, 0.6, 20.0))


class Curve:
    """Own strength rule. ``s`` is the days until recall falls to 50%.

    ``d`` is None for an exponential curve, else a power law with exponent d.
    ``spacing`` is the extra gain from a hard (low p) successful recall.
    """

    def __init__(self, traits: Traits, d: float | None, spacing: float,
                 massed: float, s0: float = 1.0):
        self.traits, self.d, self.spacing, self.massed = traits, d, spacing, massed
        self.s0 = s0 * traits.memory
        self.s = None
        self.last = 0.0

    def p(self, t: float) -> float:
        if self.s is None:
            return 0.5
        x = max(0.0, t - self.last) / self.s
        if self.d is None:
            return 2.0 ** -x
        return (1.0 + (2.0 ** (1.0 / self.d) - 1.0) * x) ** -self.d

    def practice(self, t: float, correct: float) -> None:
        if self.s is None:
            self.s = self.s0 if correct else 0.5 * self.s0
        elif correct:
            gain = self.massed + self.spacing * (1.0 - self.p(t))
            self.s *= 1.0 + self.traits.growth * gain
        else:
            self.s *= 0.7
        self.s = min(365.0, self.s)
        self.last = t


class ActivationModel:
    """ACT-R style memory after Pavlik & Anderson (2005): every practice leaves
    a trace that fades as a power of its age; traces made while the memory is
    still strong fade faster. It has no half-life. Values are illustrative.
    """
    C, ALPHA, TAU, NOISE = 0.217, 0.177, -0.704, 0.255
    BETWEEN_SESSIONS = 0.025   # time away from study counts for less
    HOUR = 3600.0

    def __init__(self, traits: Traits):
        # A stronger memory is a lower retrieval threshold.
        self.tau = self.TAU - self.NOISE * math.log(traits.memory)
        self.alpha = self.ALPHA / math.sqrt(traits.growth)
        self.traces: list[tuple[float, float]] = []   # (time, decay)

    def _activation(self, t: float) -> float:
        total = 0.0
        for when, decay in self.traces:
            seconds = max(1.0, (t - when) * 86400.0)
            age = min(seconds, self.HOUR) + self.BETWEEN_SESSIONS * max(0.0, seconds - self.HOUR)
            total += max(age, 1.0) ** -decay
        return math.log(total)

    def p(self, t: float) -> float:
        if not self.traces:
            return 0.5
        return 1.0 / (1.0 + math.exp((self.tau - self._activation(t)) / self.NOISE))

    def practice(self, t: float, correct: float) -> None:
        strength = math.exp(self._activation(t)) if self.traces else 0.0
        self.traces.append((t, self.C * strength + self.alpha))


@dataclass(frozen=True)
class Scenario:
    name: str
    make: object               # Traits -> learner
    varied: bool = False       # do students and skills differ?


def _power(traits):
    return Curve(traits, d=0.5, spacing=2.0, massed=0.3)


SCENARIOS = (
    Scenario("Matches our model (sanity check)", OurModel),
    Scenario("Power-law forgetting", _power),
    Scenario("Activation model (ACT-R style)", ActivationModel),
    Scenario("Mixed students, exponential", lambda t: Curve(t, None, 3.0, 0.15), True),
    Scenario("Mixed students, power law", _power, True),
    Scenario("No bonus for spacing", lambda t: Curve(t, None, 0.0, 1.0)),
    Scenario("Slow forgetters (memories last 8x)", lambda t: _power(Traits(8.0, 1.0))),
    Scenario("Fast forgetters (memories last 1/8)", lambda t: _power(Traits(0.125, 1.0))),
)


# --------------------------------------------------------------- schedules ----

def fixed_times(policy: str, n: int, window: float = WINDOW) -> list[float]:
    """Times that do not depend on the answers."""
    if policy == "cram":                      # all on the last evening
        return [window + i * GAP for i in range(n)]
    if n == 1:
        return [0.0]
    if policy == "even":
        return [window * i / (n - 1) for i in range(n)]
    if policy == "expanding":                 # gaps 1, 2, 4, ... scaled to fit
        return [window * (2 ** i - 1) / (2 ** (n - 1) - 1) for i in range(n)]
    raise ValueError(policy)


def run(policy: str, learner, draws: np.ndarray, params: Params = Params()):
    """Practise ``len(draws)`` times. Returns (times, learner).

    ``draws`` has one row per practice: uniform, normal, normal. Every policy
    gets the same rows, so differences come from timing.
    """
    n = len(draws)
    adaptive = policy in ("scheduler", "reserve")
    planned = None if adaptive else fixed_times(policy, n)
    state, t, times = None, 0.0, []
    for i, (u, z_conf, z_time) in enumerate(draws):
        if planned is not None:
            t = planned[i]
        elif policy == "reserve" and i == n - 1:
            t = max(t + GAP, WINDOW)
        elif state is not None:
            # Review when forecast recall hits 70%. A review due after the quiz
            # is pulled back to the quiz, so the practice count stays equal.
            due = max(t + GAP, next_review_t(state, params))
            t = max(t + GAP, min(due, WINDOW))
        p = learner.p(t)
        correct = float(u < p)
        confidence = float(np.clip(0.2 + 0.6 * p + 0.15 * z_conf, 0.0, 1.0))
        response_s = float(math.exp(math.log(35 - 20 * p) + 0.4 * z_time))
        learner.practice(t, correct)
        state = update(state, Attempt("s", f"q{i}", t, correct, confidence,
                                      confidence, response_s), params)
        times.append(t)
    return times, learner


# -------------------------------------------------------------- experiment ----

def simulate(scenario: Scenario, n_practices: int = 5, students: int = 500,
             seed: int = 2026) -> dict:
    """Mean true recall per student.

    "quiz": {policy: array (students, horizons)}, tests counted from the quiz.
    "own": same, counted from that schedule's own last practice.
    "last": {policy: mean day of the last practice}.
    """
    rng = np.random.default_rng(seed)
    quiz = {k: np.zeros((students, len(HORIZONS))) for k in POLICIES}
    own = {k: np.zeros((students, len(HORIZONS))) for k in POLICIES}
    last = {k: 0.0 for k in POLICIES}
    for s in range(students):
        memory, growth = 1.0, 1.0
        if scenario.varied:
            memory, growth = np.exp(rng.normal(0, (1.0, 0.6)))
        for _ in range(SKILLS):
            difficulty = math.exp(rng.normal(0, 0.5)) if scenario.varied else 1.0
            traits = Traits(float(memory) * difficulty, float(growth))
            draws = np.column_stack([rng.random(n_practices),
                                     rng.standard_normal((n_practices, 2))])
            for policy in POLICIES:
                times, learner = run(policy, scenario.make(traits), draws)
                quiz[policy][s] += [learner.p(WINDOW + h) / SKILLS for h in HORIZONS]
                own[policy][s] += [learner.p(times[-1] + h) / SKILLS for h in HORIZONS]
                last[policy] += times[-1] / (students * SKILLS)
    return {"quiz": quiz, "own": own, "last": last}


def table(results: dict, horizon: int, anchor: str = "quiz") -> str:
    i = HORIZONS.index(horizon)
    lines = ["| Simulated learner | Cram | Even | Expanding | 70% scheduler | "
             "70% + quiz-day practice | Scheduler minus best baseline | "
             "Quiz-day version minus best baseline | Quiz-day version minus scheduler |",
             "|" + "---|" * 9]

    def gap(a, b):
        diff = a - b                            # paired by student
        half = 1.96 * diff.std(ddof=1) / math.sqrt(len(diff))
        return f"{100 * diff.mean():+.1f} (±{100 * half:.1f}"

    for name, result in results.items():
        scores = {k: result[anchor][k][:, i] for k in POLICIES}
        best = max(BASELINES, key=lambda k: scores[k].mean())
        cells = " | ".join(f"{100 * scores[k].mean():.0f}" for k in POLICIES)
        lines.append(f"| {name} | {cells} | "
                     f"{gap(scores['scheduler'], scores[best])}, vs {best}) | "
                     f"{gap(scores['reserve'], scores[best])}, vs {best}) | "
                     f"{gap(scores['reserve'], scores['scheduler'])}) |")
    return "\n".join(lines)


def main(argv=None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--students", type=int, default=500)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--practices", type=int, nargs="+", default=[5, 3, 8],
                        help="practice counts to run; separate counts can run side by side")
    args = parser.parse_args(argv)
    print(f"{LABEL}. {args.students} simulated students, {SKILLS} skills each, "
          f"seed {args.seed}. Cells are % true recall.")
    for n in args.practices:
        results = {sc.name: simulate(sc, n, args.students, args.seed) for sc in SCENARIOS}
        for horizon in (HORIZONS if n == 5 else (7, 28)):
            print(f"\n## {n} practices, {horizon} days after the quiz\n")
            print(table(results, horizon))
        for horizon in (7, 28):
            print(f"\n## {n} practices, {horizon} days after each schedule's own "
                  "last practice\n")
            print(table(results, horizon, "own"))
        print(f"\nMean day of last practice ({n} practices, quiz on day {WINDOW:.0f}):")
        for name, r in results.items():
            print(f"  {name}: " + ", ".join(f"{k} {r['last'][k]:.1f}" for k in POLICIES))
        if n == 5:
            r = results["Mixed students, power law"]
            order = np.argsort(r["quiz"]["cram"][:, 1])   # weakest memory first
            third = len(order) // 3
            print("\nMixed students, power law, by memory strength (7 / 28 days):")
            for label, idx in (("weakest third", order[:third]),
                               ("strongest third", order[-third:])):
                print(f"  {label}: " + ", ".join(
                    f"{k} {100 * r['quiz'][k][idx, 1].mean():.0f}/"
                    f"{100 * r['quiz'][k][idx, 2].mean():.0f}" for k in POLICIES))


if __name__ == "__main__":
    main()

"""Checks that the schedule simulation compares like with like."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

PATH = Path(__file__).resolve().parents[2] / "scripts" / "eval" / "policy_sim.py"
spec = importlib.util.spec_from_file_location("policy_sim", PATH)
sim = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = sim   # dataclasses looks the module up by name
spec.loader.exec_module(sim)


def draws(n=5, seed=0):
    rng = np.random.default_rng(seed)
    return np.column_stack([rng.random(n), rng.standard_normal((n, 2))])


@pytest.mark.parametrize("scenario", sim.SCENARIOS, ids=lambda s: s.name)
@pytest.mark.parametrize("policy", sim.POLICIES)
def test_same_practice_count_and_no_practice_after_the_quiz(scenario, policy):
    for n in (3, 5, 8):
        times, _ = sim.run(policy, scenario.make(sim.Traits()), draws(n))
        assert len(times) == n
        assert all(b > a for a, b in zip(times, times[1:]))
        assert times[0] >= 0 and times[-1] <= sim.WINDOW + n * sim.GAP


def test_fixed_schedules():
    assert sim.fixed_times("cram", 3)[0] == sim.WINDOW
    assert sim.fixed_times("even", 5) == [0.0, 3.5, 7.0, 10.5, 14.0]
    assert sim.fixed_times("expanding", 5) == pytest.approx(
        [0, 14 / 15, 14 * 3 / 15, 14 * 7 / 15, 14])


def test_scheduler_reacts_to_answers_only():
    learner = sim.SCENARIOS[1].make
    right, wrong = draws(), draws()
    right[:, 0], wrong[:, 0] = 0.0, 1.0
    a, _ = sim.run("scheduler", learner(sim.Traits()), right)
    b, _ = sim.run("scheduler", learner(sim.Traits()), wrong)
    assert b[1] < a[1]


@pytest.mark.parametrize("scenario", sim.SCENARIOS[1:3], ids=lambda s: s.name)
def test_stress_learners_do_not_follow_a_half_life_curve(scenario):
    learner = scenario.make(sim.Traits())
    for t in (0.0, 1.0, 3.0):
        learner.practice(t, 1.0)
    p = [learner.p(3.0 + d) for d in (1.0, 10.0, 19.0)]
    assert 0 <= p[2] < p[1] < p[0] <= 1
    # An exponential curve loses the same share over equal stretches of time.
    assert p[1] / p[0] != pytest.approx(p[2] / p[1], rel=0.01)


def test_results_are_repeatable_and_labelled():
    scenario = sim.SCENARIOS[4]
    a = sim.simulate(scenario, students=5)
    b = sim.simulate(scenario, students=5)
    for policy in sim.POLICIES:
        assert np.array_equal(a["quiz"][policy], b["quiz"][policy])
        assert ((a["quiz"][policy] >= 0) & (a["quiz"][policy] <= 1)).all()
    assert "SIMULATION" in sim.LABEL
    assert "Scheduler minus best baseline" in sim.table({scenario.name: a}, 7)


def test_reserve_is_the_scheduler_with_its_last_practice_on_quiz_day():
    make = sim.SCENARIOS[1].make
    plain, _ = sim.run("scheduler", make(sim.Traits()), draws())
    held, _ = sim.run("reserve", make(sim.Traits()), draws())
    assert held[:-1] == plain[:-1]
    assert plain[-1] < sim.WINDOW == held[-1]

from dataclasses import replace

import numpy as np
import pytest

from stillknows.model import (
    EVENING, SPACED_FOUR, SPACED_GAPS, Attempt, Params, SkillState,
    brain_half_life, fit, log_loss, maya_dev, next_review_t, predict, recall,
    run_schedule, simulate_logs, update,
)


def att(t=0.0, correct=1.0, confidence=0.8, response_s=10.0, assisted=False, skill="a"):
    return Attempt(skill, "q", t, correct, confidence, 0.5, response_s, assisted)


BASE = SkillState("a", 2.0, 0.0, 1, 1.0, ["m1"])


def test_recall_curve():
    assert recall(BASE, 0.0) == 1.0
    assert recall(BASE, 2.0) == pytest.approx(0.5)
    assert recall(BASE, -5.0) == 1.0


@pytest.mark.parametrize("start", [None, BASE])
def test_weaker_successes_count_less(start):
    best = update(start, att(t=1.0, confidence=1.0)).half_life_days
    for weaker in (
        att(t=1.0, confidence=0.2),
        att(t=1.0, confidence=1.0, response_s=120.0),
        att(t=1.0, confidence=1.0, assisted=True),
        att(t=1.0, confidence=1.0, correct=0.5),
    ):
        assert update(start, weaker).half_life_days < best


def test_harder_success_raises_half_life_more():
    gains = [update(BASE, att(t=t)).half_life_days for t in (0.01, 1.0, 4.0)]
    assert BASE.half_life_days < gains[0] < gains[1] < gains[2]


@pytest.mark.parametrize("start", [None, BASE])
def test_confident_wrong_is_rechecked_earlier(start):
    sure = update(start, att(t=1.0, correct=0.0, confidence=1.0))
    unsure = update(start, att(t=1.0, correct=0.0, confidence=0.2))
    assert next_review_t(sure) < next_review_t(unsure)


def test_update_is_pure_and_counts():
    new = update(BASE, att(t=1.0, correct=0.0))
    assert BASE == SkillState("a", 2.0, 0.0, 1, 1.0, ["m1"])
    assert new.half_life_days < BASE.half_life_days
    assert (new.n_attempts, new.n_correct, new.last_t_days) == (2, 1.0, 1.0)
    new.misconceptions.append("m2")
    assert BASE.misconceptions == ["m1"]


def test_update_rejects_other_skill():
    with pytest.raises(ValueError):
        update(BASE, att(skill="b"))


def test_schedule_hits_target():
    t = next_review_t(BASE)
    assert recall(BASE, t) == pytest.approx(0.7)
    nudged = next_review_t(BASE, half_life=4.0)
    assert nudged == pytest.approx(2 * t)


def test_brain_nudge():
    states = {"a": BASE, "b": SkillState("b", 1.0, 0.0, 4)}
    K = [[0.0, 0.5], [0.5, 0.0]]
    ids = ["a", "b"]
    assert brain_half_life(BASE, states, K, ids, 0.0, Params()) == 2.0
    on = Params(gamma=0.1, practice_tau_days=7.0)
    assert brain_half_life(BASE, states, K, ids, 0.0, on) == pytest.approx(2.0 * 2 ** 0.2)
    assert brain_half_life(BASE, states, K, ids, 7.0, on) == pytest.approx(2.0 * 2 ** 0.1)
    assert brain_half_life(BASE, {"a": BASE}, K, ids, 0.0, on) == pytest.approx(2.0)


def test_spacing_beats_cramming():
    evening = run_schedule(EVENING).half_life_days
    assert evening < run_schedule(SPACED_FOUR).half_life_days < run_schedule(SPACED_GAPS).half_life_days
    assert 1.0 < evening < 2.0
    assert 14.0 < run_schedule(SPACED_GAPS).half_life_days < 30.0
    sim = maya_dev()
    assert sim["maya"].n_answers == sim["dev"].n_answers
    assert sim["maya"].recall_later < 0.1 < 0.6 < sim["dev"].recall_later
    assert "SIMULATION" in sim["dev"].label


def test_predict_skips_first_attempts():
    log = [att(0.0), att(1.0), att(2.0, skill="b")]
    p, y = predict([log])
    assert p.shape == y.shape == (1,)
    with pytest.raises(ValueError):
        log_loss([[att(0.0)]])


def test_fit_recovers_on_simulated_logs():
    truth = Params(growth_spaced=8.0, h_first_right=3.0)
    rng = np.random.default_rng(0)
    train = simulate_logs(40, rng, truth)
    test = simulate_logs(20, rng, truth)
    result = fit(train)
    assert result.log_loss < result.start_log_loss
    assert log_loss(test, result.params) < log_loss(test, Params())
    assert result.params.gamma == 0.0


def test_fit_gamma_with_relatedness():
    rng = np.random.default_rng(1)
    logs = simulate_logs(5, rng, n_skills=2)
    K, ids = np.array([[0.0, 1.0], [1.0, 0.0]]), ["s0", "s1"]
    result = fit(logs, names=("gamma",), K=K, skill_ids=ids)
    assert 0.0 <= result.params.gamma <= 1.0
    assert result.log_loss <= result.start_log_loss
    with pytest.raises(ValueError):
        fit(logs, names=("gamma",))

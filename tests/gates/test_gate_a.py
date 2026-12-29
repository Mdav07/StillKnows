"""Gate A harness tests. ALL DATA HERE ARE SYNTHETIC; nothing is from students."""
import json
from dataclasses import replace

import numpy as np
import pytest

from stillknows.contracts import Attempt
from stillknows.gates import replay
from stillknows.gates.__main__ import main
from stillknows.gates.data import (make_logs, read_assistments2012, read_ednet_kt1,
                                   read_generic)
from stillknows.gates.evaluate import (Wiring, auc, run_gate_a, split_students)
from stillknows.model import Params, brain_half_life, predict, recall, update

LABEL = "SYNTHETIC test data"
N_SKILLS = 8
SKILLS = [f"k{i}" for i in range(N_SKILLS)]


def planted_K():
    """Skills 0-1, 2-3, ... help each other."""
    K = np.full((N_SKILLS, N_SKILLS), 0.05)
    for i in range(0, N_SKILLS, 2):
        K[i, i + 1] = K[i + 1, i] = 1.0
    np.fill_diagonal(K, 0)
    return K


def shuffled(K):
    """Fixture scramble: relabel the skills."""
    def draw(rng):
        p = rng.permutation(len(K))
        return K[np.ix_(p, p)]
    return draw


def wiring(K=None):
    K = planted_K() if K is None else K
    return Wiring(SKILLS, K, shuffled(K), "SYNTHETIC fixture")


# Generator settings. Half-lives change slowly and stay near the gaps between
# practices, so recall is spread between 0 and 1 and outcomes carry information.
GENERATOR = Params(h_first_right=8.0, h_first_wrong=4.0, growth_massed=0.02,
                   growth_spaced=0.3, fail_factor=0.8, confident_wrong_penalty=0.2,
                   h_min=3.0)
# The harness does not fit these two, so it is told them; the rest it must fit.
UNFITTED = Params(h_min=GENERATOR.h_min,
                  confident_wrong_penalty=GENERATOR.confident_wrong_penalty)


def synthetic(gamma, n_students=150, n_attempts=60, seed=1):
    """Outcomes drawn from stillknows.model itself, with a planted gamma."""
    rng = np.random.default_rng(seed)
    params = replace(GENERATOR, gamma=gamma)
    K = planted_K()
    rows = []
    for s in range(n_students):
        states, t = {}, 0.0
        for n in range(n_attempts):
            t += float(rng.choice([0.1, 0.5, 1.0, 2.0]))
            skill = SKILLS[rng.integers(N_SKILLS)]
            state = states.get(skill)
            p = 0.5
            if state is not None:
                h = brain_half_life(state, states, K, SKILLS, t, params)
                p = recall(replace(state, half_life_days=h), t)
            y = float(rng.random() < p)
            states[skill] = update(state, Attempt(skill, "q", t, y, 0.5, 0.5, 15.0), params)
            rows.append((f"s{s}", skill, y, t, 15.0))
    return make_logs(*zip(*rows), meta={"format": "synthetic"})


def run(logs, w, **kw):
    kw.setdefault("n_scrambles", 40)
    kw.setdefault("params", UNFITTED)
    return run_gate_a(logs, w, data_label=LABEL, **kw)


def attempts_by_student(logs):
    out = [[] for _ in logs.student_ids]
    for n in range(len(logs)):
        out[logs.student[n]].append(Attempt(
            logs.skill_ids[logs.skill[n]], "q", logs.t_days[n], logs.correct[n],
            replay.CONFIDENCE, 0.5, logs.response_s[n]))
    return out


@pytest.mark.parametrize("gamma", [0.0, 0.05, 1.0])
def test_vectorized_replay_matches_model(gamma):
    rng = np.random.default_rng(3)
    n = 1500
    skills = SKILLS[:6] + ["untagged"]
    logs = make_logs(
        rng.integers(12, size=n).astype(str), rng.choice(skills, size=n),
        rng.choice([0.0, 0.4, 1.0], size=n),
        rng.choice([0.0, 0.001, 0.5, 2.0, 40.0], size=n).cumsum() % 300,  # has ties
        rng.lognormal(3, 1, size=n))
    wired = [s for s in logs.skill_ids if s != "untagged"]
    K = rng.random((len(wired), len(wired)))
    K = (K + K.T) / 2
    np.fill_diagonal(K, 0)
    params = Params(gamma=gamma, h_max=30.0, growth_spaced=8.0)  # exercises the cap

    seq = replay.sequences(logs)
    mask = replay.scored_rows(logs, seq)
    h, d = replay.replay_states(logs, seq, params)
    index = np.array([wired.index(s) if s in wired else -1 for s in logs.skill_ids])
    practice = replay.recent_practice(logs, mask, index, len(wired), params.practice_tau_days)
    fast = replay.forecast(h[mask], d[mask], replay.nudge(practice, K), gamma, params.h_max)

    slow, observed = predict(attempts_by_student(logs), params, K, wired)
    assert np.array_equal(observed, logs.correct[mask])
    np.testing.assert_allclose(fast, slow, rtol=1e-9, atol=1e-12)


def test_split_is_by_student():
    test = split_students(50, 0.2, seed=0)
    assert test.sum() == 10
    assert np.array_equal(test, split_students(50, 0.2, seed=0))


def test_test_students_do_not_affect_fitting():
    logs = synthetic(0.1, n_students=40)
    a = run(logs, wiring(), n_scrambles=3)
    flipped = logs.correct.copy()
    held_out = split_students(40, 0.2, 0)[logs.student]
    flipped[held_out] = 1 - flipped[held_out]
    b = run(replace(logs, correct=flipped), wiring(), n_scrambles=3)
    assert a["params"] == b["params"]
    assert a["baseline_weights"] == b["baseline_weights"]
    assert a["decision"]["wiring"]["gamma_real"] == b["decision"]["wiring"]["gamma_real"]


@pytest.mark.parametrize("seed", [1, 2])
def test_detects_planted_effect(seed):
    report = run(synthetic(gamma=0.3, seed=seed), wiring())
    verdict = report["decision"]["wiring"]
    assert verdict["status"].startswith("keep")
    assert verdict["beats_no_wiring"] and verdict["share_of_scrambles_beaten"] >= 0.95
    assert verdict["gamma_real"] > 0.03
    assert report["deviations_from_rule"]  # 40 scrambles, not 1,000


@pytest.mark.parametrize("seed", [1, 2])
def test_rejects_wiring_when_there_is_no_effect(seed):
    report = run(synthetic(gamma=0.0, seed=seed), wiring())
    assert report["testability"]["testable"]
    assert report["decision"]["wiring"]["status"].startswith("drop")
    assert report["decision"]["learner_model"]["keep"]  # the data do forget


def test_rejects_wrong_wiring():
    """The effect exists, but the wiring offered as real is unrelated to it."""
    order = [0, 2, 4, 6, 1, 3, 5, 7]
    report = run(synthetic(gamma=0.3), wiring(planted_K()[np.ix_(order, order)]))
    assert report["decision"]["wiring"]["status"].startswith("drop")


def test_rejects_learner_model_when_forgetting_is_absent():
    """Outcomes depend only on skill difficulty, which only the baseline knows."""
    rng = np.random.default_rng(5)
    n = 4000
    skill = rng.integers(N_SKILLS, size=n)
    p = np.linspace(0.1, 0.9, N_SKILLS)[skill]
    logs = make_logs(rng.integers(80, size=n).astype(str), np.array(SKILLS)[skill],
                     (rng.random(n) < p).astype(float), rng.random(n) * 60, np.full(n, 10.0))
    assert not run(logs, None)["decision"]["learner_model"]["keep"]


def test_untestable_when_scrambles_look_like_real():
    K = planted_K()
    same = Wiring(SKILLS, K, lambda rng: K + rng.normal(0, 1e-3, K.shape), "SYNTHETIC")
    report = run(synthetic(0.1, n_students=30), same, n_scrambles=5)
    assert report["decision"]["wiring"]["status"] == "untestable"
    assert "learner_real_wiring" not in report["models"]


def test_flat_relatedness_is_untestable():
    report = run(synthetic(0.1, n_students=30),
                 wiring(1 - np.eye(N_SKILLS)), n_scrambles=3)
    assert report["decision"]["wiring"]["status"] == "untestable"


def test_auc():
    y = np.array([0.0, 0.0, 1.0, 1.0])
    assert auc(np.array([0.1, 0.2, 0.3, 0.4]), y) == 1.0
    assert auc(np.full(4, 0.5), y) == 0.5


def test_generic_reader_and_cli_with_real_connectome(tmp_path):
    from stillknows.brain import load_connectome

    _, regions = load_connectome(82)
    processes = [{"id": f"p{i}", "regions": regions[i * 8:i * 8 + 4]} for i in range(10)]
    skills = [{"id": s, "name": s, "processes": [f"p{i}"]} for i, s in enumerate(SKILLS)]
    (tmp_path / "p.json").write_text(json.dumps(processes))
    (tmp_path / "s.json").write_text(json.dumps(skills))
    logs = synthetic(0.0, n_students=20, n_attempts=30)
    with open(tmp_path / "log.csv", "w") as f:
        f.write("student,skill,correct,timestamp,response_time\n")
        for n in range(len(logs)):
            f.write(f"{logs.student_ids[logs.student[n]]},{logs.skill_ids[logs.skill[n]]},"
                    f"{logs.correct[n]},{logs.t_days[n] * 86400},{logs.response_s[n]}\n")
    again = read_generic(tmp_path / "log.csv")
    np.testing.assert_allclose(again.t_days, logs.t_days)
    assert np.array_equal(again.correct, logs.correct)

    report = main(["--format", "generic", "--data", str(tmp_path / "log.csv"),
                   "--data-label", LABEL, "--skills", str(tmp_path / "s.json"),
                   "--processes", str(tmp_path / "p.json"),
                   "--out", str(tmp_path / "out"), "--scrambles", "3"])
    assert report["testability"] is not None
    saved = json.loads((tmp_path / "out" / "gate_a.json").read_text())
    assert saved["data_label"] == LABEL
    assert "SYNTHETIC" in (tmp_path / "out" / "gate_a.md").read_text()


def test_assistments_reader(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text(
        "problem_log_id,skill,user_id,start_time,original,correct,ms_first_response,skill_id\n"
        "1,Area,7,2012-09-02 10:00:00.500,1,1,5000,10\n"
        "2,Area,7,2012-09-01 10:00:00,1,0,8000,10\n"
        "3,Area,7,2012-09-01 10:01:00,0,1,100,10\n"
        "4,,7,2012-09-01 10:02:00,1,1,100,\n")
    logs = read_assistments2012(path)
    assert len(logs) == 2 and logs.skill_ids == ["10"]
    assert list(logs.correct) == [0.0, 1.0] and list(logs.response_s) == [8.0, 5.0]
    assert logs.t_days[1] - logs.t_days[0] == pytest.approx(1.0, abs=1e-4)
    assert sum(logs.meta["dropped_rows"].values()) == 2


def test_ednet_reader(tmp_path):
    (tmp_path / "questions.csv").write_text(
        "question_id,bundle_id,explanation_id,correct_answer,part,tags,deployed_at\n"
        "q1,b1,e1,a,1,5;2,0\nq2,b2,e2,c,1,-1,0\n")
    kt1 = tmp_path / "KT1"
    kt1.mkdir()
    (kt1 / "u1.csv").write_text(
        "timestamp,solving_id,question_id,user_answer,elapsed_time\n"
        "86400000,1,q1,a,3000\n172800000,2,q1,b,4000\n172800001,3,q2,c,1000\n")
    logs = read_ednet_kt1(kt1, tmp_path / "questions.csv")
    assert logs.student_ids == ["u1"] and logs.skill_ids == ["5"]
    assert list(logs.correct) == [1.0, 0.0] and list(logs.t_days) == [1.0, 2.0]
    assert list(logs.response_s) == [3.0, 4.0]

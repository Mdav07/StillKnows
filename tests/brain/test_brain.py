import json

import numpy as np
import pytest

from stillknows.brain import (diffusion_kernel, load_connectome, load_fc, load_lengths,
                              normalized_laplacian, relatedness, scramble)
from stillknows.brain.build import build
from stillknows.brain.core import length_bins

IDS = ["a", "b", "c", "d", "e"]
PATH = np.diag(np.ones(4), 1) + np.diag(np.ones(4), -1)  # chain a-b-c-d-e
PROCS = {"p": ["a"], "q": ["b"], "r": ["e"]}


def test_laplacian_and_kernel():
    W = PATH.copy()
    L = normalized_laplacian(W)
    assert np.allclose(L, L.T) and np.linalg.eigvalsh(L).min() > -1e-12
    G = diffusion_kernel(W, alpha=0.5, beta=2.0)
    assert np.allclose((0.5 * np.eye(5) + 2.0 * L) @ G, np.eye(5))
    assert (G > 0).all()


def test_kernel_is_steady_state_of_the_ode():
    u = np.array([1.0, 0, 0, 0, 0])
    L = normalized_laplacian(PATH)
    x = np.zeros(5)
    for _ in range(4000):
        x += 0.01 * (-x - L @ x + u)
    assert np.allclose(x, diffusion_kernel(PATH, 1, 1) @ u, atol=1e-6)


def test_isolated_region():
    W = np.zeros((3, 3))
    W[0, 1] = W[1, 0] = 1
    assert np.allclose(diffusion_kernel(W)[2], [0, 0, 1])


def test_relatedness_properties():
    skills = ["near0", "near1", "far", "same0", "none"]
    uses = {"near0": ["p"], "near1": ["q"], "far": ["r"], "same0": ["p"], "none": []}
    K = relatedness(skills, uses, PROCS, PATH, IDS, shared="include")
    assert np.allclose(K, K.T) and np.all(np.diag(K) == 0)
    assert K.min() >= 0 and K.max() <= 1
    assert K[0, 1] > K[0, 2] > 0
    assert K[0, 3] == pytest.approx(1.0)
    assert not K[4].any()


def test_relatedness_excluding_shared_regions():
    procs = {"ab": ["a", "b"], "ac": ["a", "c"], "ae": ["a", "e"], "a": ["a"]}
    skills = list(procs)
    K = relatedness(skills, {s: [s] for s in skills}, procs, PATH, IDS)
    assert np.allclose(K, K.T) and np.all(np.diag(K) == 0)
    assert K.min() >= 0 and K.max() <= 1
    G = diffusion_kernel(PATH)
    assert K[0, 1] == pytest.approx(G[1, 2] / np.sqrt(G[1, 1] * G[2, 2]))  # b with c only
    assert K[0, 1] > K[0, 2]  # b is nearer c than e
    assert not K[3].any()  # nothing of its own to compare


def test_relatedness_bad_mode():
    with pytest.raises(ValueError, match="shared"):
        relatedness(["s"], {"s": []}, {}, PATH, IDS, shared="x")


def test_relatedness_unknown_region():
    with pytest.raises(ValueError, match="unknown region"):
        relatedness(["s"], {"s": ["p"]}, {"p": ["zz"]}, PATH, IDS)


@pytest.mark.parametrize("use_lengths", [False, True])
def test_scramble_preserves_degree_and_weights(use_lengths):
    W, ids = load_connectome(82)
    lengths = load_lengths(ids) if use_lengths else None
    before = W.copy()
    S = scramble(W, np.random.default_rng(1), lengths)
    assert np.array_equal(W, before)
    assert np.allclose(S, S.T) and np.all(np.diag(S) == 0)
    assert np.array_equal((S != 0).sum(0), (W != 0).sum(0))
    iu = np.triu_indices(82, 1)
    assert np.allclose(np.sort(S[iu]), np.sort(W[iu]))
    assert not np.array_equal(S != 0, W != 0)
    if use_lengths:
        bins = length_bins(lengths)[iu]
        for b in np.unique(bins):  # same weights, hence same link count, in every bin
            assert np.allclose(np.sort(S[iu][bins == b]), np.sort(W[iu][bins == b]))


def test_scramble_reproducible():
    W, _ = load_connectome(68)
    assert np.array_equal(scramble(W, np.random.default_rng(3)),
                          scramble(W, np.random.default_rng(3)))


@pytest.mark.parametrize("n,edges", [(68, 697), (82, 1190)])
def test_data(n, edges):
    W, ids = load_connectome(n)
    F, fc_ids = load_fc(n)
    assert ids == fc_ids and len(set(ids)) == n and W.shape == F.shape == (n, n)
    assert np.allclose(W, W.T) and np.allclose(F, F.T)
    assert np.count_nonzero(np.triu(W, 1)) == edges
    D = load_lengths(ids)
    assert D.shape == (n, n) and np.all(D[~np.eye(n, dtype=bool)] > 0)


def test_data_region_order():
    _, ids = load_connectome(82)
    assert ids[0] == "L_bankssts" and ids[67] == "R_insula"
    assert ids[68:75] == ["Laccumb", "Lamyg", "Lcaud", "Lhippo", "Lpal", "Lput", "Lthal"]
    assert ids[:68] == load_connectome(68)[1]


def test_bad_size():
    with pytest.raises(ValueError):
        load_connectome(100)


def _content(tmp_path, skills):
    (tmp_path / "processes.json").write_text(json.dumps([
        {"id": "retrieval", "name": "r", "regions": ["Lhippo", "L_precuneus"], "evidence": []},
        {"id": "motor", "name": "m", "regions": ["L_precentral"], "evidence": []},
    ]))
    (tmp_path / "skills.json").write_text(json.dumps(skills))


def test_build(tmp_path):
    _content(tmp_path, [{"id": "s1", "name": "1", "processes": ["retrieval"]},
                        {"id": "s2", "name": "2", "processes": ["motor"]}])
    out = tmp_path / "out" / "relatedness.json"
    build(tmp_path, out)
    r = json.loads(out.read_text())
    assert r["skill_ids"] == ["s1", "s2"]
    assert r["matrix"][0][0] == 0 and 0 < r["matrix"][0][1] < 1
    assert r["matrix"][0][1] == r["matrix"][1][0]
    assert r["meta"]["n_processes_used"] == 2


def test_build_unknown_process(tmp_path):
    _content(tmp_path, [{"id": "s1", "name": "1", "processes": ["nope"]}])
    with pytest.raises(ValueError, match="unknown process"):
        build(tmp_path, tmp_path / "x.json")

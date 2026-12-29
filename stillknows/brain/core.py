"""Pure numerical functions (no I/O). See docs/CONTRACTS.md."""
from __future__ import annotations

import numpy as np

# Equal leak and spread rates. Chosen as the neutral default before the wiring
# check was run; not fitted. Only beta/alpha affects rank-based results.
ALPHA = 1.0
BETA = 1.0
LENGTH_BINS = 10       # quantile bins of region-pair distance for length matching
SWAPS_PER_EDGE = 10    # accepted double-edge swaps per connection


def normalized_laplacian(W: np.ndarray) -> np.ndarray:
    """L = I - D^-1/2 W D^-1/2. Isolated regions get a zero row and column."""
    W = np.asarray(W, dtype=float)
    d = W.sum(axis=1)
    s = np.zeros_like(d)
    s[d > 0] = 1.0 / np.sqrt(d[d > 0])
    return np.diag((d > 0).astype(float)) - s[:, None] * W * s[None, :]


def diffusion_kernel(W: np.ndarray, alpha: float = ALPHA, beta: float = BETA) -> np.ndarray:
    """Steady state of dx/dt = -alpha x - beta L x + u, i.e. (alpha I + beta L)^-1.

    Entry [i, j] is the activity reaching region i from constant unit input at j.
    """
    if alpha <= 0 or beta < 0:
        raise ValueError("need alpha > 0 and beta >= 0")
    L = normalized_laplacian(W)
    G = np.linalg.inv(alpha * np.eye(len(L)) + beta * L)
    return (G + G.T) / 2


def relatedness(skill_ids, skill_processes: dict, process_regions: dict, W,
                region_ids, alpha: float = ALPHA, beta: float = BETA,
                shared: str = "exclude") -> np.ndarray:
    """Skill-by-skill relatedness in 0..1, diagonal 0.

    With G the diffusion kernel and C_ab = G_ab / sqrt(G_aa G_bb):

    shared="exclude" (default): K_ij is the mean C_ab over a in regions of i that
    j does not use and b in regions of j that i does not use. It measures only
    coupling that has to travel along the wiring. It is 0 when either set is
    empty, for example for two skills with identical regions.

    shared="include": each skill is a unit input p spread over all its regions and
    K_ij = p_i' G p_j / sqrt(p_i' G p_i * p_j' G p_j). Shared regions dominate
    this score when skills use many regions, so it hardly depends on the wiring
    (see data/brain/relatedness_check.json). Kept for comparison.
    """
    if shared not in ("exclude", "include"):
        raise ValueError("shared must be 'exclude' or 'include'")
    index = {r: k for k, r in enumerate(region_ids)}
    M = np.zeros((len(region_ids), len(skill_ids)), dtype=bool)  # region x skill
    for col, skill in enumerate(skill_ids):
        regions = set()
        for proc in skill_processes[skill]:
            regions.update(process_regions[proc])
        unknown = sorted(regions - index.keys())
        if unknown:
            raise ValueError(f"skill {skill!r}: unknown region ids {unknown}")
        M[[index[r] for r in regions], col] = True
    G = diffusion_kernel(W, alpha, beta)

    if shared == "exclude":
        d = np.sqrt(np.diag(G))
        C = G / np.outer(d, d)
        K = np.zeros((len(skill_ids), len(skill_ids)))
        for i in range(len(skill_ids)):
            for j in range(i + 1, len(skill_ids)):
                a, b = M[:, i] & ~M[:, j], M[:, j] & ~M[:, i]
                if a.any() and b.any():
                    K[i, j] = K[j, i] = C[np.ix_(a, b)].mean()
        return np.clip(K, 0.0, 1.0)

    count = M.sum(axis=0)
    P = M / np.where(count > 0, count, 1)
    Q = P.T @ G @ P
    norm = np.sqrt(np.diag(Q))
    inv = np.zeros_like(norm)
    inv[norm > 0] = 1.0 / norm[norm > 0]
    K = np.clip(inv[:, None] * Q * inv[None, :], 0.0, 1.0)
    K = (K + K.T) / 2
    np.fill_diagonal(K, 0.0)
    return K


def length_bins(lengths: np.ndarray, n_bins: int = LENGTH_BINS) -> np.ndarray:
    """Quantile bin of every region pair's length."""
    lengths = np.asarray(lengths, dtype=float)
    pairs = lengths[np.triu_indices_from(lengths, 1)]
    edges = np.quantile(pairs, np.linspace(0, 1, n_bins + 1)[1:-1])
    return np.searchsorted(edges, lengths, side="right")


def scramble(W: np.ndarray, rng: np.random.Generator, lengths: np.ndarray | None = None,
             swaps_per_edge: int = SWAPS_PER_EDGE, n_bins: int = LENGTH_BINS) -> np.ndarray:
    """Rewire a symmetric weighted graph by double-edge swaps.

    a-b, c-d become a-d, c-b, with no self-links or duplicates. Every region
    keeps its number of links, and the multiset of weights is unchanged (region
    strength is not preserved). With `lengths`, a swap is accepted only if each
    weight stays in its length quantile bin.
    """
    W = np.asarray(W, dtype=float)
    n = len(W)
    iu, ju = np.nonzero(np.triu(W, 1))
    edges = list(zip(iu.tolist(), ju.tolist()))
    weights = W[iu, ju].tolist()
    m = len(edges)
    if m < 2:
        return W.copy()
    adj = (W != 0).tolist()
    bins = None if lengths is None else length_bins(lengths, n_bins).tolist()

    target = swaps_per_edge * m
    done = tries = 0
    max_tries = target * 200
    while done < target and tries < max_tries:
        size = 4096
        first = rng.integers(m, size=size).tolist()
        second = rng.integers(m, size=size).tolist()
        flips = rng.integers(2, size=size).tolist()
        for e1, e2, flip in zip(first, second, flips):
            tries += 1
            a, b = edges[e1]
            c, d = edges[e2]
            if flip:
                c, d = d, c
            if a == c or a == d or b == c or b == d or adj[a][d] or adj[c][b]:
                continue
            w1, w2 = weights[e1], weights[e2]
            if bins is not None:
                old1, old2, new1, new2 = bins[a][b], bins[c][d], bins[a][d], bins[c][b]
                if new1 != old1 or new2 != old2:
                    if new1 != old2 or new2 != old1:
                        continue
                    w1, w2 = w2, w1
            adj[a][b] = adj[b][a] = adj[c][d] = adj[d][c] = False
            adj[a][d] = adj[d][a] = adj[c][b] = adj[b][c] = True
            edges[e1], edges[e2] = (a, d), (c, b)
            weights[e1], weights[e2] = w1, w2
            done += 1
            if done >= target:
                break

    out = np.zeros((n, n))
    for (a, b), w in zip(edges, weights):
        out[a, b] = out[b, a] = w
    return out

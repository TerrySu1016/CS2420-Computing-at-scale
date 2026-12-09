import numpy as np
import pytest
import torch
from ccpack.lc import combined_pairs, lc_shapes, lc_ls, packed_lc_forward
from ccpack.moderate import partial_pairs
from ccpack.torch_methods import row_ls


def problem(m=10, n=16, N=600, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(N, n, generator=g, dtype=torch.float64) @ torch.randn(n, n, generator=g, dtype=torch.float64)
    h = x.T @ x / N
    w = torch.randn(m, n, generator=g, dtype=torch.float64)
    pairs = torch.randperm(n, generator=g).reshape(-1, 2).tolist()
    return w, h, x, pairs


def brute(w, h, pairs, da, db, eta=.01):
    a_ = h.clone(); a_.diagonal().add_(eta * h.diagonal().mean())
    n = w.shape[1]; out = []
    for r in range(w.shape[0]):
        c = torch.zeros(n, len(pairs), dtype=torch.float64)
        c[pairs[:, 0], torch.arange(len(pairs))] = db[r]
        c[pairs[:, 1], torch.arange(len(pairs))] -= da[r]
        k = torch.zeros(n + len(pairs), n + len(pairs), dtype=torch.float64)
        k[:n, :n] = 2 * a_; k[:n, n:] = c; k[n:, :n] = c.T
        rhs = torch.cat([2 * a_ @ w[r], torch.zeros(len(pairs), dtype=torch.float64)])
        out.append(torch.linalg.solve(k, rhs)[:n])
    return torch.stack(out)


@pytest.mark.parametrize('count', [8, 10, 12, 14])
def test_select_shapes_reproduce_row_ls(count):
    w, h, _, pairs = problem()
    score = w.abs() * h.diagonal().sqrt()[None]
    groups, keep = partial_pairs(score, pairs, count)
    cp = combined_pairs(groups)
    wins_a = keep[:, cp[:, 0]]
    da, db = wins_a.double(), (~wins_a).double()
    ours = lc_ls(w, h, cp, da, db)
    ref = row_ls(w, h, keep).double()
    torch.testing.assert_close(ours, ref, rtol=2e-4, atol=2e-5)
    assert torch.all(ours[~keep] == 0)


@pytest.mark.parametrize('count', [8, 12])
def test_lc_matches_kkt_and_packed_execution(count):
    w, h, x, pairs = problem(seed=3)
    score = w.abs() * h.diagonal().sqrt()[None]
    groups, _ = partial_pairs(score, pairs, count)
    cp = combined_pairs(groups)
    da, db, choice = lc_shapes(w, h, cp)
    assert (choice >= 2).any(), 'test should exercise mixed streams'
    ours = lc_ls(w, h, cp, da, db)
    torch.testing.assert_close(ours, brute(w, h, cp, da, db), rtol=1e-7, atol=1e-8)
    torch.testing.assert_close(packed_lc_forward(ours, cp, da, db, x[:20]), x[:20] @ ours.T, rtol=1e-9, atol=1e-9)
    # exactly one MAC per pair: the two entries of a pair are proportional with the chosen shape
    a, b = cp[:, 0], cp[:, 1]
    torch.testing.assert_close(ours[:, a] * db, ours[:, b] * da, rtol=0, atol=1e-12)


def test_dead_inputs_only_select():
    w, h, _, pairs = problem(seed=5)
    h[0, :] = 0; h[:, 0] = 0
    cp = torch.as_tensor(pairs, dtype=torch.long)
    _, _, choice = lc_shapes(w, h, cp)
    j = int((cp == 0).any(1).nonzero()[0])
    assert torch.all(choice[:, j] <= 1)


def test_lc_lowers_calibration_error_on_correlated_inputs():
    w, h, _, pairs = problem(m=64, n=32, seed=7)
    score = w.abs() * h.diagonal().sqrt()[None]
    groups, keep = partial_pairs(score, pairs, 20)
    cp = combined_pairs(groups)
    err = lambda u: float(torch.einsum('ri,ij,rj->', u - w, h, u - w))
    cc = row_ls(w, h, keep).double()
    da, db, _ = lc_shapes(w, h, cp)
    assert err(lc_ls(w, h, cp, da, db)) < err(cc)

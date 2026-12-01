import math
import pytest
import torch
from ccpack.lc import lc_shapes, lc_ls, packed_lc_forward, _proxy
from ccpack.moderate import partial_pairs
from ccpack.lc import combined_pairs


def problem(m=48, n=24, N=800, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(N, n, generator=g, dtype=torch.float64) @ torch.randn(n, n, generator=g, dtype=torch.float64)
    h = x.T @ x / N
    w = torch.randn(m, n, generator=g, dtype=torch.float64)
    pairs = torch.randperm(n, generator=g).reshape(-1, 2)
    return w, h, x, pairs


def test_default_is_41_point_grid():
    w, h, _, pairs = problem()
    explicit = lc_shapes(w, h, pairs, kgrid=torch.logspace(-1, 1, 41, dtype=torch.float64))
    default = lc_shapes(w, h, pairs)
    for u, v in zip(explicit, default):
        assert torch.equal(u, v)


@pytest.mark.parametrize('seed', [0, 1, 2])
def test_refine_and_alternate_never_worse_than_grid(seed):
    w, h, _, pairs = problem(seed=seed)
    infos = {m: lc_shapes(w, h, pairs, method=m, return_info=True)[3] for m in ['grid', 'refine', 'alternate']}
    for m, info in infos.items():
        assert info['proxy_final'] <= info['proxy_grid'] + 1e-9 <= info['proxy_select'] + 1e-9, (m, info)
    assert infos['grid']['proxy_final'] == infos['grid']['proxy_grid']


def test_alternate_recovers_true_slope():
    """Rows lie (noisily) on the lines +/-k*; the alternating fit should find k* closely; the grid is
    limited to its spacing."""
    g = torch.Generator().manual_seed(4)
    k_true = 0.37
    u = torch.randn(400, 1, generator=g, dtype=torch.float64)
    sign = torch.where(torch.rand(400, 1, generator=g) < .5, -1., 1.).double()
    w = torch.cat([u, sign * k_true * u], 1) + 1e-3 * torch.randn(400, 2, generator=g, dtype=torch.float64)
    h = torch.eye(2, dtype=torch.float64)
    pairs = torch.tensor([[0, 1]])
    found = {}
    for method in ['grid', 'alternate', 'refine']:
        _, db, choice = lc_shapes(w, h, pairs, method=method)
        mixed = choice >= 2
        assert mixed.float().mean() > .9
        found[method] = float(db.abs()[mixed].unique().item())
    assert abs(found['alternate'] - k_true) < 1e-3
    assert abs(found['refine'] - k_true) < 2e-3
    assert abs(found['grid'] - k_true) > abs(found['alternate'] - k_true)


@pytest.mark.parametrize('method', ['refine', 'alternate'])
def test_new_methods_produce_valid_packed_layers(method):
    w, h, x, pairs = problem(seed=6)
    score = w.abs() * h.diagonal().sqrt()[None]
    groups, _ = partial_pairs(score, pairs.tolist(), 16)
    cp = combined_pairs(groups)
    da, db, choice = lc_shapes(w, h, cp, method=method)
    out = lc_ls(w, h, cp, da, db)
    torch.testing.assert_close(packed_lc_forward(out, cp, da, db, x[:10]), x[:10] @ out.T, rtol=1e-9, atol=1e-9)
    torch.testing.assert_close(out[:, cp[:, 0]] * db, out[:, cp[:, 1]] * da, rtol=0, atol=1e-12)


def test_bad_method_rejected():
    w, h, _, pairs = problem()
    with pytest.raises(ValueError):
        lc_shapes(w, h, pairs, method='newton')

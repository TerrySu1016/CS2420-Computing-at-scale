import itertools
import numpy as np
import pytest

from ccpack.core import (PackedMatrix, compensate, make_groups, optimize_groups,
                         pack, retained_score, validate_groups)


def test_all_feasible_budgets_and_nondivisible_tiles():
    rng = np.random.default_rng(11)
    for n, alpha in itertools.product(range(1, 18), (1, 2, 4, 8)):
        for count in range((n + alpha - 1) // alpha, n + 1):
            groups = make_groups(n, count, alpha, random=True, seed=19)
            assert len(groups) == count
            validate_groups(groups, n, alpha)
            w = rng.integers(-5, 6, size=(5, n), dtype=np.int64)
            x = rng.integers(-7, 8, size=(n, 3), dtype=np.int64)
            packed, mask = pack(w, groups)
            assert all(np.all(mask[:, g].sum(axis=1) <= 1) for g in groups)
            np.testing.assert_array_equal(packed.dense(), w * mask)
            np.testing.assert_array_equal(packed.matmul(x), (w * mask) @ x)
            np.testing.assert_array_equal(packed.tiled_matmul(x), (w * mask) @ x)


def test_float_execution_serialization_and_empty_groups(tmp_path):
    rng = np.random.default_rng(4)
    w, x = rng.normal(size=(7, 13)), rng.normal(size=(13, 11))
    allowed = rng.random(w.shape) < .35
    allowed[0] = False
    p, mask = pack(w, make_groups(13, 4, 4), allowed=allowed)
    assert np.all(p.selectors[0] == -1)
    p.save(tmp_path / 'packed.npz')
    q = PackedMatrix.load(tmp_path / 'packed.npz')
    np.testing.assert_allclose(q.matmul(x), (w * mask) @ x, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(q.tiled_matmul(x, 3, 2), (w * mask) @ x, rtol=1e-12, atol=1e-12)


def test_invalid_budgets_and_corrupt_selectors():
    for args in [(7, 1, 4), (7, 8, 4), (0, 0, 4), (7, 3, 0)]:
        with pytest.raises(ValueError): make_groups(*args)
    with pytest.raises(ValueError): validate_groups([[0, 1], [1, 2]], 4, 2)
    p, _ = pack(np.ones((3, 4)), [[0, 1], [2, 3]])
    p.selectors[0, 0] = 2
    with pytest.raises(ValueError): p.matmul(np.ones((4, 1)))


@pytest.mark.parametrize('anchor', [False, True])
def test_compensation_against_augmented_design_lstsq(anchor):
    rng = np.random.default_rng(1)
    x, w = rng.normal(size=(9, 40)), rng.normal(size=(5, 9))
    mask = rng.random(w.shape) < .5
    mask[0] = False
    h = x @ x.T / x.shape[1]
    lam = .03 * np.diag(h).mean()
    actual = compensate(w, mask, h, eta=.03, anchor=anchor)
    for r in range(len(w)):
        k = np.flatnonzero(mask[r])
        if not len(k): continue
        a = np.vstack([x[k].T / np.sqrt(x.shape[1]), np.sqrt(lam) * np.eye(len(k))])
        target = np.concatenate([w[r] @ x / np.sqrt(x.shape[1]),
                                 np.sqrt(lam) * w[r, k] if anchor else np.zeros(len(k))])
        expected = np.linalg.lstsq(a, target, rcond=None)[0]
        np.testing.assert_allclose(actual[r, k], expected, rtol=1e-10, atol=1e-10)
    assert not np.any(actual[~mask])


def test_compensation_reconstructs_correlated_deleted_contribution():
    rng = np.random.default_rng(7)
    train = rng.normal(size=(1, 60))
    test = rng.normal(size=(1, 31))
    x, xt = np.vstack([train, 2 * train]), np.vstack([test, 2 * test])
    w = np.array([[3., 4.]])
    mask = np.array([[True, False]])
    result = compensate(w, mask, x @ x.T / 60, eta=0)
    np.testing.assert_allclose(result @ xt, w @ xt, atol=1e-12)
    assert np.linalg.norm(w * mask @ xt - w @ xt) > 1


def test_schur_residual_matches_direct_projection():
    rng = np.random.default_rng(13)
    x, w = rng.normal(size=(8, 60)), rng.normal(size=(1, 8))
    k, d = [0, 2, 5], [1, 3, 4, 6, 7]
    mask = np.zeros(w.shape, bool); mask[:, k] = True
    h = x @ x.T / x.shape[1]
    v = compensate(w, mask, h, eta=0)
    schur = h[np.ix_(d, d)] - h[np.ix_(d, k)] @ np.linalg.solve(h[np.ix_(k, k)], h[np.ix_(k, d)])
    expected = w[0, d] @ schur @ w[0, d]
    np.testing.assert_allclose(np.mean(((w - v) @ x) ** 2), expected, rtol=1e-10)


def test_grouping_improves_proxy_without_changing_capacity():
    rng = np.random.default_rng(10)
    scores = rng.random((19, 24)) ** 2
    initial = make_groups(24, 7, 4)
    result, info = optimize_groups(scores, initial, proposals=200, seed=3)
    assert list(map(len, result)) == list(map(len, initial))
    validate_groups(result, 24, 4)
    assert retained_score(scores, result) >= retained_score(scores, initial)
    assert info['accepted'] > 0


def test_wanda_scale_invariance_and_diagonal_loss():
    rng = np.random.default_rng(5)
    w, x = rng.normal(size=(4, 11)), rng.normal(size=(11, 70))
    d = np.exp(rng.normal(size=11))
    score = w ** 2 * np.mean(x ** 2, axis=1)
    transformed = (w / d) ** 2 * np.mean((d[:, None] * x) ** 2, axis=1)
    np.testing.assert_allclose(score, transformed, atol=1e-12)
    np.testing.assert_allclose((w / d) @ (d[:, None] * x), w @ x, atol=1e-12)

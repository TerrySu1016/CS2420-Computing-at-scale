import pytest
import torch

from ccpack.ordinary_cc import anchored_inverse, deleted_support_ls, partial_pair_mask, selector_reference
from ccpack.torch_methods import row_ls


def test_exact_ls_identity_and_objective():
    torch.manual_seed(813)
    x = torch.randn(80, 24)
    h = x.T @ x / len(x)
    w = torch.randn(7, 24)
    keep, _ = partial_pair_mask(w.abs() * h.diag().sqrt(), 6)
    direct = row_ls(w, h, keep)
    dual = deleted_support_ls(w, anchored_inverse(h), keep, batch_rows=3)
    torch.testing.assert_close(dual, direct, rtol=3e-5, atol=2e-6)
    assert torch.count_nonzero(dual[~keep]) == 0
    metric = h + .01 * h.diag().mean() * torch.eye(24)
    objective = lambda q: ((q-w) @ metric * (q-w)).sum()
    assert objective(dual) <= objective(w * keep)


@pytest.mark.parametrize('removed', [0, 2, 4, 8])
def test_packability_and_matmul(removed):
    torch.manual_seed(42)
    w, x = torch.randn(9, 16), torch.randn(3, 16)
    keep, groups = partial_pair_mask(w.abs(), removed)
    assert len(groups) == 16 - removed
    assert torch.all(keep.sum(1) == 16 - removed)
    assert max(map(len, groups)) <= 2
    output, occupancy = selector_reference(w * keep, keep, groups, x)
    assert occupancy == 1
    torch.testing.assert_close(output, x @ (w * keep).T)


def test_invalid_masks_rejected():
    w = torch.ones(2, 4)
    with pytest.raises(ValueError):
        selector_reference(w, w.bool(), [[0, 1], [2, 3]], w)

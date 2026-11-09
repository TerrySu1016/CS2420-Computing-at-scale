import numpy as np
import torch

from ccpack.core import compensate, pack, validate_groups
from ccpack.torch_methods import channel_ls, fixed_mask_obs, ria_groups, row_ls


def test_shared_support_gpu_formula_against_independent_cpu_oracle():
    rng = np.random.default_rng(22)
    w = rng.normal(size=(5, 12)).astype('float32')
    x = rng.normal(size=(12, 80)).astype('float32')
    h = x @ x.T / 80
    k = [0, 2, 4, 6, 9]
    mask = np.zeros(w.shape, bool); mask[:, k] = True
    result = channel_ls(torch.from_numpy(w), torch.from_numpy(h), k).numpy()
    expected = compensate(w, mask, h, eta=.01)
    np.testing.assert_allclose(result, expected, rtol=1e-5, atol=1e-5)


def test_batched_row_ls_matches_independent_solve_with_different_supports():
    rng = np.random.default_rng(47)
    w = rng.normal(size=(11, 17)).astype('float32')
    x = rng.normal(size=(17, 60)).astype('float32')
    h = x @ x.T / 60
    mask = np.zeros(w.shape, dtype=bool)
    for row in mask: row[rng.choice(17, 7, replace=False)] = True
    actual = row_ls(torch.from_numpy(w), torch.from_numpy(h), torch.from_numpy(mask), batch_rows=3)
    expected = compensate(w, mask, h, eta=.01)
    np.testing.assert_allclose(actual.numpy(), expected, rtol=1e-5, atol=1e-5)
    assert not actual[~torch.from_numpy(mask)].any()


def test_fixed_mask_obs_preserves_support_and_matches_dense_endpoint():
    torch.manual_seed(24)
    w, x = torch.randn(7, 19), torch.randn(19, 80)
    h = x @ x.T / 80
    dense = fixed_mask_obs(w, h, torch.ones_like(w, dtype=torch.bool), blocksize=8)
    torch.testing.assert_close(dense, w, rtol=0, atol=0)
    keep = torch.rand(w.shape) > .6
    result = fixed_mask_obs(w, h, keep, blocksize=8)
    assert torch.isfinite(result).all()
    assert torch.all(result[~keep] == 0)
    exact = compensate(w.numpy(), keep.numpy(), h.numpy(), eta=.01)
    lam = .01 * torch.diag(h).mean().item()
    objective = lambda v: np.mean(np.sum(((v - w.numpy()) @ x.numpy())**2, axis=0)) + lam*np.sum((v-w.numpy())**2)
    assert objective(result.numpy()) >= objective(exact) - 1e-4


def test_fixed_mask_obs_matches_pinned_sparsegpt_with_mask_supplied():
    """Compare error propagation with upstream, independently of our rewrite."""
    import ast
    import math
    import time
    from pathlib import Path
    import transformers
    source = Path(__file__).resolve().parents[1]/'validation/vendor/sparsegpt/sparsegpt.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'SparseGPT')
    class FixedMaskCPU(ast.NodeTransformer):
        def visit_Assign(self, node):
            if any(isinstance(t, ast.Name) and t.id == 'mask' for t in node.targets) and isinstance(node.value, ast.Constant) and node.value.value is None:
                node.value = ast.Attribute(value=ast.Name(id='self', ctx=ast.Load()), attr='validation_remove_mask', ctx=ast.Load())
            return self.generic_visit(node)
        def visit_Expr(self, node):
            if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'synchronize':
                return ast.Pass()
            return self.generic_visit(node)
    cls = FixedMaskCPU().visit(cls)
    module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
    namespace = {'torch':torch, 'nn':torch.nn, 'transformers':transformers,
                 'math':math, 'time':time, 'DEBUG':False}
    exec(compile(module, str(source)+':fixed_mask_cpu_reference', 'exec'), namespace)
    torch.manual_seed(31)
    w, x = torch.randn(7,19), torch.randn(19,64)
    h, keep = x @ x.T / 64, torch.rand(w.shape) > .5
    layer = torch.nn.Linear(19,7,bias=False)
    layer.weight.data.copy_(w)
    reference = namespace['SparseGPT'](layer)
    reference.H = h.clone()
    reference.validation_remove_mask = ~keep
    reference.fasterprune(.5, blocksize=8)
    actual = fixed_mask_obs(w,h,keep,blocksize=8)
    torch.testing.assert_close(actual,layer.weight,rtol=0,atol=0)


def test_official_ria_reallocation_extraction_matches_its_mask():
    torch.manual_seed(8)
    for alpha in [2, 4]:
        scores = torch.rand(11, 16)
        groups, official_keep = ria_groups(scores, alpha, lsa=True)
        validate_groups(groups, 16, alpha)
        _, reference_keep = pack(np.ones(scores.shape), groups, scores.numpy())
        np.testing.assert_array_equal(reference_keep, official_keep.numpy())
        assert torch.all(official_keep.sum(dim=1) == 16 // alpha)

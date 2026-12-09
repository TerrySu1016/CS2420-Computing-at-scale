"""GPU development methods; fixed-mask OBS is an approximation, not exact LS."""
import ast
import copy
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.optimize import linear_sum_assignment
import torch


@torch.no_grad()
def fixed_mask_obs(weights, covariance, keep, eta=.01, blocksize=128):
    """Fixed-support adaptation of SparseGPT's column/block error propagation.

    Original algorithm: IST-DASLab/sparsegpt (Apache-2.0), pinned source in
    validation/vendor/sparsegpt. Mask choice is supplied, not optimized here.
    """
    if weights.shape != keep.shape or covariance.shape != (weights.shape[1],) * 2:
        raise ValueError('Invalid weight/mask/covariance dimensions')
    w, h = weights.float().clone(), covariance.float().clone()
    keep = keep.to(device=w.device, dtype=torch.bool)
    dead = torch.diag(h) == 0
    h[dead, dead] = 1
    w[:, dead] = 0
    diag = torch.arange(h.shape[0], device=h.device)
    h[diag, diag] += eta * torch.diag(h).mean()
    hinv = torch.linalg.cholesky(torch.cholesky_inverse(torch.linalg.cholesky(h)), upper=True)
    for start in range(0, w.shape[1], blocksize):
        end = min(start + blocksize, w.shape[1])
        local = w[:, start:end].clone()
        qblock, errors = torch.zeros_like(local), torch.zeros_like(local)
        upper = hinv[start:end, start:end]
        for i in range(end - start):
            current = local[:, i]
            q = current.clone()
            q[~keep[:, start + i]] = 0
            qblock[:, i] = q
            error = (current - q) / upper[i, i]
            local[:, i:] -= error[:, None] @ upper[i, i:][None, :]
            errors[:, i] = error
        w[:, start:end] = qblock
        w[:, end:] -= errors @ hinv[start:end, end:]
    w[~keep] = 0
    return w.to(weights.dtype)


@torch.no_grad()
def channel_ls(weights, covariance, channels, eta=.01):
    """Exact shared-support anchored solution, one factorization for all rows."""
    w, h = weights.float(), covariance.float()
    k = torch.as_tensor(channels, device=w.device, dtype=torch.long)
    damping = eta * h.diag().mean()
    a = h[k][:, k] + damping * torch.eye(len(k), device=w.device)
    b = h[k] @ w.T + damping * w[:, k].T
    solution = torch.cholesky_solve(b, torch.linalg.cholesky(a))
    result = torch.zeros_like(w)
    result[:, k] = solution.T
    return result.to(weights.dtype)


@torch.no_grad()
def row_ls(weights, covariance, keep, eta=.01, batch_rows=8):
    """Exact anchored row-wise LS, batched to bound GPU memory.

    All rows must have the same number of retained entries, as in direct
    one-per-group selection. This is a measured small-model implementation,
    not a scalability assertion for large LLMs.
    """
    w, h = weights.float(), covariance.float()
    counts = keep.sum(dim=1)
    if not torch.all(counts == counts[0]) or counts[0] == 0:
        raise ValueError('Row-wise batched LS needs a common nonzero support size')
    k = torch.nonzero(keep, as_tuple=False)[:, 1].reshape(w.shape[0], int(counts[0]))
    damping = eta * h.diag().mean()
    rhs_all = w @ h + damping * w
    result = torch.zeros_like(w)
    diagonal = torch.arange(k.shape[1], device=w.device)
    for start in range(0, w.shape[0], batch_rows):
        end = min(start + batch_rows, w.shape[0])
        columns = k[start:end]
        a = h[columns[:, :, None], columns[:, None, :]].clone()
        a[:, diagonal, diagonal] += damping
        b = torch.gather(rhs_all[start:end], 1, columns).unsqueeze(-1)
        solution = torch.cholesky_solve(b, torch.linalg.cholesky(a)).squeeze(-1)
        result[start:end].scatter_(1, columns, solution)
    return result.to(weights.dtype)


@lru_cache(maxsize=1)
def _ria_function():
    """Extract the unchanged official reallocation body, plus return metadata.

    Only portability edit inside the body: cuda:7 -> the supplied device.
    No remote code is fetched here. Source and license are pinned locally.
    """
    path = Path(__file__).resolve().parents[1] / 'validation/vendor/ria/lib/prune.py'
    module = ast.parse(path.read_text(encoding='utf-8'))
    original = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == 'prune_ria')
    outer = next(n for n in original.body if isinstance(n, ast.For) and isinstance(n.target, ast.Name) and n.target.id == 'i')
    loop = next(n for n in outer.body if isinstance(n, ast.For) and any(
        isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'W' for t in s.targets) for s in n.body))
    structured = next(n for n in loop.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
                      and isinstance(n.test.left, ast.Name) and n.test.left.id == 'prune_n')
    reallocation = structured.body[0]
    assert isinstance(reallocation, ast.If) and isinstance(reallocation.test, ast.Attribute) and reallocation.test.attr == 'reallocation'
    body = copy.deepcopy(reallocation.body[:-1])  # omit weight write / sparse-kernel conversion
    assert isinstance(reallocation.body[-1], ast.If)  # documented source shape guard
    class Device(ast.NodeTransformer):
        def visit_Constant(self, node):
            return ast.Name(id='device', ctx=ast.Load()) if node.value == 'cuda:7' else node
    body = [Device().visit(n) for n in body]
    prefix = ast.parse('W = W_metric\nW_mask = torch.zeros_like(W_metric, dtype=torch.bool)').body
    suffix = ast.parse('return index, ~W_mask').body
    function = ast.FunctionDef(name='reallocate', args=ast.arguments(
        posonlyargs=[], args=[ast.arg(arg=n) for n in ['W_metric','prune_n','prune_m','args','device','name']],
        kwonlyargs=[], kw_defaults=[], defaults=[]), body=prefix + body + suffix, decorator_list=[])
    helpers = [copy.deepcopy(n) for n in module.body if isinstance(n, ast.FunctionDef)
               and n.name in {'lexsort', 'maximize_total_value'}]
    tree = ast.fix_missing_locations(ast.Module(body=helpers + [function], type_ignores=[]))
    namespace = {'torch': torch, 'np': np, 'linear_sum_assignment': linear_sum_assignment}
    import time
    namespace['time'] = time
    exec(compile(tree, str(path) + ':extracted_reallocation', 'exec'), namespace)
    return namespace['reallocate']


@torch.no_grad()
def ria_groups(score, alpha, *, name='', fast=False, lsa=True):
    if score.shape[1] % alpha:
        raise ValueError('Official fixed N:M implementation requires divisible width')
    options = SimpleNamespace(importance_score='sum', sparsity_ratio=1 - 1/alpha,
                              lsa=lsa, fast=fast)
    index, keep = _ria_function()(score, alpha - 1, alpha, options, score.device, name)
    groups = index.reshape(-1, alpha).cpu().tolist()
    return groups, keep

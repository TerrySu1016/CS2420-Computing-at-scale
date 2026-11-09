"""Lossless support-based FFN producer elimination, not a pruning algorithm."""
import math

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ccpack.core import PackedMatrix, pack


def compact_packed(packed):
    """Remap a fully occupied packed map without changing its values or groups.

    Selected zero weights still consume their input. This deliberately uses
    support, not a numerical threshold, and preserves the group service order.
    """
    packed.validate()
    if (packed.selectors < 0).any():
        raise ValueError('This pass requires one selected entry per row/group')
    chosen = [np.asarray(g)[packed.selectors[:, j]] for j, g in enumerate(packed.groups)]
    used = np.unique(np.concatenate(chosen))
    remap = np.full(packed.n_inputs, -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    groups, selectors = [], np.empty_like(packed.selectors)
    for j, group in enumerate(packed.groups):
        surviving = [c for c in group if remap[c] >= 0]
        groups.append([int(remap[c]) for c in surviving])
        local = {c: k for k, c in enumerate(surviving)}
        selectors[:, j] = [local[int(c)] for c in chosen[j]]
    result = PackedMatrix(packed.values.copy(), selectors, groups, len(used))
    result.validate()
    np.testing.assert_array_equal(result.values, packed.values)
    np.testing.assert_array_equal(result.dense(), packed.dense()[:, used])
    for j, group in enumerate(result.groups):
        np.testing.assert_array_equal(used[np.asarray(group)[result.selectors[:, j]]], chosen[j])
    return result, used


def relative_error(observed, expected):
    delta = observed.float() - expected.float()
    return {'relative_l2': (delta.norm() / expected.float().norm().clamp_min(1e-20)).item(),
            'max_abs': delta.abs().max().item()}


@torch.no_grad()
def compact_ffn(block, groups, keep):
    """Physically replace both linear modules and verify independent execution."""
    a, b = block.fc1, block.fc2
    if a.out_features != b.in_features or tuple(keep.shape) != tuple(b.weight.shape):
        raise ValueError('Mismatched FFN or support dimensions')
    if not torch.isfinite(b.weight).all() or not torch.all(b.weight[~keep] == 0):
        raise ValueError('Weight must be finite and zero outside the declared support')
    weights = b.weight.detach().float().cpu().numpy()
    packed, actual = pack(weights, groups, allowed=keep.cpu().numpy())
    if not np.array_equal(actual, keep.cpu().numpy()):
        raise ValueError('Support must contain exactly one entry per packed cell')
    compact, used = compact_packed(packed)
    indices = torch.as_tensor(used, device=a.weight.device, dtype=torch.long)
    up = nn.Linear(a.in_features, len(used), bias=a.bias is not None,
                   device=a.weight.device, dtype=a.weight.dtype)
    down = nn.Linear(len(used), b.out_features, bias=b.bias is not None,
                     device=b.weight.device, dtype=b.weight.dtype)
    up.weight.copy_(a.weight[indices])
    down.weight.copy_(b.weight[:, indices])
    if a.bias is not None:
        up.bias.copy_(a.bias[indices])
    if b.bias is not None:
        down.bias.copy_(b.bias)
    # Deterministic, outcome-independent probes. Activation is the actual model's.
    probe = torch.arange(8 * a.in_features, device=a.weight.device,
                         dtype=torch.float32).reshape(8, -1).sin()
    checks = {}
    for dtype, tolerance in [(torch.float32, 1e-5), (a.weight.dtype, .002)]:
        x = probe.to(dtype)
        bias = lambda layer: None if layer.bias is None else layer.bias.to(dtype)
        hidden = block.activation_fn(F.linear(x, a.weight.to(dtype), bias(a)))
        small = block.activation_fn(F.linear(x, up.weight.to(dtype), bias(up)))
        expected = F.linear(hidden, b.weight.to(dtype), bias(b))
        observed = F.linear(small, down.weight.to(dtype), bias(down))
        error = relative_error(observed, expected)
        assert error['relative_l2'] <= tolerance, (dtype, error)
        checks[str(dtype)] = error
    x = np.random.default_rng(2420501).normal(size=(len(used), 5)).astype('float32')
    expected = compact.dense() @ x
    observed = compact.matmul(x)
    rel = float(np.linalg.norm(observed - expected) / max(np.linalg.norm(expected), 1e-20))
    assert rel <= 1e-5, rel
    # Free of runtime gathers: FC1 emits exactly the surviving original order.
    block.fc1, block.fc2 = up.eval(), down.eval()
    return {'original_width': a.out_features, 'width': len(used),
            'removed_producers': a.out_features - len(used),
            'removed_fc1_tiles': (math.ceil(a.out_features / 128) - math.ceil(len(used) / 128))
                                 * math.ceil(a.in_features / 128),
            'group_count': len(groups), 'groups': compact.groups,
            'original_input_indices': used.tolist(), 'local_checks': checks,
            'packed_reference_relative_l2': rel,
            'packed_values_unchanged': True, 'selector_original_inputs_unchanged': True,
            'compact_selectors_sha256': __import__('hashlib').sha256(compact.selectors.tobytes()).hexdigest()}

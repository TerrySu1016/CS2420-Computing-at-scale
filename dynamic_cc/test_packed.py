"""Check that the dynamic-CC hook computes exactly what a packed array would.

Packed array: ng = K/alpha lines. Line g's cells store the alpha weights
W[:, perm[g*alpha:(g+1)*alpha]]. Per token, edge logic picks one active input of
the group (largest |x|*colnorm), sends (value, tag) down the line, and each cell
multiplies the value by its stored weight selected by the tag.
"""
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dyncc_full import dyn_select  # noqa: E402


def packed_array(W, x, perm, alpha, colnorm):
    m, K = W.shape; ng = K // alpha
    cellw = W[:, perm].view(m, ng, alpha)                    # what each line's cells store
    y = torch.zeros(x.shape[0], m, dtype=torch.float64)
    for t in range(x.shape[0]):
        for g in range(ng):
            ch = perm[g * alpha:(g + 1) * alpha]
            vals = x[t, ch]
            if (vals != 0).sum() == 0:
                continue                                     # idle line this token
            score = vals.abs() * colnorm[ch]
            score[vals == 0] = -1
            tag = int(score.argmax())
            y[t] += cellw[:, g, tag].double() * vals[tag].double()
    return y


def test(alpha, K=64, m=12, T=40, p=0.15, seed=0):
    g = torch.Generator().manual_seed(seed)
    W = torch.randn(m, K, generator=g)
    x = torch.relu(torch.randn(T, K, generator=g)) * (torch.rand(T, K, generator=g) < p)
    perm = torch.randperm(K, generator=g)
    s = W.norm(dim=0)
    xs, k, _, _ = dyn_select(x, perm, torch.argsort(perm), alpha, s[perm].view(-1, alpha))
    y_hook = (xs.double() @ W.double().T)
    y_arr = packed_array(W, x, perm, alpha, s)
    err = (y_hook - y_arr).abs().max().item()
    conflicts = int((k >= 2).sum())
    assert err < 1e-9, err
    print(f'alpha={alpha}: max |hook - packed array| = {err:.2e}  (conflicting group-tokens: {conflicts})')


if __name__ == '__main__':
    for a in (2, 4, 8):
        test(a)
    print('OK')

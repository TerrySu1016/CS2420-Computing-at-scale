"""Matched projection-scope pilot controls. No new-method claim.

All constructors use one fixed-support anchored LS solve. RIA-style pairing,
OBS scores and the one-deletion chain interpretation are established pieces.
"""
import torch
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs
from ccpack.pair_lsa import ria_pair_groups

METHODS = ('channel_obs_ls', 'pair_ria_ls', 'chain_ria_ls', 'contiguous_nm_ls')


def decoder_parts(model):
    family = model.config.model_type
    if family == 'opt':
        return model.model.decoder.layers, lambda block: block.fc2
    if family == 'qwen2':
        return model.model.layers, lambda block: block.mlp.down_proj
    raise ValueError(f'Unsupported model family: {family}')


def nested_blocks(groups, width, device):
    pairs = [g for g in groups if len(g) == 2]
    singles = [g[0] for g in groups if len(g) == 1]
    if len(singles) != (width - 2) * len(pairs):
        raise ValueError('Budget does not form equal one-deletion components')
    return torch.tensor([[a, *singles[i*(width-2):(i+1)*(width-2)], b]
        for i, (a, b) in enumerate(pairs)], device=device, dtype=torch.long)


@torch.no_grad()
def compress(weights, covariance, method, width, *, supplied_pairs=None):
    if method not in METHODS or width not in (4, 8):
        raise ValueError('Declared methods and 75%/87.5% budgets only')
    w, h = weights.float(), covariance.float()
    m, n = w.shape
    if n % width:
        raise ValueError('Input dimension must be divisible by component width')
    count = n - n // width
    a = h.clone()
    a.diagonal().add_(0.01 * h.diag().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    score = w.square() / inverse.diag()
    keep = torch.ones_like(w, dtype=torch.bool)
    detail = {'fits': 1, 'retained_per_row': count, 'method': method,
              'precision': 'FP32 solve; cast to original weight dtype'}
    if method == 'channel_obs_ls':
        removed = score.sum(0).argsort(stable=True)[:n-count]
        keep[:, removed] = False
        # One factorization shared by all rows; same anchored objective as row LS.
        sub = inverse[removed[:, None], removed[None, :]]
        z = torch.cholesky_solve(w[:, removed].T, torch.linalg.cholesky(sub))
        fitted = w - z.T @ inverse[removed]
        fitted[:, removed] = 0
        detail['removed_columns'] = removed.tolist()
    else:
        blocks = None
        if method == 'contiguous_nm_ls':
            blocks = torch.arange(n, device=w.device).reshape(-1, width)
        else:
            importance = w.abs() * h.diag().clamp_min(0).sqrt()
            if supplied_pairs is None:
                pairs, pairing = ria_pair_groups(importance, return_diagnostics=True)
                detail['pairing'] = pairing
            else:
                pairs = supplied_pairs
            groups, _ = partial_pairs(importance, pairs, count)
            if method == 'chain_ria_ls':
                blocks = nested_blocks(groups, width, w.device)
            else:
                blocks = torch.tensor([g for g in groups if len(g) == 2],
                                      dtype=torch.long, device=w.device)
            detail['groups'] = groups
        dropped = blocks[None].expand(m, -1, -1).gather(
            -1, score[:, blocks].argmin(-1, keepdim=True)).squeeze(-1)
        keep.scatter_(1, dropped, False)
        fitted = row_ls_dual(w, h, keep)
        detail['candidate_blocks'] = blocks.tolist()
    if not torch.all(keep.sum(1) == count) or not torch.isfinite(fitted).all():
        raise RuntimeError('Invalid constructed projection')
    fitted = fitted.to(weights.dtype)
    delta = fitted.float() - w
    detail['calibration_nmse'] = float(((delta @ h) * delta).sum() /
                                      ((w @ h) * w).sum().clamp_min(1e-20))
    if not torch.isfinite(fitted).all() or not torch.all(fitted[~keep] == 0):
        raise RuntimeError('Invalid cast projection')
    return fitted, keep, detail

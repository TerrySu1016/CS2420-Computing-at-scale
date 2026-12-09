"""Linear-combination column combining (LC-CC), alpha = 2.

Same pairs, same tile work and same anchored-LS objective as select-CC
(ccpack.torch_methods.row_ls); only the per-cell stream set changes.

For a combined input pair (a, b) the array edge forms four streams
    S0 = x_a          S1 = x_b          S2 = x_a + c x_b          S3 = x_a - c x_b
with one scale c per pair (shared by all rows). Each cell stores ONE weight u and
a 2-bit stream selector, so every row still costs one MAC per pair. In the
effective dense weight this is the per-row linear constraint
    shape (d_a, d_b):  w'_a * d_b - w'_b * d_a = 0,
with (d_a, d_b) in {(1,0), (0,1), (1,c), (1,-c)}. Select-CC is the special case
that only allows the first two shapes.

Weights follow nn.Linear orientation (out, in). Shapes are chosen with the
diagonal (activation-scaled) proxy; the weights are then fitted exactly:
    min_w' (w' - w) A (w' - w)^T   s.t.  w' C_r = 0,   A = H + eta*mean(diag H)*I
which equals row_ls's objective ||(w'-w)X||^2 + damping*||w'-w||^2.
"""
import torch

SHAPES = ('select_a', 'select_b', 'plus', 'minus')


def combined_pairs(groups):
    """Pairs that are actually combined, from partial_pairs' group list."""
    pairs = [g for g in groups if len(g) == 2]
    if any(len(g) not in (1, 2) for g in groups):
        raise ValueError('LC-CC is defined for alpha = 2 groups')
    return torch.as_tensor(pairs, dtype=torch.long).reshape(-1, 2)


C_METHODS = ('grid', 'refine', 'alternate')


def _proxy(p, q, k):
    """Per-pair proxy error (sum over rows of the best of the 4 shapes) for scales k (P,)."""
    kk = k[None]; n2 = 1 + kk * kk; total = p * p + q * q
    return torch.minimum(torch.minimum(p * p, q * q),
                         torch.minimum(total - (p + kk * q) ** 2 / n2, total - (p - kk * q) ** 2 / n2)).sum(0)


@torch.no_grad()
def lc_shapes(weights, covariance, pairs, kgrid=None, dead_tol=1e-10, method='grid', grid_points=41,
              refine_iters=30, max_alternations=50, return_info=False):
    """Per pair: scale c; per row: one of 4 shapes. Scales are chosen in activation-scaled units k
    (c = k * s_a / s_b, s = sqrt(diag H)) to minimise the per-pair proxy error:
        sum over rows of min{ q^2, p^2, dist^2 to line (1, k), dist^2 to line (1, -k) },
    with p = w_a s_a, q = w_b s_b (inputs treated as uncorrelated; the LS refit then uses the full H).

    method='grid'      : best of `grid_points` log-spaced k in [0.1, 10]   (default, 41 points)
    method='refine'    : grid, then golden-section search in log k inside the bracket around the best
                         grid point; kept only if it lowers the proxy
    method='alternate' : grid start, then alternate (assign rows to shapes) / (closed-form k = slope of
                         the principal direction of the mixed rows' points); monotone, local optimum

    Returns da, db (rows x pairs, float64) and the shape index per row/pair (+ info if requested).
    Pairs containing an input with ~zero calibration energy may only select.
    """
    if method not in C_METHODS:
        raise ValueError(f'method must be one of {C_METHODS}')
    w = weights.double(); h = covariance.double()
    diag = h.diagonal().clamp_min(0)
    dead = diag <= dead_tol * diag.mean().clamp_min(1e-30)
    s = diag.sqrt().clamp_min(1e-30)
    a, b = pairs[:, 0].to(w.device), pairs[:, 1].to(w.device)
    p, q = w[:, a] * s[a], w[:, b] * s[b]                  # activation-scaled weights
    can_mix = ~(dead[a] | dead[b])                          # (P,)
    if kgrid is None:
        kgrid = torch.logspace(-1, 1, grid_points, dtype=torch.float64, device=w.device)
    res_select = torch.minimum(p * p, q * q)
    best = res_select.sum(0).clone()
    best_k = torch.ones(len(a), dtype=torch.float64, device=w.device)
    best_i = torch.full((len(a),), len(kgrid) // 2, dtype=torch.long, device=w.device)
    for i, k in enumerate(kgrid):
        res = _proxy(p, q, k.expand(len(a)))
        better = (res < best) & can_mix
        best = torch.where(better, res, best); best_k = torch.where(better, k, best_k)
        best_i = torch.where(better, torch.full_like(best_i, i), best_i)
    grid_best = best.clone(); iterations = 0
    if method == 'refine' and len(kgrid) > 1:
        logk = kgrid.log()
        lo = logk[(best_i - 1).clamp_min(0)]; hi = logk[(best_i + 1).clamp_max(len(kgrid) - 1)]
        g = (5 ** .5 - 1) / 2
        for _ in range(refine_iters):
            x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
            left = _proxy(p, q, x1.exp()) < _proxy(p, q, x2.exp())
            hi = torch.where(left, x2, hi); lo = torch.where(left, lo, x1)
        kr = ((lo + hi) / 2).exp(); fr = _proxy(p, q, kr)
        better = (fr < best) & can_mix
        best = torch.where(better, fr, best); best_k = torch.where(better, kr, best_k); iterations = refine_iters
    elif method == 'alternate':
        for iterations in range(1, max_alternations + 1):
            kk = best_k[None]; n2 = 1 + kk * kk; total = p * p + q * q
            cand = torch.stack([q * q, p * p, total - (p + kk * q) ** 2 / n2, total - (p - kk * q) ** 2 / n2])
            choice = cand.argmin(0)
            mixed = (choice >= 2).double(); sign = torch.where(choice == 3, -1., 1.).double() * mixed
            s11, s22, s12 = (mixed * p * p).sum(0), (mixed * q * q).sum(0), (sign * p * q).sum(0)
            theta = 0.5 * torch.atan2(2 * s12, s11 - s22)
            k_new = torch.tan(theta).abs().clamp(1e-3, 1e3)
            f_new = _proxy(p, q, k_new)
            accept = (mixed.sum(0) > 0) & can_mix & (f_new < best - 1e-15 * best.abs())
            if not accept.any():
                break
            best = torch.where(accept, f_new, best); best_k = torch.where(accept, k_new, best_k)
    k = best_k[None]
    n2 = 1 + k * k; total = p * p + q * q
    candidates = torch.stack([q * q, p * p, total - (p + k * q) ** 2 / n2, total - (p - k * q) ** 2 / n2])
    candidates[2:, :, ~can_mix] = float('inf')
    choice = candidates.argmin(0)
    c = torch.where(can_mix, best_k * s[a] / s[b], torch.ones_like(best_k))[None].expand_as(p)
    one, zero = torch.ones_like(p), torch.zeros_like(p)
    da = torch.where(choice == 1, zero, one)
    db = torch.where(choice == 0, zero, torch.where(choice == 1, one, torch.where(choice == 2, c, -c)))
    if return_info:
        info = {'c_method': method, 'grid_points': len(kgrid), 'iterations': int(iterations),
                'proxy_select': float(res_select.sum()), 'proxy_grid': float(grid_best.sum()),
                'proxy_final': float(best.sum())}
        return da, db, choice, info
    return da, db, choice


@torch.no_grad()
def lc_ls(weights, covariance, pairs, da, db, eta=.01, batch_rows=8, return_diagnostics=False):
    """Exact constrained anchored LS for per-row 2-sparse pair constraints (FP64 solves)."""
    w = weights.double(); h = covariance.double()
    m, n = w.shape
    if h.shape != (n, n) or da.shape != (m, len(pairs)) or db.shape != da.shape or eta <= 0:
        raise ValueError('Invalid dimensions or ridge')
    da, db = da.to(w.device).double(), db.to(w.device).double()
    a, b = pairs[:, 0].to(w.device), pairs[:, 1].to(w.device)
    A = h.clone(); A.diagonal().add_(eta * h.diagonal().mean())
    Ainv = torch.cholesky_inverse(torch.linalg.cholesky(A))
    Ga, Gb = Ainv[a], Ainv[b]
    Gaa, Gab, Gbb = Ga[:, a], Ga[:, b], Gb[:, b]
    out = torch.empty_like(w); worst = 0.
    for s in range(0, m, batch_rows):
        e = min(s + batch_rows, m)
        DA, DB = da[s:e], db[s:e]
        G = DB[:, :, None] * Ga[None] - DA[:, :, None] * Gb[None]            # C^T A^-1
        M = (DB[:, :, None] * DB[:, None, :] * Gaa[None] - DB[:, :, None] * DA[:, None, :] * Gab[None]
             - DA[:, :, None] * DB[:, None, :] * Gab.T[None] + DA[:, :, None] * DA[:, None, :] * Gbb[None])
        rhs = (DB * w[s:e][:, a] - DA * w[s:e][:, b]).unsqueeze(-1)          # w C
        z = torch.cholesky_solve(rhs, torch.linalg.cholesky(M))
        out[s:e] = w[s:e] - (z.transpose(1, 2) @ G).squeeze(1)
        if return_diagnostics:
            worst = max(worst, float(((M @ z - rhs).norm() / rhs.norm().clamp_min(1e-30))))
    # remove ~1e-12 residue so every constraint holds exactly in the stored weight
    ra, rb = out[:, a], out[:, b]
    sel_a, sel_b = db == 0, da == 0
    mix = ~(sel_a | sel_b)
    rb = torch.where(sel_a, torch.zeros_like(rb), rb)
    ra = torch.where(sel_b, torch.zeros_like(ra), ra)
    rb = torch.where(mix, ra * db / torch.where(mix, da, torch.ones_like(da)), rb)
    out[:, a], out[:, b] = ra, rb
    if not torch.isfinite(out).all():
        raise FloatingPointError('Non-finite LC solution')
    result = out.to(weights.dtype)
    if not torch.isfinite(result).all():
        raise FloatingPointError('LC solution overflows weight dtype')
    if return_diagnostics:
        return result, {'max_constraint_solve_relative_residual': worst, 'damping': float(eta * h.diagonal().mean()),
                        'precision': 'FP64 solve; cast to input weight dtype'}
    return result


@torch.no_grad()
def packed_lc_forward(effective, pairs, da, db, x):
    """Execute as the array would: singletons + one weight per pair on its chosen stream.
    effective: (m, n) weight from lc_ls; x: (N, n). Returns (N, m)."""
    w = effective.double(); x = x.double()
    a, b = pairs[:, 0].to(w.device), pairs[:, 1].to(w.device)
    da, db = da.to(w.device).double(), db.to(w.device).double()
    single = torch.ones(w.shape[1], dtype=torch.bool, device=w.device); single[a] = False; single[b] = False
    y = x[:, single] @ w[:, single].T
    u = torch.where(da != 0, w[:, a] / torch.where(da != 0, da, torch.ones_like(da)),
                    w[:, b] / torch.where(db != 0, db, torch.ones_like(db)))
    for j in range(len(a)):                       # loop over pairs keeps memory at (N, m)
        stream = x[:, a[j], None] * da[None, :, j] + x[:, b[j], None] * db[None, :, j]
        y += stream * u[None, :, j]
    return y


def shape_fractions(choice):
    counts = torch.bincount(choice.flatten().cpu(), minlength=4).double()
    return {k: float(v) for k, v in zip(SHAPES, counts / counts.sum())}

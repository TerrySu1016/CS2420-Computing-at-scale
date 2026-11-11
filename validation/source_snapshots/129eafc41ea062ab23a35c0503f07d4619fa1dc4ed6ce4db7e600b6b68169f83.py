"""Fixed-support affine regression with arbitrary targets; standard ridge LS.

The dual constraint identity makes this practical when fewer entries are
removed than retained. This is not a new least-squares principle.
"""
import torch


@torch.no_grad()
def affine_target_ls(anchor, second, cross, mean_x, mean_y, keep,
                     eta=.01, batch_rows=8):
    """Fit y = U x + b with U[~keep] = 0 and ridge anchored at `anchor`.

    second=E[x x^T], cross=E[y x^T]. The intercept is unpenalized.
    FP64 inputs retain precision for independent numerical tests.
    """
    dtype = torch.float64 if anchor.dtype == torch.float64 else torch.float32
    w, h, q = anchor.to(dtype), second.to(dtype), cross.to(dtype)
    mx, my = mean_x.to(dtype), mean_y.to(dtype)
    m, n = w.shape
    if h.shape != (n, n) or q.shape != (m, n) or keep.shape != w.shape:
        raise ValueError('Inconsistent regression dimensions')
    if mx.shape != (n,) or my.shape != (m,) or eta <= 0:
        raise ValueError('Invalid means or ridge')
    removed_counts = (~keep).sum(1)
    if not torch.all(removed_counts == removed_counts[0]):
        raise ValueError('Equal support size per row required')
    if int(removed_counts[0]) == n:
        raise ValueError('At least one retained input required')
    lam = eta * h.diag().mean()
    if not torch.isfinite(lam) or lam <= 0:
        raise ValueError('Positive finite input energy required')
    a = (h + h.T) / 2 - mx[:, None] * mx[None, :]
    a.diagonal().add_(lam)
    rhs = q - my[:, None] * mx[None, :] + lam * w
    chol = torch.linalg.cholesky(a)
    unconstrained = torch.cholesky_solve(rhs.T, chol).T.contiguous()
    if int(removed_counts[0]):
        inverse = torch.cholesky_inverse(chol)
        removed = (~keep).nonzero()[:, 1].reshape(m, int(removed_counts[0]))
        result = torch.empty_like(w)
        for start in range(0, m, batch_rows):
            stop = min(start + batch_rows, m)
            rr = removed[start:stop]
            sub = inverse[rr[:, :, None], rr[:, None, :]]
            z = torch.cholesky_solve(
                unconstrained[start:stop].gather(1, rr).unsqueeze(-1),
                torch.linalg.cholesky(sub))
            result[start:stop] = unconstrained[start:stop] - torch.bmm(
                z.transpose(1, 2), inverse[rr]).squeeze(1)
            result[start:stop].scatter_(1, rr, 0.)
    else:
        result = unconstrained
    gradient = result @ a - rhs
    kkt = gradient[keep].norm() / rhs[keep].norm().clamp_min(1e-20)
    # Fit the intercept for the actual rounded weights stored at inference.
    stored = result.to(anchor.dtype)
    bias = my - stored.to(dtype) @ mx
    if not torch.isfinite(stored).all() or not torch.isfinite(bias).all():
        raise FloatingPointError('Non-finite affine fit')
    return stored, bias.to(anchor.dtype), {
        'lambda': float(lam), 'kkt_relative': float(kkt),
        'retained_per_row': int(keep.sum(1)[0]),
        'weight_relative_change': float((result-w).norm()/w.norm().clamp_min(1e-20))}


class Moments:
    """Streaming cross-moments; no activation corpus is stored."""
    def __init__(self, n, m, device):
        self.h = torch.zeros(n, n, device=device)
        self.q = torch.zeros(m, n, device=device)
        self.mx = torch.zeros(n, device=device)
        self.my = torch.zeros(m, device=device)
        self.count = 0

    def add(self, x, y):
        x, y = x.reshape(-1, x.shape[-1]).float(), y.reshape(-1, y.shape[-1]).float()
        if len(x) != len(y):
            raise ValueError('Unpaired input and target positions')
        self.h.addmm_(x.T, x)
        self.q.addmm_(y.T, x)
        self.mx += x.sum(0)
        self.my += y.sum(0)
        self.count += len(x)

    def values(self):
        if not self.count:
            raise ValueError('Empty calibration')
        return tuple(t/self.count for t in (self.h, self.q, self.mx, self.my))

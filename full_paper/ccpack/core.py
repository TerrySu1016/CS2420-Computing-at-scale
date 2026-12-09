"""Matrices use [output, input]; samples use [input, sample] throughout."""
from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve


def validate_groups(groups, n, alpha):
    flat = [int(c) for g in groups for c in g]
    if not groups or any(not 1 <= len(g) <= alpha for g in groups):
        raise ValueError("Every group must be nonempty and within capacity")
    if sorted(flat) != list(range(n)):
        raise ValueError("Groups must partition all input channels exactly once")


def make_groups(n, count, alpha, *, random=False, seed=0):
    """Construct exactly count groups; no threshold/binary search is involved."""
    if n < 1 or alpha < 1 or not math.ceil(n / alpha) <= count <= n:
        raise ValueError("Infeasible group count or capacity")
    q, r = divmod(n, count)
    sizes = [q + (i < r) for i in range(count)]
    order = np.random.default_rng(seed).permutation(n) if random else np.arange(n)
    cuts = np.cumsum([0] + sizes)
    groups = [order[cuts[i]:cuts[i + 1]].tolist() for i in range(count)]
    validate_groups(groups, n, alpha)
    return groups


def retained_score(scores, groups):
    return float(sum(np.max(scores[:, g], axis=1).sum() for g in groups))


def optimize_groups(scores, groups, *, proposals=None, seed=0):
    """Simple capacity-preserving random-swap hill climb; a development baseline.

    This is not claimed to be novel, optimal, or superior to RIA. The input
    objective should be squared Wanda scores for diagonal reconstruction loss.
    """
    scores = np.asarray(scores, dtype=np.float64)
    if scores.ndim != 2 or not np.isfinite(scores).all() or (scores < 0).any():
        raise ValueError("Scores must be a finite, nonnegative matrix")
    result = [list(g) for g in groups]
    validate_groups(result, scores.shape[1], max(map(len, result)))
    if len(result) < 2:
        return result, {"accepted": 0, "gain": 0.0}
    rng = np.random.default_rng(seed)
    before = retained_score(scores, result)
    values = np.array([scores[:, g].max(axis=1).sum() for g in result])
    accepted = 0
    for _ in range(proposals if proposals is not None else 4 * scores.shape[1]):
        a, b = rng.choice(len(result), 2, replace=False)
        ia, ib = rng.integers(len(result[a])), rng.integers(len(result[b]))
        result[a][ia], result[b][ib] = result[b][ib], result[a][ia]
        va = scores[:, result[a]].max(axis=1).sum()
        vb = scores[:, result[b]].max(axis=1).sum()
        if va + vb > values[a] + values[b] + 1e-12:
            values[a], values[b] = va, vb
            accepted += 1
        else:
            result[a][ia], result[b][ib] = result[b][ib], result[a][ia]
    return result, {"accepted": accepted, "gain": retained_score(scores, result) - before}


@dataclass
class PackedMatrix:
    values: np.ndarray       # [output, group]
    selectors: np.ndarray    # local index inside a group; -1 means empty
    groups: list
    n_inputs: int

    def validate(self):
        validate_groups(self.groups, self.n_inputs, max(map(len, self.groups)))
        if self.values.ndim != 2 or self.values.shape != self.selectors.shape:
            raise ValueError("Packed values/selectors must be matching matrices")
        if self.values.shape[1] != len(self.groups):
            raise ValueError("Packed group count mismatch")
        if not np.issubdtype(self.selectors.dtype, np.integer):
            raise ValueError("Selectors must be integers")
        for j, g in enumerate(self.groups):
            if ((self.selectors[:, j] < -1) | (self.selectors[:, j] >= len(g))).any():
                raise ValueError("Selector outside its group")
        if np.any(self.values[self.selectors == -1] != 0):
            raise ValueError("Empty cells cannot contain a nonzero value")

    def dense(self):
        self.validate()
        out = np.zeros((self.values.shape[0], self.n_inputs), dtype=self.values.dtype)
        for j, g in enumerate(self.groups):
            rows = np.flatnonzero(self.selectors[:, j] >= 0)
            cols = np.asarray(g)[self.selectors[rows, j]]
            out[rows, cols] = self.values[rows, j]
        return out

    def matmul(self, x):
        """Selector execution without materializing the dense weight matrix."""
        self.validate()
        x = np.asarray(x)
        if x.ndim != 2 or x.shape[0] != self.n_inputs:
            raise ValueError("Expected X shaped [input, sample]")
        out = np.zeros((self.values.shape[0], x.shape[1]), dtype=np.result_type(self.values, x))
        for j, g in enumerate(self.groups):
            rows = np.flatnonzero(self.selectors[:, j] >= 0)
            cols = np.asarray(g)[self.selectors[rows, j]]
            out[rows] += self.values[rows, j, None] * x[cols]
        return out

    def tiled_matmul(self, x, tile_rows=4, tile_cols=3):
        """Independent scalar reference including partial-sum tile boundaries.

        This verifies arithmetic and padding, not cycle timing or a physical bus.
        """
        self.validate()
        x = np.asarray(x)
        if tile_rows < 1 or tile_cols < 1 or x.ndim != 2 or x.shape[0] != self.n_inputs:
            raise ValueError("Invalid tile or input shape")
        m, count = self.values.shape
        out = np.zeros((m, x.shape[1]), dtype=np.result_type(self.values, x))
        for r0 in range(0, m, tile_rows):
            for g0 in range(0, count, tile_cols):
                for r in range(r0, min(r0 + tile_rows, m)):
                    for g in range(g0, min(g0 + tile_cols, count)):
                        s = int(self.selectors[r, g])
                        if s >= 0:
                            c = self.groups[g][s]
                            for t in range(x.shape[1]):
                                out[r, t] += self.values[r, g] * x[c, t]
        return out

    def save(self, path):
        self.validate()
        offsets = np.cumsum([0] + list(map(len, self.groups)))
        np.savez_compressed(path, values=self.values, selectors=self.selectors,
                            channels=np.array(sum(self.groups, []), dtype=np.int64),
                            offsets=offsets, n_inputs=np.array(self.n_inputs))

    @classmethod
    def load(cls, path):
        with np.load(Path(path), allow_pickle=False) as z:
            groups = [z["channels"][a:b].tolist() for a, b in zip(z["offsets"][:-1], z["offsets"][1:])]
            result = cls(z["values"].copy(), z["selectors"].copy(), groups, int(z["n_inputs"]))
        result.validate()
        return result


def pack(weights, groups, scores=None, allowed=None):
    weights = np.asarray(weights)
    if weights.ndim != 2 or not np.isfinite(weights).all():
        raise ValueError("Weights must be a finite matrix")
    m, n = weights.shape
    validate_groups(groups, n, max(map(len, groups), default=0))
    scores = np.abs(weights) if scores is None else np.asarray(scores)
    allowed = (weights != 0) if allowed is None else np.asarray(allowed, dtype=bool)
    if scores.shape != weights.shape or allowed.shape != weights.shape or not np.isfinite(scores).all():
        raise ValueError("Score/mask dimensions or values invalid")
    values = np.zeros((m, len(groups)), dtype=weights.dtype)
    selectors = np.full(values.shape, -1, dtype=np.int32)
    mask = np.zeros(weights.shape, dtype=bool)
    for j, g in enumerate(groups):
        eligible = allowed[:, g]
        local = np.argmax(np.where(eligible, scores[:, g], -np.inf), axis=1)
        rows = np.flatnonzero(eligible.any(axis=1))
        cols = np.asarray(g)[local[rows]]
        selectors[rows, j] = local[rows]
        values[rows, j] = weights[rows, cols]
        mask[rows, cols] = True
    result = PackedMatrix(values, selectors, [list(g) for g in groups], n)
    result.validate()
    return result, mask


def compensate(weights, mask, h, *, eta=0.01, anchor=True):
    """Exact fixed-support small-problem solver; no claim of LLM scalability."""
    weights, h = np.asarray(weights, dtype=np.float64), np.asarray(h, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    if mask.shape != weights.shape or h.shape != (weights.shape[1],) * 2:
        raise ValueError("Compensation dimensions do not match")
    if eta < 0 or not np.isfinite(h).all() or not np.isfinite(weights).all():
        raise ValueError("Invalid damping or nonfinite input")
    if not np.allclose(h, h.T, atol=1e-10):
        raise ValueError("Covariance must be symmetric")
    damping = eta * np.diag(h).mean()
    result = np.zeros_like(weights)
    for r, w in enumerate(weights):
        k = np.flatnonzero(mask[r])
        if not len(k):
            continue
        a = h[np.ix_(k, k)] + damping * np.eye(len(k))
        b = h[k] @ w + (damping * w[k] if anchor else 0)
        if damping > 0:
            result[r, k] = cho_solve(cho_factor(a, lower=True), b)
        else:
            result[r, k] = np.linalg.lstsq(a, b, rcond=None)[0]
    return result

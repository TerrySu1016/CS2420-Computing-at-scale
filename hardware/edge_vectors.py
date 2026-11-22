"""Reference vectors for edge_select.sv (both rules).

Oracle: FP16 |x|*s computed as an exact float32 product (11x11-bit significands fit in 24 bits and
the smallest product 2^-48 is a float32 normal) followed by one RNE rounding to FP16 (numpy cast),
which matches HardFloat mulRecFN with round-to-nearest-even. Inputs model post-ReLU activations:
finite, sign bit clear except for negative zero, which counts as inactive.
"""
import random

import numpy as np


def f16(bits):
    return np.array([bits], dtype=np.uint16).view(np.float16).astype(np.float32)[0]


def mul16_bits(a, b):
    p = np.float32(f16(a)) * np.float32(f16(b))
    return int(np.array([p], dtype=np.float32).astype(np.float16).view(np.uint16)[0])


def key(x, s, rule):
    active = (x & 0x7fff) != 0
    mag = (x & 0x7fff) if rule == 1 else (mul16_bits(x & 0x7fff, s) & 0x7fff)
    return (int(active) << 15) | mag


def select(xs, ss, rule):
    keys = [key(x, s, rule) for x, s in zip(xs, ss)]
    best, best_key = 0, keys[0]
    for k in range(1, len(xs)):
        if keys[k] > best_key:
            best, best_key = k, keys[k]
    return (xs[best] if best_key >> 15 else 0), best


def rand_act(rng):
    r = rng.random()
    if r < 0.15:
        return rng.randrange(1, 0x0400)                 # subnormal
    if r < 0.20:
        return rng.choice([0x3c00, 0x3800, 0x4000])    # common values, creates ties
    return rng.randrange(0x0400, 0x7c00)                # positive normal


def write_vectors(path, alpha, rule, n=20000, seed=2420):
    rng = random.Random(seed + 17 * alpha + rule)
    lines = []
    cases = []
    cases.append(([0] * alpha, [0x3c00] * alpha))                  # idle line
    cases.append(([0x8000] * alpha, [0x3c00] * alpha))             # negative zeros are inactive
    cases.append(([0x3c00] * alpha, [0x3c00] * alpha))             # full tie -> index 0
    for _ in range(n):
        k = rng.choice([0, 1, 1, 1, 2, 2, 3, alpha]) if alpha > 2 else rng.choice([0, 1, 1, 2])
        k = min(k, alpha)
        xs = [rng.choice([0, 0, 0x8000]) for _ in range(alpha)]
        for i in rng.sample(range(alpha), k):
            xs[i] = rand_act(rng)
        ss = [rng.randrange(0x2000, 0x5000) for _ in range(alpha)]  # positive normal column norms
        cases.append((xs, ss))
    for xs, ss in cases:
        out, tag = select(xs, ss, rule)
        px = sum(x << (16 * i) for i, x in enumerate(xs))
        ps = sum(s << (16 * i) for i, s in enumerate(ss))
        lines.append(f'{px:0{alpha * 4}x} {ps:0{alpha * 4}x} {out:04x} {tag}')
    path.write_text('\n'.join(lines) + '\n')
    return len(lines)

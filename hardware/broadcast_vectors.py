"""Integration vectors for simultaneous row-specific selection and streaming."""
import random
from fma_vectors import fma_bits


def packed(values, bits):
    return sum(v << (i * bits) for i, v in enumerate(values))


def write_vectors(path, alpha, rows=16, random_cycles=2048):
    rng = random.Random(2420412)
    half = [0, 0x8000, 1, 0x8001, 0x03ff, 0x0400, 0x3c00, 0xbc00,
            0x3c01, 0x3555, 0x7bff, 0xfbff, 0x7c00, 0xfc00, 0x7e00, 0x7c01]
    single = [0, 0x80000000, 1, 0x007fffff, 0x00800000, 0x3f800000,
              0xbf800000, 0x7f7fffff, 0xff7fffff, 0x7f800000, 0xff800000, 0x7fc00000]
    lines = []
    selector_bits = max(1, (alpha - 1).bit_length())
    for cycle in range(64 + random_cycles):
        edge = cycle < 64
        words = [half[(cycle + i) % len(half)] if edge else rng.randrange(1 << 16) for i in range(alpha)]
        selectors = [(cycle + row) % alpha for row in range(rows)]
        weights = [half[(3 * cycle + row) % len(half)] if edge else rng.randrange(1 << 16) for row in range(rows)]
        sums = [single[(cycle + 5 * row) % len(single)] if edge else rng.randrange(1 << 32) for row in range(rows)]
        expected = [fma_bits(words[s], w, c) for s, w, c in zip(selectors, weights, sums)]
        lines.append(' '.join(f'{packed(v, b):x}' for v, b in
                     [(words, 16), (selectors, selector_bits), (weights, 16), (sums, 32), (expected, 32)]))
    path.write_text('\n'.join(lines) + '\n')
    return len(lines)

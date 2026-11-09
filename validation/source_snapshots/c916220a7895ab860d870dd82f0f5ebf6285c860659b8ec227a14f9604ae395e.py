"""Exact integer oracle for FP16 x FP16 + FP32, one RNE rounding.

No host floating-point arithmetic enters expected results. NaNs canonicalize
according to HardFloat's selected RISC-V specialization. Exception flags are
not tested and no exhaustive IEEE conformance claim is made.
"""
import itertools
import random


def decode(bits, exp_width, fraction_width):
    sign = bits >> (exp_width + fraction_width)
    exponent = (bits >> fraction_width) & ((1 << exp_width) - 1)
    fraction = bits & ((1 << fraction_width) - 1)
    if exponent == (1 << exp_width) - 1:
        return ('nan' if fraction else 'inf'), sign, 0, 0
    bias = (1 << (exp_width - 1)) - 1
    significand = fraction + ((1 << fraction_width) if exponent else 0)
    return 'finite', sign, significand, (exponent if exponent else 1) - bias - fraction_width


def rshift_rne(value, shift):
    if shift <= 0:
        return value << -shift
    quotient, remainder = divmod(value, 1 << shift)
    half = 1 << (shift - 1)
    return quotient + (remainder > half or (remainder == half and quotient & 1))


def fma_bits(a_bits, b_bits, c_bits):
    a, b, c = decode(a_bits, 5, 10), decode(b_bits, 5, 10), decode(c_bits, 8, 23)
    if any(x[0] == 'nan' for x in [a, b, c]):
        return 0x7fc00000
    sign_product = a[1] ^ b[1]
    product_inf = a[0] == 'inf' or b[0] == 'inf'
    if product_inf:
        if (a[0] == 'finite' and a[2] == 0) or (b[0] == 'finite' and b[2] == 0):
            return 0x7fc00000
        if c[0] == 'inf' and c[1] != sign_product:
            return 0x7fc00000
        return (sign_product << 31) | 0x7f800000
    if c[0] == 'inf':
        return (c[1] << 31) | 0x7f800000
    product = a[2] * b[2]
    product_exp = a[3] + b[3]
    exponent = min(product_exp, c[3])
    integer = ((-1 if sign_product else 1) * (product << (product_exp - exponent))
               + (-1 if c[1] else 1) * (c[2] << (c[3] - exponent)))
    if integer == 0:
        return 0x80000000 if product == c[2] == 0 and sign_product == c[1] == 1 else 0
    sign = int(integer < 0)
    magnitude = abs(integer)
    leading_exponent = magnitude.bit_length() - 1 + exponent
    if leading_exponent < -126:
        return (sign << 31) | rshift_rne(magnitude, -149 - exponent)
    mantissa = rshift_rne(magnitude, magnitude.bit_length() - 24)
    if mantissa == 1 << 24:
        mantissa >>= 1
        leading_exponent += 1
    if leading_exponent > 127:
        return (sign << 31) | 0x7f800000
    return (sign << 31) | ((leading_exponent + 127) << 23) | (mantissa - (1 << 23))


def write_vectors(path, alpha, random_count=10000):
    half = [0, 0x8000, 1, 0x8001, 0x03ff, 0x0400, 0x3c00, 0xbc00,
            0x3c01, 0x3555, 0x7bff, 0xfbff, 0x7c00, 0xfc00, 0x7e00, 0x7c01]
    single = [0, 0x80000000, 1, 0x007fffff, 0x00800000, 0x3f800000,
              0xbf800000, 0x7f7fffff, 0xff7fffff, 0x7f800000, 0xff800000, 0x7fc00000]
    rng = random.Random(2420406)
    triples = list(itertools.product(half, half, single))
    triples += [(rng.randrange(1 << 16), rng.randrange(1 << 16), rng.randrange(1 << 32)) for _ in range(random_count)]
    lines = []
    for a, b, c in triples:
        selected = rng.randrange(alpha)
        words = [rng.randrange(1 << 16) for _ in range(alpha)]
        words[selected] = a
        packed = sum(word << (16 * i) for i, word in enumerate(words))
        lines.append(f'{packed:0{alpha*4}x} {selected} {b:04x} {c:08x} {fma_bits(a,b,c):08x}')
    path.write_text('\n'.join(lines) + '\n')
    return len(lines)

from hardware.fma_vectors import fma_bits, rshift_rne


def test_fma_exact_rounding_edges():
    assert fma_bits(0x3c00, 0x4000, 0x40400000) == 0x40a00000  # 1*2+3=5
    assert fma_bits(0x3c00, 0x3c00, 0xbf800000) == 0  # exact cancellation
    assert fma_bits(0x8000, 0x3c00, 0x80000000) == 0x80000000
    assert fma_bits(1, 1, 0) == 0x27800000  # 2^-48, exactly representable
    assert fma_bits(0, 0x7c00, 0) == 0x7fc00000
    assert fma_bits(0x7c00, 0x3c00, 0xff800000) == 0x7fc00000
    assert fma_bits(0x3c00, 0x3c00, 1) == 0x3f800000
    assert rshift_rne(5, 1) == 2 and rshift_rne(7, 1) == 4

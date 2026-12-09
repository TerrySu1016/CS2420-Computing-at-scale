import torch
from ccpack.coded_linear import CodedLinear
from ccpack.collision_codes import reference_forward


def test_module_matches_coded_arithmetic_and_preserves_shape_and_bias():
    torch.manual_seed(151)
    coefficients = torch.randn(3, 8).half()
    pairs = torch.randperm(16).reshape(-1, 2)
    codes = torch.randint(0, 4, (3, 8))
    bias = torch.randn(3).half()
    module = CodedLinear(coefficients, pairs, codes, bias)
    x = torch.randn(2, 5, 16).half()
    actual = module(x)
    expected = (reference_forward(x.reshape(-1, 16).float(), coefficients, pairs, codes)
                + bias.float()).half().reshape(2, 5, 3)
    assert actual.shape == (2, 5, 3) and actual.dtype == torch.float16
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)

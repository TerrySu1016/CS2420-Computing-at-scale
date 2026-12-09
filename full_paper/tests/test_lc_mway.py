import torch
import pytest

from ccpack.lc_mway import dictionary, choose_codes, fit, compress, decode, MwayLCLinear, cost_counts, streams
from ccpack.linear_combination import inverse_metric, compress as pair_compress, decode as pair_decode, LCLinear


def test_dictionary_and_stream_order():
    for size in (2, 3, 4, 8):
        d = dictionary(size)
        assert len(d) == size+2**(size-1)
        x = torch.arange(1, size+1, dtype=torch.float32)[None]
        gg = torch.arange(size)[None]
        torch.testing.assert_close(streams(x, gg)[0, 0], d@x[0], rtol=0, atol=0)


def test_generic_joint_projection_matches_independent_primal_solve():
    torch.manual_seed(4012)
    n, m = 17, 5
    w = torch.randn(m, n)
    x = torch.randn(100, n); a, inverse = inverse_metric(x.T@x/100)
    groups = [torch.tensor([[0, 1, 2], [3, 4, 5]]), torch.tensor([[6, 7, 8, 9, 10, 11, 12, 13]])]
    buckets = [dict(groups=g, codes=torch.randint(len(dictionary(g.shape[1])), (m, len(g)))) for g in groups]
    singles = torch.tensor([14, 15, 16])
    actual, _, _, residual = fit(w, a, inverse, buckets, singles, batch_rows=2)
    for r in range(m):
        basis = torch.zeros(6, n); index = 0
        for b in buckets:
            ds = dictionary(b['groups'].shape[1])[b['codes'][r]]
            for group, d in zip(b['groups'], ds):
                basis[index, group] = d; index += 1
        basis[torch.arange(index, 6), singles] = 1
        beta = torch.linalg.solve(basis@a@basis.T, basis@a@w[r])
        torch.testing.assert_close(actual[r], beta@basis, rtol=3e-5, atol=5e-6)
    assert residual < 1e-5


def test_isolated_direction_score_matches_direct_exhaustive_projection():
    torch.manual_seed(91)
    w = torch.randn(7, 8); x = torch.randn(50, 8); a, inv = inverse_metric(x.T@x)
    groups = torch.tensor([[0, 3, 5, 7]])
    codes, _ = choose_codes(w, inv, groups)
    for r in range(len(w)):
        losses = []
        for d in dictionary(4):
            basis = torch.zeros(5, 8); basis[0, groups[0]] = d
            basis[torch.arange(1, 5), torch.tensor([1, 2, 4, 6])] = 1
            beta = torch.linalg.solve(basis@a@basis.T, basis@a@w[r])
            error = beta@basis-w[r]; losses.append(float(error@a@error))
        assert int(codes[r, 0]) == min(range(len(losses)), key=losses.__getitem__)


def test_pair_control_is_exact_reference():
    torch.manual_seed(831)
    w = torch.randn(5, 8); x = torch.randn(40, 8); h = x.T@x
    groups = [[0, 3], [1, 5], [2], [4], [6], [7]]
    keep = torch.ones_like(w, dtype=torch.bool); keep[:, [3, 5]] = False
    e, _ = compress(w, h, groups, keep)
    old, _ = pair_compress(w, h, groups, keep, points=1)
    torch.testing.assert_close(decode(e), pair_decode(old), rtol=0, atol=0)
    torch.testing.assert_close(MwayLCLinear(e)(x), LCLinear(old)(x), rtol=0, atol=0)


def test_fallback_and_cost_counts():
    torch.manual_seed(811)
    w = torch.randn(4, 12); x = torch.randn(60, 12); h = x.T@x
    groups = [[0, 1, 2, 3], [4, 5, 6, 7, 8, 9, 10, 11]]
    keep = torch.zeros_like(w, dtype=torch.bool); keep[:, [0, 4]] = True
    e, info = compress(w, h, groups, keep, batch_rows=2)
    assert info['selected_objective_sum'] <= info['cc_objective_sum']+1e-5
    c = cost_counts(e)
    assert c['packed_columns'] == 2 and c['prefix_adds_per_token'] == 14+254
    assert c['direction_bits_minimum'] == 4*(4+8)
    assert torch.isfinite(decode(e)).all()


@pytest.mark.skipif(not torch.cuda.is_available(), reason='Explicit FP16 arithmetic')
def test_prefix_rounding_and_all_136_candidates_on_gpu():
    gg = torch.arange(8, device='cuda')[None]
    x = torch.tensor([[1, 2**-11, -1, 2**-12, 4, -3, .125, -.25]], device='cuda', dtype=torch.float16)
    bank = streams(x, gg)[0, 0]
    for code, signs in enumerate(dictionary(8, 'cuda')):
        if code < 8:
            expected = x[0, code]
        else:
            expected = x[0, 0]
            for j in range(1, 8):
                expected = (expected.float()+signs[j]*x[0, j].float()).half()
        torch.testing.assert_close(bank[code], expected, rtol=0, atol=0)
    assert bank[8].item() != (dictionary(8, 'cuda')[8]@x[0].float()).half().item()

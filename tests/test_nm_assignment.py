import copy
import itertools
import numpy as np
import pytest
import torch
from ccpack.dual_ls import row_ls_dual
from ccpack.nm_assignment import METHODS, assignment_cost, assign_groups, projection_candidates
from validation.cluster_scale.grouping_gate import promotion


def test_assignment_cost_matches_explicit_deleted_weight_enumeration():
    torch.manual_seed(217)
    fixed = torch.rand(7, 3, 3)
    movable = torch.rand(7, 3)
    actual = assignment_cost(fixed.min(-1).values, movable)
    expected = torch.empty(3, 3)
    for group, column in itertools.product(range(3), repeat=2):
        joined = torch.cat([fixed[:, group], movable[:, column, None]], dim=1)
        expected[group, column] = joined.sort(1).values[:, 0].sum()
    torch.testing.assert_close(actual, expected)


def test_partition_monotonicity_and_real_band_constraint():
    torch.manual_seed(36)
    score = torch.rand(9, 256)
    groups, trace = assign_groups(score, 4, band=128)
    assert torch.equal(groups.flatten().sort().values, torch.arange(256))
    assert torch.all(groups // 128 == groups[:, :1] // 128)
    for band in trace:
        history = band['deleted_score_history']
        assert all(a >= b for a, b in zip(history, history[1:]))


def test_every_solver_matches_independent_fixed_support_ls():
    torch.manual_seed(154)
    w, x = torch.randn(4, 128), torch.randn(160, 128)
    h = x.T @ x / len(x)
    for method, fitted, keep, detail in projection_candidates(w, h):
        assert torch.all(keep.sum(1) == 96)
        assert torch.all(fitted[~keep] == 0)
        torch.testing.assert_close(fitted, row_ls_dual(w, h, keep), rtol=3e-5, atol=3e-6)
        blocks = torch.tensor(detail['candidate_blocks'])
        assert torch.all(keep[:, blocks].sum(-1) == 3)


def records():
    rows = []
    for index in (0, 4):
        record = {'status':'completed','config':{'model_index':index,'smoke':False,
            'samples':128,'length':2048,'seed':11},'source_sha256':{'code':'same'},'methods':{}}
        for method in METHODS:
            value = 2.02 if method in METHODS[:2] else 2.01
            record['methods'][method] = {'compressed':{k:{'window_nll':[value]*64}
                for k in ('wikitext_validation','c4_development')},
                'relative_ppl_increase':{k:.05 for k in ('wikitext_validation','c4_development')}}
        rows.append(record)
    return rows


def test_gate_requires_both_models_datasets_and_strong_controls():
    good = records()
    assert len(promotion(good)['eligible']) == 2
    bad = copy.deepcopy(good)
    bad[1]['methods'][METHODS[2]]['compressed']['c4_development']['window_nll'] = [2.1]*64
    assert METHODS[2] not in promotion(bad)['eligible']
    bad = copy.deepcopy(good)
    bad[0]['methods'][METHODS[3]]['relative_ppl_increase']['wikitext_validation'] = .11
    assert METHODS[3] not in promotion(bad)['eligible']
    bad = copy.deepcopy(good)
    bad[0]['config']['smoke'] = True
    with pytest.raises(ValueError):
        promotion(bad)
    with pytest.raises(ValueError):
        promotion([good[0], good[0]])
    bad = copy.deepcopy(good)
    bad[1]['source_sha256'] = {'code':'changed'}
    with pytest.raises(ValueError):
        promotion(bad)

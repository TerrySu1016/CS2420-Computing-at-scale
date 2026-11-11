import pytest
from hardware import generation_cost_core as new
from validation import run_strong_control_schedule_v2 as original


@pytest.mark.parametrize('tokens,bandwidth', [(1, 64), (17, 64), (128, 128)])
def test_matches_existing_schedule_with_partial_row_and_column_tiles(tokens, bandwidth):
    groups = [[j, j + 1] if j % 4 == 0 and j < 132 else [j] for j in range(133)
              if j % 4 != 1 or j == 132]
    assert sorted(j for g in groups for j in g) == list(range(133))
    ops = [new.profile('0.fc2', 259, 133, groups),
           new.profile('model.decoder.layers.1.self_attn.q_proj.weight', 63, 65),
           new.profile('1.fc1', 257, 128), new.profile('lm_head', 129, 64)]
    for cluster in [1, 4, 8]:
        assert new.cost(ops, tokens, bandwidth, cluster) == original.cost(ops, tokens, bandwidth, cluster)
        for final in [False, True]:
            assert new.tail_correction(ops, 1, tokens, bandwidth, cluster, final) == original.tail_correction(ops, 1, tokens, bandwidth, cluster, final)
        assert new.attention_head(31, tokens, bandwidth, cluster) == original.attention_head(31, tokens, bandwidth, cluster)

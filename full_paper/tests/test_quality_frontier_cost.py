import pytest
from cluster.gcp.summarize_quality_frontier import static_cost


def test_opt125_tiles_credit_both_projections_and_round_away_small_removals():
    # Independent inventory: 12 blocks, 4 attention 6x6 tiles, FFN 6x24
    # plus 24x6 tiles, and one 393x6 vocabulary head.
    record = dict(model=dict(family='opt', hidden_size=768, intermediate_size=3072, layers=12),
                  dense_linear_macs_per_token_including_head=12*(4*768**2+2*768*3072)+50272*768)
    cc = static_cost(record, 2304, False)
    channel = static_cost(record, 2688, True)
    assert cc['dense_linear_tiles'] == 7542
    assert cc['whole_linear_tiles'] == channel['whole_linear_tiles'] == 7110
    assert cc['group_aligned_linear_tiles'] == 7182
    wider = static_cost(record, 2880, True)
    assert wider['whole_linear_tiles'] == 7398
    smallest = static_cost(record, 2976, True)
    assert smallest['whole_linear_tiles'] == 7542
    assert smallest['whole_linear_mac_saving_percent'] > 0
    record['dense_linear_macs_per_token_including_head'] += 1
    with pytest.raises(ValueError, match='inventory'):
        static_cost(record, 2304, False)

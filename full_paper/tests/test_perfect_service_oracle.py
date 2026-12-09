import copy
from hardware.generation_cost_core import profile
from validation.main_cost_layout import generation_work
from validation.perfect_service_oracle import perfect_service_layout


def test_dense_work_and_input_layout_are_unchanged():
    layout = {'ops': [profile('0.fc2', 128, 256), profile('lm_head', 129, 128)],
              'heads': [2], 'last_block': 0, 'decoder_tiles': 2, 'all_linear_tiles': 4}
    before = copy.deepcopy(layout)
    oracle = perfect_service_layout(layout)
    assert layout == before
    assert oracle['ops'] == layout['ops']
    for kind in ['prefill', 'decode']:
        kw = dict(kind=kind, length=128, bandwidth=64, cluster=8)
        assert generation_work(oracle, **kw) == generation_work(layout, **kw)


def test_free_selection_preserves_tiles_heads_and_common_work():
    groups = [[j, j + 129] for j in range(129)]
    layout = {'ops': [profile('0.fc2', 192, 258, groups), profile('lm_head', 129, 128)],
              'heads': [2, 1], 'last_block': 1, 'decoder_tiles': 4, 'all_linear_tiles': 6}
    oracle = perfect_service_layout(layout)
    assert oracle['ops'][0] == profile('0.fc2', 192, 129)
    assert oracle['ops'][1] == layout['ops'][1]
    for key in ['heads', 'last_block', 'decoder_tiles', 'all_linear_tiles']:
        assert oracle[key] == layout[key]
    for kind in ['prefill', 'decode']:
        for bandwidth in [64, 128, 256]:
            kw = dict(kind=kind, length=128, bandwidth=bandwidth, cluster=8)
            old, new = generation_work(layout, **kw), generation_work(oracle, **kw)
            assert new['cycles'] < old['cycles']
            assert new['dynamic_attention_cycles'] == old['dynamic_attention_cycles']
            assert new['kv_cache_fp16_words'] == old['kv_cache_fp16_words']

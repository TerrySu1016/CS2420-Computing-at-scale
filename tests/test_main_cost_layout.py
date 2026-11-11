import copy
import pytest
from hardware.generation_cost_core import profile, cost, tail_correction, attention_head
from validation.main_cost_layout import build_layout, generation_work


def sample():
    config = {'hidden_size': 128, 'word_embed_proj_dim': 64, 'num_hidden_layers': 2,
              'num_attention_heads': 2, 'ffn_dim': 256, 'vocab_size': 130}
    shapes = {}
    for i, (width, heads) in enumerate([(256, 2), (128, 1)]):
        shapes.update({f'{i}.fc1': [width, 128], f'{i}.fc2': [128, width],
            **{f'{i}.self_attn.{name}_proj': [heads * 64, 128] for name in ['q', 'k', 'v']},
            f'{i}.self_attn.out_proj': [128, heads * 64]})
    return config, shapes


def test_unequal_embedding_and_remaining_heads_are_charged():
    config, shapes = sample()
    layout = build_layout(config, shapes, {}, [2, 1])
    by_name = {o['key']: o for o in layout['ops']}
    assert [by_name['project_in']['m'], by_name['project_in']['n']] == [128, 64]
    assert [by_name['project_out']['m'], by_name['project_out']['n']] == [64, 128]
    assert [by_name['lm_head']['m'], by_name['lm_head']['n']] == [130, 64]
    for kind, tokens in [('prefill', 128), ('decode', 1)]:
        result = generation_work(layout, kind=kind, length=128, bandwidth=128, cluster=4)
        expected = (cost(layout['ops'], tokens, 128, 4)['cycles']
                    + tail_correction(layout['ops'], 1, tokens, 128, 4, True)
                    + 2 * attention_head(128, tokens, 128, 4) + attention_head(128, 1, 128, 4))
        assert result['cycles'] == expected
        assert result['kv_cache_fp16_words'] == 2 * 128 * 64 * 3
    assert layout['all_linear_tiles'] == layout['decoder_tiles'] + 4


def test_compacted_producer_and_attention_shapes_must_agree():
    config, shapes = sample()
    for key, bad in [('0.fc2', [128, 128]), ('1.self_attn.v_proj', [128, 128])]:
        changed = copy.deepcopy(shapes)
        changed[key] = bad
        with pytest.raises(ValueError, match='inconsistent'):
            build_layout(config, changed, {}, [2, 1])


def test_group_maps_count_packed_columns_and_all_live_candidates():
    config, shapes = sample()
    partition = [[j, j + 128] for j in range(128)]
    dense = build_layout(config, shapes, {}, [2, 1])
    packed = build_layout(config, shapes, {'0.fc2': partition}, [2, 1])
    assert packed['decoder_tiles'] == dense['decoder_tiles'] - 1
    op = next(o for o in packed['ops'] if o['key'] == '0.fc2')
    assert len(op['chunks']) == 1 and sum(op['chunks'][0]['arities']) == 256
    assert op['chunks'][0]['mapped']
    with pytest.raises(ValueError, match='partition'):
        build_layout(config, shapes, {'0.fc2': partition[:-1]}, [2, 1])
    with pytest.raises(ValueError, match='partition'):
        build_layout(config, shapes, {'0.fc2': partition + [partition[0]]}, [2, 1])

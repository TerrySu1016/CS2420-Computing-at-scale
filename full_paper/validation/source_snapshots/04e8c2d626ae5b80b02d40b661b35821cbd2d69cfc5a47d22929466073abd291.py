"""Validate deployed OPT shapes and build the common generation-cost layout."""
import math
from hardware.generation_cost_core import profile, cost, tail_correction, attention_head


def build_layout(config, shapes, groups, heads):
    hidden = config['hidden_size']
    embedding = config.get('word_embed_proj_dim', hidden)
    layers = config['num_hidden_layers']
    head_dim = hidden // config['num_attention_heads']
    if head_dim != 64 or len(heads) != layers:
        raise ValueError('The declared OPT contract requires 64-dimensional heads')
    if hidden % config['num_attention_heads']:
        raise ValueError('Invalid attention shape')
    expected_keys = set()
    for index, count in enumerate(heads):
        if not isinstance(count, int) or not 1 <= count <= config['num_attention_heads']:
            raise ValueError('Invalid remaining head count')
        prefix = str(index) + '.'
        width = shapes[prefix + 'fc1'][0]
        if not 1 <= width <= config['ffn_dim']:
            raise ValueError('Invalid FFN width')
        expected = {prefix + 'fc1': [width, hidden], prefix + 'fc2': [hidden, width],
                    **{prefix + 'self_attn.' + n + '_proj': [64 * count, hidden] for n in ['q', 'k', 'v']},
                    prefix + 'self_attn.out_proj': [hidden, 64 * count]}
        if any(list(shapes[key]) != value for key, value in expected.items()):
            raise ValueError('Head or FFN producer/consumer shapes are inconsistent')
        expected_keys.update(expected)
    if set(shapes) != expected_keys or not set(groups).issubset(shapes):
        raise ValueError('Unexpected decoder operator or group map')
    for key, partition in groups.items():
        n = shapes[key][1]
        if (not partition or any(len(g) not in [1, 2] for g in partition)
                or sorted(j for g in partition for j in g) != list(range(n))):
            raise ValueError('Expected a complete disjoint one/two-input partition')
    ops = [profile(key, *shape, groups.get(key)) for key, shape in shapes.items()]
    decoder_tiles = sum(math.ceil(op['m'] / 128) * len(op['chunks']) for op in ops)
    if embedding != hidden:
        ops += [profile('project_in', hidden, embedding), profile('project_out', embedding, hidden)]
    ops.append(profile('lm_head', config['vocab_size'], embedding))
    return {'ops': ops, 'heads': list(heads), 'last_block': layers - 1,
            'decoder_tiles': decoder_tiles,
            'all_linear_tiles': sum(math.ceil(op['m'] / 128) * len(op['chunks']) for op in ops)}


def generation_work(layout, *, kind, length, bandwidth, cluster):
    if kind not in ['prefill', 'decode'] or length < 1 or bandwidth < 1 or cluster not in [1, 4, 8]:
        raise ValueError('Unsupported workload or broadcast cluster')
    tokens = length if kind == 'prefill' else 1
    ops = layout['ops']
    linear = cost(ops, tokens, bandwidth, cluster)
    tail = tail_correction(ops, layout['last_block'], tokens, bandwidth, cluster, True)
    dynamic = sum(h * attention_head(length, 1 if i == layout['last_block'] else tokens, bandwidth, cluster)
                  for i, h in enumerate(layout['heads']))
    return {'cycles': linear['cycles'] + tail + dynamic,
            'linear_cycles_before_final_query_correction': linear['cycles'],
            'final_query_correction': tail, 'dynamic_attention_cycles': dynamic,
            'kv_cache_fp16_words': 2 * length * 64 * sum(layout['heads'])}

"""Three-of-four LM packing on independent two-choice systolic lanes.

This is a bounded schedule model, not a physical implementation or simulator of
an entire language model. Repeated candidate values are charged on every lane.
"""
from collections import Counter
from functools import lru_cache
import math
import numpy as np

from hardware.cc_systolic_replay import periodic_cost, projection_cost


def pack_three_of_four(weight, keep, groups):
    """Expand each four-column group into three overlapping two-choice lanes."""
    weight = np.asarray(weight)
    if weight.dtype != np.float16:
        raise ValueError('This endpoint audit requires FP16 stored weights')
    keep = np.asarray(keep, dtype=bool)
    groups = np.asarray(groups, dtype=np.int64)
    rows, columns = weight.shape
    if (keep.shape != weight.shape or columns % 4 or
            groups.shape != (columns // 4, 4) or
            not np.array_equal(np.sort(groups.ravel()), np.arange(columns))):
        raise ValueError('Expected a complete four-column partition')
    if np.any(weight[~keep] != 0):
        raise ValueError('Nonzero outside the declared support')
    support = keep[:, groups]
    if not np.all(support.sum(-1) == 3):
        raise ValueError('Each row/group must retain exactly three weights')
    deleted = (~support).argmax(-1)
    lane = np.arange(3)
    flags = (deleted[..., None] <= lane).astype(np.int64)
    indices = lane + flags
    packed = np.take_along_axis(weight[:, groups], indices, axis=-1)
    restored = np.zeros((rows, len(groups), 4), dtype=weight.dtype)
    np.put_along_axis(restored, indices, packed, axis=-1)
    restored_flat = np.zeros_like(weight)
    restored_flat[:, groups.ravel()] = restored.reshape(rows, columns)
    # Stored masked zeros are also required to round-trip bit for bit.
    if not np.array_equal(restored_flat.view(np.uint16), weight.view(np.uint16)):
        raise ValueError('FP16 weight bit pattern changed')
    pairs = [[int(group[j]), int(group[j+1])] for group in groups for j in range(3)]
    return packed.reshape(rows, -1), flags.reshape(rows, -1), pairs


@lru_cache(maxsize=128)
def three_of_four_cost(rows, inputs, tokens, config):
    """Keep complete three-lane groups inside each physical array tile.

    A 128-column array uses 42 groups / 126 lanes. Six input word deliveries
    per original group are counted, rather than assuming four-word reuse.
    """
    if inputs % 4 or min(rows, inputs, tokens) < 1 or config.columns < 3:
        raise ValueError('Invalid three-of-four projection')
    groups_per_tile = config.columns // 3
    row_tiles = math.ceil(rows / config.rows)
    groups = inputs // 4
    totals, intervals = Counter(), Counter()
    for first in range(0, groups, groups_per_tile):
        count = min(groups_per_tile, groups-first)
        active = 3*count
        timing = periodic_cost((2,)*active + (0,)*(config.columns-active), tokens, config)
        values = config.rows*config.columns
        # Match the existing alpha-2 tile: one selector bit per PE (including
        # padding), two arity bits per column, four logical addresses per group.
        # The compact two-bit deletion decoder is NOT assumed in this cost.
        metadata = values + 2*config.columns + 4*count*max(1, (inputs-1).bit_length())
        transport = math.ceil((values*config.value_bits+metadata) /
                              (config.load_words*config.value_bits))
        installation = config.rows
        entry = dict(tile_count=1, compute_cycles=timing['compute_cycles'],
                     transport_cycles=transport, install_cycles=installation,
                     cold_cycles=transport+installation+timing['compute_cycles'],
                     weight_payload_bits=values*config.value_bits, metadata_bits=metadata,
                     activation_words=timing['activation_words'],
                     partial_read_words=timing['partial_read_words'],
                     partial_write_words=timing['partial_write_words'],
                     issued_pe_slots=tokens*values)
        for key, value in entry.items():
            totals[key] += row_tiles*value
        intervals[str(timing['initiation_interval'])] += row_tiles
    totals['useful_macs'] = tokens*rows*(inputs//4)*3
    return dict(totals, issue_interval_tile_counts=dict(intervals))


@lru_cache(maxsize=128)
def dense_cost(rows, inputs, tokens, config):
    return projection_cost(rows, inputs, None, tokens, config)


def model_cost(record, method, tokens, config):
    """OPT linear operators including vocabulary head at every evaluated token.

    Attention QK/AV, nonlinear operators and off-chip traffic are excluded.
    Channel baselines receive both producer and consumer compaction credit.
    """
    m = record['model']
    if m['model_id'] != 'facebook/opt-1.3b' or m['gated']:
        raise ValueError('Only the frozen OPT-1.3B endpoint is supported')
    h, f, layers = m['hidden_size'], m['intermediate_size'], m['layers']
    linear_count = record['dense_linear_macs_per_token_including_head']
    head_weights = linear_count - layers*(4*h*h + 2*h*f)
    if head_weights <= 0 or head_weights % h:
        raise ValueError('Cannot reconcile the vocabulary head')
    head_rows = head_weights//h
    details = record['methods']['nm_ria_lsa_ls' if method == 'dense' else method]['layers']
    if len(details) != layers or [d['index'] for d in details] != list(range(layers)):
        raise ValueError('Missing or reordered endpoint layers')
    totals, components = Counter(), {}
    def add(name, entry, copies=1):
        target = components.setdefault(name, Counter())
        for key, value in entry.items():
            if isinstance(value, int) and not key.startswith(('logical_', 'physical_')):
                target[key] += copies*value
                totals[key] += copies*value
    add('attention_linear', dense_cost(h,h,tokens,config), 4*layers)
    add('vocabulary_head', dense_cost(head_rows,h,tokens,config))
    for d in details:
        if d['shape'] != [h,f]:
            raise ValueError('Endpoint shape changed')
        retained = f
        if method.startswith('channel_'):
            removed = d['removed_columns']
            retained = d['retained_per_row']
            if (len(set(removed)) != f-retained or min(removed) < 0 or max(removed) >= f):
                raise ValueError('Invalid coupled channel compaction')
        add('fc1', dense_cost(retained,h,tokens,config))
        if method == 'nm_ria_lsa_ls':
            g = np.asarray(d['candidate_blocks'])
            if (g.shape != (f//4,4) or d['retained_per_row'] != 3*f//4 or
                    not np.array_equal(np.sort(g.ravel()),np.arange(f))):
                raise ValueError('Endpoint does not use the frozen three-of-four format')
            add('fc2', three_of_four_cost(h,f,tokens,config))
        else:
            add('fc2', dense_cost(h,retained,tokens,config))
    expected = tokens*linear_count
    if method == 'nm_ria_lsa_ls':
        expected -= tokens*layers*h*f//4
    elif method.startswith('channel_'):
        expected -= tokens*sum(2*h*(f-d['retained_per_row']) for d in details)
    if totals['useful_macs'] != expected:
        raise AssertionError('Linear MAC accounting failed')
    return dict(totals, components={k:dict(v) for k,v in components.items()},
                vocabulary_rows=head_rows)

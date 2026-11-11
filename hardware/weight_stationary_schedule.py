"""Executable scalar-cycle indexing model; not a physical or FP timing model.

Weights are stationary. Candidate activations travel upward (row index grows),
and partial sums travel right. A PE consumes one aligned token per active cycle.
Each column's candidate lanes are delivered together. External issue bandwidth
is explicitly limited; internal vertical lanes remain provisioned in hardware.
"""
import math
import numpy as np


def input_calendar(arities, tokens, initiation_interval):
    arities = np.asarray(arities, dtype=np.int64)
    assert tokens >= 1 and initiation_interval >= 1 and len(arities) >= 1
    demand = np.zeros((tokens-1)*initiation_interval+len(arities), dtype=np.int64)
    for c, arity in enumerate(arities):
        demand[c:c+tokens*initiation_interval:initiation_interval] += arity
    return demand


def schedule_cost(arities, rows, tokens, input_words_per_cycle):
    assert rows >= 1 and input_words_per_cycle >= max(arities)
    for interval in range(1, len(arities)+1):
        demand = input_calendar(arities, tokens, interval)
        if int(demand.max()) <= input_words_per_cycle:
            break
    else:
        raise RuntimeError('No feasible issue interval')
    return {'initiation_interval': interval, 'peak_input_words_per_cycle': int(demand.max()),
            'activation_words': int(demand.sum()),
            'compute_cycles': (tokens-1)*interval+rows+len(arities)-1,
            'required_internal_candidate_lanes': sum(arities)}


def pack_matrix(weight, groups, keep):
    weight = np.asarray(weight); keep = np.asarray(keep, dtype=bool)
    if weight.shape != keep.shape or np.any(weight[~keep] != 0):
        raise ValueError('Invalid weight support')
    flat = [int(j) for g in groups for j in g]
    if sorted(flat) != list(range(weight.shape[1])):
        raise ValueError('Groups must partition the input dimension')
    selected = np.empty((len(weight), len(groups)), dtype=np.int64)
    packed = np.empty((len(weight), len(groups)), dtype=weight.dtype)
    for c, group in enumerate(groups):
        support = keep[:, group]
        if np.any(support.sum(axis=1) != 1):
            raise ValueError('Exactly one selected slot per row/group is required')
        selected[:, c] = support.argmax(axis=1)
        packed[:, c] = weight[np.arange(len(weight)), np.asarray(group)[selected[:, c]]]
    return packed, selected


def execute(packed, selections, groups, inputs, input_words_per_cycle):
    """Advance PE/link registers and assert token alignment on every multiply.

    Uses FP64 arithmetic to isolate mapping/scheduling from numeric hardware.
    Bias and inter-tile accumulation are outside this individual-tile function.
    """
    packed = np.asarray(packed, dtype=np.float64)
    inputs = np.asarray(inputs, dtype=np.float64)
    rows, cols = packed.shape; tokens = len(inputs)
    assert selections.shape == packed.shape and len(groups) == cols
    cost = schedule_cost([len(g) for g in groups], rows, tokens, input_words_per_cycle)
    interval = cost['initiation_interval']
    alpha = max(map(len, groups))
    lanes = np.zeros((rows, cols, alpha)); labels = np.full((rows, cols), -1, dtype=int)
    sums = np.zeros((rows, cols)); sum_labels = np.full((rows, cols), -1, dtype=int)
    output = np.full((tokens, rows), np.nan); multiplies = 0
    actual_peak = 0
    for cycle in range(cost['compute_cycles']):
        incoming = np.zeros_like(lanes); ids = np.full_like(labels, -1)
        incoming[1:] = lanes[:-1]; ids[1:] = labels[:-1]
        reads = 0
        for c, group in enumerate(groups):
            age = cycle-c
            if age >= 0 and age % interval == 0 and age//interval < tokens:
                token = age//interval
                incoming[0, c, :len(group)] = inputs[token, group]
                ids[0, c] = token; reads += len(group)
        assert reads <= input_words_per_cycle
        actual_peak = max(actual_peak, reads)
        left = np.zeros_like(sums); left_ids = np.full_like(sum_labels, -1)
        left[:, 1:] = sums[:, :-1]; left_ids[:, 1:] = sum_labels[:, :-1]
        left_ids[:, 0] = ids[:, 0]
        active = ids >= 0
        assert np.array_equal(ids, left_ids), 'Activation and partial sum token misalignment'
        chosen = np.take_along_axis(incoming, selections[..., None], axis=2)[..., 0]
        new_sums = np.where(active, left+packed*chosen, 0.)
        for r in np.flatnonzero(active[:, -1]):
            token = ids[r, -1]
            assert np.isnan(output[token, r]), 'Duplicate output'
            output[token, r] = new_sums[r, -1]
        multiplies += int(active.sum())
        lanes, labels, sums, sum_labels = incoming, ids, new_sums, ids.copy()
    assert np.isfinite(output).all() and multiplies == tokens*rows*cols
    assert actual_peak == cost['peak_input_words_per_cycle']
    return output, {**cost, 'multiply_accumulates': multiplies, 'token_alignment_verified': True}


def preload_cycles(rows, arities, original_inputs, weight_words_per_cycle, mapped=None):
    """Serial weight + packed selector + group-map preload, 16-bit words.

    Singleton natural-order direct tiles need no group map. A packed tile
    charges an index per delivered candidate and log2(arity) bits per PE.
    This is a serialization model, not an SRAM implementation measurement.
    """
    values = rows*len(arities)
    packed = any(a > 1 for a in arities) if mapped is None else mapped
    selector_bits = rows*sum(math.ceil(math.log2(a)) for a in arities)
    map_bits = sum(arities)*math.ceil(math.log2(original_inputs)) if packed else 0
    metadata_words = math.ceil((selector_bits+map_bits)/16)
    return {'weight_words': values, 'metadata_words': metadata_words,
            'preload_cycles': math.ceil((values+metadata_words)/weight_words_per_cycle)}

"""Fixed-array cold-cycle model and saved-weight RTL vectors, not silicon timing."""
from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
import math
import numpy as np

from hardware.weight_stationary_schedule import input_calendar
from hardware.fma_vectors import fma_bits


@dataclass(frozen=True)
class ArrayConfig:
    rows: int = 128
    columns: int = 128
    input_words: int = 128
    partial_words: int = 128
    load_words: int = 128
    value_bits: int = 32

    def __post_init__(self):
        if min(asdict(self).values()) < 1:
            raise ValueError('Array dimensions and interfaces must be positive')


@lru_cache(maxsize=8192)
def periodic_cost(arities, tokens, config):
    """Explicit calendars include zero-input padded columns and full padded rows."""
    if (tokens < 1 or len(arities) != config.columns or
            min(arities) < 0 or max(arities) > 2 or not any(arities)):
        raise ValueError('Invalid token count or physical-column arities')
    if max(arities) > config.input_words:
        raise ValueError('One candidate bundle exceeds the input interface')
    for ii in range(1, max(config.rows, config.columns) + 1):
        inputs = input_calendar(arities, tokens, ii)
        partials = input_calendar([1] * config.rows, tokens, ii)
        if inputs.max() <= config.input_words and partials.max() <= config.partial_words:
            break
    else:
        raise AssertionError('No feasible periodic issue')
    return dict(initiation_interval=ii,
                compute_cycles=(tokens-1)*ii + config.rows + config.columns - 1,
                activation_words=int(inputs.sum()),
                partial_read_words=int(partials.sum()),
                partial_write_words=int(partials.sum()),
                peak_input_words=int(inputs.max()), peak_partial_words=int(partials.max()))


def projection_cost(output_rows, original_inputs, groups, tokens, config, cc=False):
    """Transport payload, install weights, then compute; all phases serialized."""
    if min(output_rows, original_inputs, tokens) < 1:
        raise ValueError('Projection dimensions must be positive')
    if groups is None:
        groups = [[j] for j in range(original_inputs)]
    flat = [int(j) for group in groups for j in group]
    if sorted(flat) != list(range(original_inputs)):
        raise ValueError('Groups must partition the compact projection input')
    if any(not 1 <= len(g) <= (2 if cc else 1) for g in groups):
        raise ValueError('Unsupported fan-in for this mode')
    totals = Counter()
    intervals = Counter()
    row_tiles = math.ceil(output_rows / config.rows)
    for begin in range(0, len(groups), config.columns):
        chunk = groups[begin:begin+config.columns]
        arities = tuple(map(len, chunk)) + (0,) * (config.columns-len(chunk))
        timing = periodic_cost(arities, tokens, config)
        # All installed PE slots are transferred, including padding zeros.
        values = config.rows * config.columns
        indices = sum(arities) * max(1, (original_inputs-1).bit_length()) if cc else 0
        metadata_bits = (values + 2*config.columns + indices) if cc else 0
        transport = math.ceil((values*config.value_bits + metadata_bits) /
                              (config.load_words*config.value_bits))
        install = config.rows
        per_tile = dict(tile_count=1, compute_cycles=timing['compute_cycles'],
                        transport_cycles=transport, install_cycles=install,
                        cold_cycles=transport+install+timing['compute_cycles'],
                        weight_payload_bits=values*config.value_bits,
                        metadata_bits=metadata_bits,
                        activation_words=timing['activation_words'],
                        partial_read_words=timing['partial_read_words'],
                        partial_write_words=timing['partial_write_words'],
                        issued_pe_slots=tokens*values)
        for key, value in per_tile.items():
            totals[key] += row_tiles * value
        intervals[str(timing['initiation_interval'])] += row_tiles
    totals['useful_macs'] = tokens * output_rows * len(groups)
    return dict(totals, issue_interval_tile_counts=dict(intervals),
                logical_output_rows=output_rows, logical_input_columns=original_inputs,
                physical_columns=len(groups))


def rtl_case(weight, selections, groups, inputs, initial_bits, interval=1, alpha=None):
    """Generate one real-data 8x4 two-candidate tile's exact bit-level trace.

    Padding a singleton candidate duplicates its input for the alpha-2 RTL.
    This trace verifies links and arithmetic, not the external bandwidth model.
    """
    rows, cols = weight.shape
    alpha = max(map(len, groups)) if alpha is None else alpha
    if (alpha not in (1, 2) or max(map(len, groups)) > alpha or
            selections.shape != weight.shape or interval < 1):
        raise ValueError('Unsupported RTL layout')
    w = np.asarray(weight, dtype=np.float16).view(np.uint16)
    x = np.asarray(inputs, dtype=np.float16).view(np.uint16)
    if not (np.isfinite(np.asarray(weight, dtype=np.float16)).all() and
            np.isfinite(np.asarray(inputs, dtype=np.float16)).all()):
        raise ValueError('Nonfinite FP16 conversion in saved-activation smoke test')
    expected = np.asarray(initial_bits, dtype=np.uint32).copy()
    if expected.shape != (len(x), rows):
        raise ValueError('Invalid partial-sum shape')
    candidate = []
    for n in range(len(x)):
        candidate.append([[int(x[n, g[min(a, len(g)-1)]]) for a in range(alpha)] for g in groups])
        for r in range(rows):
            for c in range(cols):
                expected[n, r] = fma_bits(candidate[n][c][int(selections[r, c])],
                                          int(w[r, c]), int(expected[n, r]))
    def bits(values, width):
        return sum(int(value) << (i*width) for i, value in enumerate(values))
    lines = []
    def emit(*values):
        lines.append(' '.join(format(int(v), 'x') for v in values))
    emit(1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    for r in reversed(range(rows)):
        emit(0, 1, bits(w[r], 16), bits(selections[r], 1), 0, 0, 0, 0, 0, 0, 0)
    forwarded = 0
    for cycle in range((len(x)-1)*interval + rows + cols + 2):
        def token(age):
            return age//interval if age >= 0 and age % interval == 0 and age//interval < len(x) else None
        bottom, bv, top, tv, left, rv, right = [], [], [], [], [], [], []
        for c in range(cols):
            n = token(cycle-c)
            bv.append(n is not None)
            bottom.extend(candidate[n][c] if n is not None else [0]*alpha)
            n = token(cycle-c-rows+1)
            tv.append(n is not None)
            top.extend(candidate[n][c] if n is not None else [0]*alpha)
            forwarded += alpha * (n is not None)
        for r in range(rows):
            n = token(cycle-r)
            left.append(int(initial_bits[n, r]) if n is not None else 0)
            n = token(cycle-r-cols+1)
            rv.append(n is not None)
            right.append(int(expected[n, r]) if n is not None else 0)
        emit(0, 0, 0, 0, bits(bv, 1), bits(bottom, 16), bits(left, 32),
             bits(rv, 1), bits(right, 32), bits(tv, 1), bits(top, 16))
    return lines, expected, dict(alpha=alpha, cycles=len(lines),
                                 checked_fp32_outputs=len(x)*rows,
                                 checked_forwarded_fp16_words=forwarded)

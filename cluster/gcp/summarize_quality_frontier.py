"""Replay discrete quality/work frontiers; never interpolate unevaluated models."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from ccpack.nm_assignment import CONTROLS
from cluster.gcp.summarize_matched_work import compare
from cluster.gcp.summarize_scale import DATASETS, losses

LIMITS = (1, 3, 5, 10)


def static_cost(reference, retained, coupled):
    """Count OPT matrix tiles including the unchanged attention and vocabulary head."""
    spec = reference['model']
    d, f, n = spec['hidden_size'], spec['intermediate_size'], spec['layers']
    if spec['family'] != 'opt' or f != 4*d or d % 128:
        raise ValueError('Unsupported architecture for this audited tile formula')
    dense_macs = reference['dense_linear_macs_per_token_including_head']
    vocabulary, remainder = divmod(dense_macs - n*(4*d*d + 2*d*f), d)
    if remainder or vocabulary != 50272:
        raise ValueError('Dense linear inventory does not match the pinned OPT architecture')
    tile = lambda rows, cols: math.ceil(rows/128)*math.ceil(cols/128)
    unchanged = n*4*tile(d, d) + tile(vocabulary, d)
    dense_tiles = unchanged + n*2*tile(d, f)
    producer = retained if coupled else f
    tiles = unchanged + n*(tile(producer, d) + tile(d, retained))
    # A full 3-lane group cannot divide a 128-column tile. The primary packed
    # count allows groups to straddle tile boundaries. A conservative alternative
    # reserves 42 complete groups (126 lanes) per CC FC2 tile.
    aligned_tiles = (unchanged+n*(tile(f,d)+math.ceil(d/128)*math.ceil((f//4)/42))
                     if not coupled else tiles)
    saved_macs = n*d*(2*f - producer - retained)
    # FP16/BF16 payload only: two deletion-index bits per four FC2 entries.
    # The column permutation can be folded into the FFN producer ordering;
    # compiler descriptors, biases, padding and dynamic traffic are separate.
    selector_bits = 0 if coupled else n*d*(f//4)*2
    payload_bits = 16*(dense_macs-saved_macs) + selector_bits
    return dict(whole_linear_tiles=tiles, dense_linear_tiles=dense_tiles,
                group_aligned_linear_tiles=aligned_tiles,
                whole_linear_tile_saving_percent=100*(1-tiles/dense_tiles),
                whole_linear_mac_saving_percent=100*saved_macs/dense_macs,
                selector_bits=selector_bits, linear_payload_bits=payload_bits,
                linear_payload_saving_percent=100*(1-payload_bits/(16*dense_macs)))


def analyze(cc, channel, frontier):
    # Audits the original width-8 point, including exact per-layer covariances.
    compare(cc, channel)
    if frontier['status'] != 'completed' or frontier['model'] != cc['model']:
        raise ValueError('Completed matching frontier checkpoint required')
    if frontier['source_sha256'] != cc['source_sha256'] or frontier['data'] != cc['data']:
        raise ValueError('Source/calibration/evaluation identities differ')
    config = frontier['config']
    if tuple(config[k] for k in ('seed', 'samples', 'length', 'dtype', 'widths', 'smoke')) != (11, 128, 2048, 'float16', [16, 32], False):
        raise ValueError('Frontier protocol mismatch')
    dense = {d: losses(cc['dense'][d]) for d in DATASETS}
    for dataset in DATASETS:
        if not np.allclose(dense[dataset], losses(frontier['dense'][dataset]), rtol=0, atol=1e-5):
            raise ValueError('Dense numerical references differ')
    points = []
    f = cc['model']['intermediate_size']

    def add(method, entry, retained, coupled):
        relative = {}
        for dataset in DATASETS:
            values = losses(entry['compressed'][dataset])
            if values.shape != dense[dataset].shape:
                raise ValueError('Unpaired evaluation windows')
            relative[dataset] = 100*math.expm1(float((values-dense[dataset]).mean()))
        points.append(dict(model=cc['model']['model_id'], method=method,
                           coupled_channel=coupled, retained_fc2_columns=retained,
                           dense_relative_ppl_percent=relative,
                           **static_cost(cc, retained, coupled)))

    add('channel_obs_w8_ls', channel, 7*f//8, True)
    reference_layers = channel['layers']
    for width in (16, 32):
        method = f'channel_obs_w{width}_ls'
        entry = frontier['methods'][method]
        if entry['status'] != 'completed' or len(entry['layers']) != len(reference_layers):
            raise ValueError('Incomplete structural endpoint')
        for original, layer in zip(reference_layers, entry['layers']):
            if any(layer[k] != original[k] for k in ('index', 'shape', 'input_tokens', 'covariance_sha256')):
                raise ValueError('Layer calibration identities differ')
            if layer['fits'] != 1 or layer['width'] != width or len(set(layer['removed_columns'])) != f//width:
                raise ValueError('Wrong support or fitting budget')
            if layer['retained_per_row'] != f-f//width:
                raise ValueError('Wrong channel count')
        add(method, entry, f-f//width, True)
    for method in CONTROLS:
        add(method, cc['methods'][method], 3*f//4, False)

    gates = []
    dense_tiles = points[0]['dense_linear_tiles']
    for limit in LIMITS:
        feasible = [p for p in points if max(p['dense_relative_ppl_percent'].values()) <= limit]
        channel_points = [p for p in feasible if p['coupled_channel']]
        # Dense is always a feasible structural fallback; never invent an unrun point.
        control = min(channel_points, key=lambda p:p['whole_linear_tiles']) if channel_points else None
        control_tiles = control['whole_linear_tiles'] if control else dense_tiles
        for point in [p for p in points if not p['coupled_channel']]:
            passed = point in feasible
            gates.append(dict(model=point['model'], limit_percent=limit, cc_method=point['method'],
                cc_quality_passed=passed,
                structural_method=control['method'] if control else 'dense_fallback',
                structural_tiles=control_tiles, cc_tiles=point['whole_linear_tiles'],
                static_tile_ratio_cc_over_structural=(point['whole_linear_tiles']/control_tiles if passed else None),
                group_aligned_tile_ratio=(point['group_aligned_linear_tiles']/control_tiles if passed else None),
                max_extra_cc_whole_work_fraction=(control_tiles/point['whole_linear_tiles']-1 if passed else None)))
    return points, gates


def main():
    parser = argparse.ArgumentParser()
    for name in ('cc', 'channel', 'frontier'):
        parser.add_argument('--'+name, nargs='+', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if len({len(args.cc), len(args.channel), len(args.frontier)}) != 1:
        parser.error('Supply one record of every type per model')
    points, gates, evidence = [], [], {}
    auxiliary = None
    for paths in zip(args.cc, args.channel, args.frontier):
        records = [json.loads(Path(x).read_text()) for x in paths]
        hashes = set(records[2]['auxiliary_source_sha256'].values())
        if len(hashes) != 1 or (auxiliary is not None and hashes != auxiliary):
            raise ValueError('Frontier constructor changed across checkpoints')
        auxiliary = hashes
        p, g = analyze(*records)
        if any(row['model'] == p[0]['model'] for row in points):
            raise ValueError('Duplicate model: do not select among attempts')
        points.extend(p)
        gates.extend(g)
        evidence.update({Path(x).as_posix():hashlib.sha256(Path(x).read_bytes()).hexdigest() for x in paths})
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output/'summary.json').write_text(json.dumps(dict(points=points, quality_gates=gates,
        evidence_sha256=evidence, thresholds_percent=LIMITS, independent_confirmation=False,
        hardware_speedup_measured=False), indent=2)+'\n')
    lines = ['# Observed quality versus static work', '',
        'Development, one calibration seed. All three observed structural budgets are shown;',
        'the producer is compacted algebraically and receives full work credit. CC retains',
        '75% of FC2 while other matrices remain dense. Token/source/covariance identities',
        'and dense window losses are audited before joining records.', '',
        '| Model | Method | WT PPL change | C4 PPL change | Whole-linear tile saving | Whole-linear MAC saving | Linear payload saving, including selectors |',
        '|---|---|---:|---:|---:|---:|---:|']
    for p in points:
        a, b = (p['dense_relative_ppl_percent'][d] for d in DATASETS)
        lines.append(f'| {p["model"]} | {p["method"]} | {a:+.3f}% | {b:+.3f}% | '
                     f'{p["whole_linear_tile_saving_percent"]:.3f}% | {p["whole_linear_mac_saving_percent"]:.3f}% | '
                     f'{p["linear_payload_saving_percent"]:.3f}% |')
    lines += ['', '## Frozen quality limits applied to both datasets', '',
        'Choose the least-work *observed* structural endpoint satisfying each declared limit.',
        'When none passes, use the evaluated dense model. This is a sparse sampled frontier,',
        'not a claim about the optimal channel method/budget. No interpolation is evaluated.', '',
        '| Model | Limit | CC control | CC passes | Structural comparator | CC/static work ratio | Allowable added CC work |',
        '|---|---:|---|---|---|---:|---:|']
    for g in gates:
        ratio = f'{g["static_tile_ratio_cc_over_structural"]:.5f}' if g['cc_quality_passed'] else 'ineligible'
        allowance = f'{100*g["max_extra_cc_whole_work_fraction"]:.3f}%' if g['cc_quality_passed'] else 'ineligible'
        lines.append(f'| {g["model"]} | {g["limit_percent"]}% | {g["cc_method"]} | {g["cc_quality_passed"]} | '
                     f'{g["structural_method"]} | {ratio} | {allowance} |')
    lines += ['', 'Allowable added work is structural_tiles / CC_tiles - 1; it is an algebraic',
        'break-even sensitivity, not measured hardware overhead. All linear matrix tile',
        'counts include 128-wide rounding, attention projections and the vocabulary head.',
        'The inventory is per scored token, with a vocabulary projection at every token.',
        'Serving prefill with only a final-token head requires a separate schedule.',
        'They exclude attention score/value products, normalization, activation service,',
        'fill/drain, transfer, selectors, metadata and memory. Neither a latency nor area',
        'ratio is established. A nonlinear executed-cost model can reverse this ranking.', '',
        '### Conservative group-boundary sensitivity', '',
        'The main packed count allows a three-lane group to straddle a 128-column tile.',
        'That implementation needs boundary handling. The post-hoc sensitivity below',
        'instead limits CC output tiles to 42 complete groups / 126 active lanes; other',
        'matrices and structural controls retain 128-column tiles. It changes no models',
        'or quality thresholds and does not certify an input-delivery implementation.', '',
        '| Model | Quality limit | CC control | 126-lane CC / structural tile ratio |',
        '|---|---:|---|---:|']
    for g in gates:
        value=f'{g["group_aligned_tile_ratio"]:.5f}' if g['cc_quality_passed'] else 'ineligible'
        lines.append(f'| {g["model"]} | {g["limit_percent"]}% | {g["cc_method"]} | {value} |')
    lines += ['', 'A full 42-group tile may require 168 distinct 16-bit input words per token.',
        'A straddling 128-lane tile can require 171-172 supported input words, versus',
        '128 for a full direct tile. This capacity/traffic difference must be scheduled;',
        'neither double-input lanes nor shared neighboring inputs make delivery free.', '',
        'The separate payload column counts 16 bits per retained linear weight plus two',
        'selection bits per four original FC2 entries. It includes the vocabulary head',
        'once, excludes biases/nonlinear weights, compiler descriptors and bank padding,',
        'and assumes the static column permutation is folded into producer ordering.',
        'It is ideal stored payload, not measured traffic. At equal MACs, CC has *more*',
        'payload than the coupled channel control because of its selector bits.', '',
        'The same-format Wanda/RIA controls and standard OBS/LS are established components.',
        'A positive table does not establish algorithmic novelty or independent replication.', '']
    (output/'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'models':len(points)//5, 'observed_compressed_points':len(points)}))


if __name__ == '__main__':
    main()

"""Replay complete collision evidence and generate a development report."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from cluster.gcp.collision_scale import METHODS, NAMES, summarize


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def same_numeric_tree(actual, expected):
    if isinstance(actual, dict):
        assert actual.keys() == expected.keys()
        for key in actual:
            same_numeric_tree(actual[key], expected[key])
    elif isinstance(actual, list):
        assert len(actual) == len(expected)
        for a, b in zip(actual, expected):
            same_numeric_tree(a, b)
    elif isinstance(actual, float):
        # Linux and Windows libm differ by one ulp for some expm1 values.
        assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-13)
    else:
        assert actual == expected


def audit(record):
    if record['status'] != 'completed' or set(record['methods']) != set(METHODS):
        raise ValueError('A complete five-method study is required')
    layer_count = record['model']['layers']
    assert record['gradient_updates'] == 0
    assert record['calibration'] == {'seed':11,'samples':128,'length':2048,
                                      'propagation':'method-specific block sequential'}
    expected = {(i, n) for i in range(layer_count) for n in NAMES}
    endpoints = set()
    for name, method in record['methods'].items():
        if method['status'] != 'completed':
            raise ValueError('Unfinished method')
        layers = method['layers']
        if name == 'dense':
            assert not layers
        else:
            assert len(layers) == len(expected)
            assert {(x['block'], x['name']) for x in layers} == expected
            for layer in layers:
                assert len(layer['endpoint_sha256']) == 64
                assert layer['endpoint'] not in endpoints
                endpoints.add(layer['endpoint'])
        for dataset in ('wikitext_validation', 'c4_development'):
            entry = method['evaluation'][dataset]
            values = np.asarray(entry['window_nll'])
            assert values.shape == (32,) and np.isfinite(values).all()
            assert entry['windows'] == 32 and entry['scored_tokens'] == 32*2047
            assert math.isclose(float(values.mean()), entry['nll_nats'], rel_tol=1e-12)
            assert math.isclose(math.exp(float(values.mean())), entry['ppl'], rel_tol=1e-12)
    replay = summarize(record['methods'])
    same_numeric_tree(replay, record['decision'])
    return {'passed': True, 'endpoint_references': len(endpoints), 'evaluation_windows': 5*2*32,
            'decision': replay, 'scope': 'Stored numerical replay and identity references; not a full endpoint payload download audit'}


def corrected_records(records, correction, parents, release):
    """Fail closed on identities before replacing a protocol-specific control."""
    assert correction['status'] == 'completed' and len(correction['records']) == 2
    assert correction['gradient_updates'] == 0
    assert correction['runner_sha256'] == release['files']['runner.py']
    assert correction['source_manifest_sha256'] == records[0]['source_manifest_sha256']
    fixed = copy.deepcopy(records)
    details = []
    for original, record, entry, parent_path in zip(records, fixed, correction['records'], parents):
        assert entry['status'] == 'completed'
        assert entry['parent_record_sha256'] == sha(parent_path)
        parent = json.loads(Path(parent_path).read_text())
        assert parent['model'] == original['model'] == entry['model']
        assert parent['data'] == original['data'] == entry['data']
        assert parent['source_manifest_sha256'] == original['source_manifest_sha256']
        assert entry['dense_reused_without_evaluation'] == original['methods']['dense']['evaluation']
        assert parent['methods']['dense']['evaluation'] == entry['dense_reused_without_evaluation']
        for layer in entry['layers']:
            assert layer['nsamples'] == 128
            assert layer['dead_input_columns'] >= 0
            assert math.isfinite(layer['actual_damping']) and layer['actual_damping'] > 0
            assert len(layer['calibration_h_sha256']) == 64
        record['methods']['sparsegpt_2of4'] = entry
        record['decision'] = summarize(record['methods'])
        details.append(audit(record))
    return fixed, details


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--small', required=True)
    parser.add_argument('--large', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--hardware', required=True)
    parser.add_argument('--correction', required=True)
    parser.add_argument('--correction-parents', nargs=2, required=True)
    parser.add_argument('--correction-release', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    paths = [Path(args.small), Path(args.large)]
    records = [json.loads(p.read_text()) for p in paths]
    audits = [audit(r) for r in records]
    original_records = records
    assert [r['model']['model_id'] for r in records] == ['facebook/opt-125m','facebook/opt-1.3b']
    assert records[0]['source_manifest_sha256'] == records[1]['source_manifest_sha256']
    assert records[0]['source_manifest_sha256'] == sha(output/'deployment_source.json')
    for key in ('calibration_token_sha256', 'used_evaluation_token_sha256', 'data_manifest_sha256'):
        assert records[0]['data'][key] == records[1]['data'][key], key
    correction_path = Path(args.correction)
    correction = json.loads(correction_path.read_text())
    release = json.loads(Path(args.correction_release).read_text())
    records, correction_audits = corrected_records(records, correction, args.correction_parents, release)
    conditional_path = ROOT/'validation/routing_graph/conditional_result.json'
    conditional = json.loads(conditional_path.read_text())
    assert conditional['status'] == 'completed'
    polarity_path = ROOT/'validation/routing_graph/polarity_result.json'
    polarity = json.loads(polarity_path.read_text())
    assert polarity['status'] == 'completed'
    inventory_path = output/'gcs_inventory_audit.json'
    inventory = json.loads(inventory_path.read_text())
    assert inventory['inventory_passed'] and inventory['endpoint_count']==1080
    architecture_path = output/'linear_work_architectures.json'
    architectures = json.loads(architecture_path.read_text(encoding='utf-8-sig'))
    linear_work=[]
    for record,config in zip(records,architectures):
        assert record['model']['model_id']==config['model_id'] and record['model']['revision']==config['revision']
        h,l,v=config['hidden_size'],config['num_hidden_layers'],config['vocab_size']
        assert h==config['word_embed_proj_dim'] and config['ffn_dim']==4*h
        block=12*l*h*h
        head=v*h
        linear_work.append({'model':config['model_id'],'block_linear_macs_per_token':block,
                            'vocabulary_head_macs_per_token':head,
                            'dense_over_coded_linear_work':(block+head)/(block/2+head),
                            'scope':'Analytical MAC count, one vocabulary projection per token; no attention products, tile padding, bandwidth or timing'})
    hardware_path = Path(args.hardware)
    hardware = json.loads(hardware_path.read_text())
    inputs = {str(p):sha(p) for p in [*paths, conditional_path, polarity_path, inventory_path, architecture_path, hardware_path, correction_path,
        *args.correction_parents, args.correction_release]}
    rows = []
    for record in records:
        for dataset in ('wikitext_validation','c4_development'):
            dense = record['methods']['dense']['evaluation'][dataset]['nll_nats']
            for method in METHODS:
                item = record['methods'][method]['evaluation'][dataset]
                rows.append({'model': record['model']['model_id'], 'dataset': dataset, 'method': method,
                    'ppl': item['ppl'], 'delta_nll': item['nll_nats']-dense,
                    'relative_ppl': math.expm1(item['nll_nats']-dense)})
    # Exploratory paired difference of compression penalties on identical tokens.
    trend = []
    rng = np.random.default_rng(8421)
    for dataset in ('wikitext_validation','c4_development'):
        penalties = [np.asarray(r['methods']['coded4']['evaluation'][dataset]['window_nll']) -
                     np.asarray(r['methods']['dense']['evaluation'][dataset]['window_nll']) for r in records]
        delta = penalties[1] - penalties[0]
        interval = np.quantile(delta[rng.integers(0,32,(10000,32))].mean(1),[.025,.975]).tolist()
        trend.append({'dataset':dataset, 'large_minus_small_excess_nll':float(delta.mean()),
                      'paired_ci95':interval, 'role':'Exploratory development contrast; not a population scaling law'})
    summary = {'input_sha256': inputs, 'analysis_source_sha256':sha(__file__),
        'numpy_version':np.__version__, 'original_normalized_control_audits': audits,
        'corrected_comparison_audits': correction_audits, 'rows': rows,
        'full_code_size_contrasts':trend,
        'analytical_linear_work':linear_work,
        'conditional_algorithm': conditional['decision'], 'hardware_status': hardware['status'],
        'shared_polarity_algorithm':polarity['decision'],
        'hardware_error':hardware.get('error'),
        'hardware_logic_cases':sum(r.get('mapped_passed',False) for r in hardware['records']),
        'hardware_physical_cases':sum(r['status']=='completed' for r in hardware['records']),
        'publication_ready': False, 'algorithmic_novelty_established': False}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    source_snapshot = ROOT/'validation/source_snapshots'/f'{sha(__file__)}.py'
    if not source_snapshot.exists():
        source_snapshot.write_bytes(Path(__file__).read_bytes())
    text = ['# Collision coding on A100: sequential controls and size evidence','',
        'This is a one-seed development study. All methods use method-specific block-sequential calibration, '
        '128 x 2048 seed-11 calibration tokens and 32 paired evaluation windows per corpus. All six linear '
        'maps in every OPT block are compressed; embeddings and the vocabulary output head are dense. '
        'No recovery training or gradient updates were used. The source snapshot and used tokens match across model sizes.', '',
        'The corrected SparseGPT baseline uses the pinned kernel, its actual `add_batch` hooks, and its OPT script\'s block-sequential propagation, '
        'with 2:4 sparsity, blocksize 128 and damping .01. Our data protocol differs from its paper; '
        'these are not a reproduction of its published PPL values. C4 is a historical development sample '
        'from a training shard, not official validation or fresh confirmation.', '',
        'The initial campaign\'s normalized-moment SparseGPT variant was not equivalent to the author '
        'routine: dead-input diagonal replacement interacts with the moment scale when computing damping. '
        'Only this control was rerun. All candidate and dense evaluations are reused unchanged. '
        '[The correction protocol](../../cluster_scale/GCP_COLLISION_SPARSEGPT_ERRATUM.md) and original '
        'raw records are retained; the headline table and gates below use the corrected control.', '',
        '## What changed from ordinary column combining', '',
        'For an input pair, replace `w_i*x_i + w_j*x_j` by one coefficient times one '
        'of `x_i`, `x_j`, `x_i+x_j`, or `x_i-x_j`. Ordinary pair CC permits the first '
        'two choices. The extra choices tie two effective weights to equal or opposite '
        'values; they do not delete one of them. This is half as many stored FP16 '
        'coefficients and coefficient multiplications inside the compressed linear maps, '
        'not 50% nonzero effective weights, total model parameters, or measured execution time. '
        'FP16 rounding of the pre-add is included in the software reference.', '',
        'Pairings are shared across output rows and searched among 105 matchings inside '
        'each eight-input macro. Directions are chosen separately for each row. Isolated '
        'curvature-weighted constraint costs rank those matchings; they are not a global '
        'optimality guarantee. A single global constrained LS fit then adjusts all retained '
        'coefficients in the layer. The budgeted format enables the richer choices for '
        'exactly two of four pairs in every macro. No recovery training is performed.', '',
        'For a row weight vector `w`, let `Q*w_tilde=0` encode its chosen pair directions '
        'and let `C=(H+lambda*I)^(-1)`, with `lambda=.01*mean(diag(H))`. The fit is the '
        'established constrained projection `w_tilde=w-C*Q^T*(Q*C*Q^T)^(-1)*Q*w`. '
        'This identity, LS compensation, and shape/gain coding are not claimed as new. '
        'A one-shot method can use calibration activations and linear algebra without '
        'gradient training; it is not data-free.', '',
        'An algebraic novelty boundary is explicit: the four directions with a signed '
        'coefficient represent exactly scaled two-element ternary vectors, including '
        'zero via a zero coefficient. Calling the same set collision coding does not '
        'create a new quantizer. Pair selection, fitting and an executable hardware '
        'organization must provide a defensible contribution beyond this representation.', '',
        '## Completed quality results','',
        '| Model | Dataset | Dense | INT8 RTN | Sequential SparseGPT 2:4 | Full codes | Budgeted codes |',
        '|---|---|---:|---:|---:|---:|---:|']
    for record in records:
        for dataset in ('wikitext_validation','c4_development'):
            values=[record['methods'][m]['evaluation'][dataset]['ppl'] for m in METHODS]
            text.append(f"| {record['model']['model_id']} | {dataset} | " + ' | '.join(f'{v:.3f}' for v in values)+' |')
    text += ['', 'Original normalized-moment SparseGPT results (normalization ablation only):']
    for record in original_records:
        evaluation=record['methods']['sparsegpt_2of4']['evaluation']
        text.append(f"- {record['model']['model_id']}: WikiText {evaluation['wikitext_validation']['ppl']:.3f}, "
                    f"C4 {evaluation['c4_development']['ppl']:.3f}.")
    text += ['', '| Model | Dataset | Candidate | PPL change from dense | Excess NLL recovered vs SparseGPT | Paired delta-NLL 95% interval | +10% quality target |',
        '|---|---|---|---:|---:|---|---|']
    for record in records:
        for row in record['decision']['rows']:
            ci=row['paired_delta_nll_ci95']
            reduction=row['excess_nll_reduction']
            reduction_text = 'undefined' if reduction is None else f'{100*reduction:.1f}%'
            text.append(f"| {record['model']['model_id']} | {row['dataset']} | {row['candidate']} | "
                f"{100*row['candidate_relative_ppl_increase']:+.2f}% | {reduction_text} | "
                f"[{ci[0]:.4f}, {ci[1]:.4f}] | {row['meets_plus_10_percent_ppl']} |")
    text += ['', 'Intervals resample 32 windows in pairs, with 10,000 draws. They describe development-window '
        'variation and do not cover calibration seeds, adaptive selection or independent confirmation. '
        'Size trends compare penalties relative to each model\'s own dense baseline. Two OPT checkpoints '
        'cannot establish a universal scaling law or a Transformer-vs-CNN mechanism.', '',
        'Full-code size contrast: compression excess-NLL at 1.3B minus excess-NLL at 125M '
        'on the same token windows (negative means less compression damage at 1.3B). '
        'This exploratory contrast uses 10,000 paired draws, seed 8421; it was added after '
        'the full-code size outcomes were visible and is not a new confirmation gate.']
    for item in trend:
        ci=item['paired_ci95']
        text.append(f"- {item['dataset']}: {item['large_minus_small_excess_nll']:.4f} nats, "
                    f"descriptive 95% interval [{ci[0]:.4f}, {ci[1]:.4f}].")
    text += ['',
        '## The INT8 constraint on the story', '',
        'INT8 RTN is a symmetric per-row, weight-only reference: integer weights are dequantized for FP16 '
        'reference execution. It does not halve the number of coefficient multiplications. Nevertheless, '
        'its quality and storage results must remain visible. Full coding uses 16 coefficient bits plus '
        '2 selector bits per pair, or 9 bits per original weight before pairing metadata. Budgeted coding '
        'uses 8.75 bits per weight with direct selection coding, before shared pairing/mode metadata. '
        'INT8 uses 8 bits per weight plus one FP32 row scale. Thus the current FP16-coded format is not '
        'a superior general-purpose storage compressor. A compute benefit requires an appropriate array '
        'and measured input-service, pre-add, selection and permutation costs.', '',
        '## Scope of the multiplication reduction', '',
        'For these OPT configurations, the six block linears cost `12*L*H^2` MACs '
        'per token, and a vocabulary projection costs `V*H`. At one vocabulary '
        'projection per token, halving the former gives the analytical linear-only '
        'work ratio `(12*L*H^2+V*H)/(6*L*H^2+V*H)`. Pinned model configurations '
        'verify the dimensions used here. This count omits attention products, '
        'nonlinear operations, tile padding, memory and timing; it is not a speedup.', '',
        '| Model | Block-linear MACs/token | Vocabulary MACs/token | Dense / coded linear-only work |',
        '|---|---:|---:|---:|']
    for item in linear_work:
        text.append(f"| {item['model']} | {item['block_linear_macs_per_token']:,} | "
                    f"{item['vocabulary_head_macs_per_token']:,} | {item['dense_over_coded_linear_work']:.3f}x |")
    text += ['', 'An unchanged head occupies a smaller share in the larger checkpoint. '
        'Other workloads, including prefill that projects only the last token, need '
        'their own counts. This analytical association does not explain the measured '
        'quality trend or establish a hardware benefit.', '',
        '## Fixed-format algorithm test', '',
        'The separate conditional-recoding screen keeps the old four-direction dictionary, pairings and '
        'inference cost fixed, and performs two bounded coordinate sweeps over joint within-eight '
        'constraint costs before one global fit. It reuses six historical layer probes.', '']
    for model, ratio in conditional['decision']['geomean_ratio'].items():
        text.append(f'- {model}: {100*(1-ratio):.4f}% geometric-mean held-out rounded-NMSE improvement.')
    text += [f"- Prespecified 5% per-model algorithm-effect gate passed: **{conditional['decision']['promote']}**.", '',
        'Do not promote this failed recoding component or attribute representation gains to it. '
        '[GPTVQ](https://arxiv.org/html/2402.15319v2), section 4, already develops Hessian-aware vector '
        'quantization and error compensation. Constrained LS, directional coding and coordinate search '
        'are not new by themselves. The candidate contribution would require a distinctive, effective '
        'hardware-constrained algorithm and matched-cost evidence.', '',
        '## Shared third-direction variant', '',
        'A second bounded screen allows axes plus one sum-or-difference direction shared '
        'across all output rows for each pair. It jointly selects this polarity and the '
        'within-eight pairing, then applies one constrained fit. It uses four shared '
        'pre-adds and eight logical mux equivalents, like the two-rich-pair format, but '
        'requires eight row-selector bits instead of six, plus shared polarity bits. '
        'These counts are not equal measured area. The exact stored budgeted endpoints '
        'are reused; their rounded-forward losses were independently replayed.', '']
    for model,ratio in polarity['decision']['geomean_ratio'].items():
        text.append(f'- {model}: {100*(ratio-1):+.3f}% geometric-mean rounded-NMSE change versus the joint budgeted control.')
    text += [f"- Prespecified 5% per-model improvement gate passed: **{polarity['decision']['promote']}**.", '',
        'This format is not promoted to cloud models or a new circuit. Its poor development '
        'result is retained alongside the positive full-code representation.', '',
        '## Primary-source novelty boundary', '',
        '| Work checked | Established component overlapping this project | Remaining distinction to demonstrate |',
        '|---|---|---|',
        '| [GPTVQ, section 4](https://arxiv.org/html/2402.15319v2) | Curvature-weighted VQ, weight compensation and hardware-oriented representation choices. | A useful array-specific constraint or method, beyond generic Hessian-aware coding. |',
        '| [LUT-GEMM, section 3.1](https://arxiv.org/html/2206.09557v4) | Reuse of precomputed signed input combinations before applying scales. | A measured advantage of the restricted pre-add bank and systolic execution under matched costs. |',
        '| [HADVQ, sections 2.2 and 3](https://arxiv.org/html/2611.22721v1) | Training-free magnitude/direction separation and curvature-aware treatment of sensitive channels. | The particular pairing and circuit restrictions, with an effective algorithm and fair comparisons. |', '',
        'These checked primary sources establish overlap, not identity of their complete '
        'implementations with this candidate. An unsuccessful keyword search is not proof '
        'that the remaining combination is novel.', '',
        '## Hardware feasibility', '',
        f"Hardware run status: **{hardware['status']}**. This is a separate shared FP16 pre-add and selection "
        'frontend. Input permutation, metadata SRAM, MAC arithmetic, complete array scheduling and CTS '
        'are outside its scope. It cannot establish net system acceleration.', '']
    # Complete physical rows only; failed or partial measurements remain explicit.
    text += ['| Receiver rows | Format | Frontend cell area (um^2) | Increase over ordinary frontend | Worst slack at 5 ns (ns) |', '|---:|---|---:|---:|---:|']
    ordinary = {r['rows']:r['physical']['cell_area_um2'] for r in hardware['records']
                if r['status']=='completed' and r['name']=='ordinary_2of4'}
    for row in hardware['records']:
        if row['status']=='completed':
            increase = row['physical']['cell_area_um2']/ordinary[row['rows']]-1
            text.append(f"| {row['rows']} | {row['name']} | {row['physical']['cell_area_um2']:.2f} | "
                        f"{100*increase:+.1f}% | {row['physical']['worst_slack_ns']} |")
    if hardware['status'] != 'completed':
        text += ['', 'The full physical-design study is incomplete. The table above contains '
                 'only finished physical cases. Remaining mapped-only results below omit '
                 'placement buffering and interconnect, and cannot certify physical savings.', '',
                 '| Receiver rows | Format | Mapped cell area (um^2) | RTL and mapped cycles |',
                 '|---:|---|---:|---:|']
        for row in hardware['records']:
            if row.get('mapped_passed') and row['status'] != 'completed':
                text.append(f"| {row['rows']} | {row['name']} | {row['synth_area_um2']:.2f} | {row['cycles']} |")
    text += ['', 'The initial hardware failure is preserved. The continuation uses explicit assignments '
        'after reading test-vector fields; identical RTL, netlist and oracle vectors then passed the '
        'diagnostic 768-cycle mapped test. Electrical reports, all simulation completion markers and '
        'source identities remain in the hardware result. No final-netlist functional or full hold '
        'certificate is claimed.', '',
        '## Evidence and next gate', '',
        '- [Frozen GPU protocol](../../cluster_scale/GCP_COLLISION_PROTOCOL.md).',
        '- [OPT-125M raw record](opt125_result.json), [OPT-1.3B raw record](opt13_result.json), '
        '[numerical replay and input hashes](summary.json), [frozen source manifest](deployment_source.json).',
        '- [Corrected SparseGPT raw record](correction_result.json) with unchanged parent identities.',
        '- [Conditional algorithm protocol](../../routing_graph/CONDITIONAL_PROTOCOL.md) and '
        '[negative raw result](../../routing_graph/conditional_result.json).',
        '- [Shared-polarity protocol](../../routing_graph/POLARITY_PROTOCOL.md), '
        '[frozen launch](../../routing_graph/polarity_launch.json), '
        '[negative raw result](../../routing_graph/polarity_result.json).',
        '- [Local follow-up artifact audit](../../routing_graph/followup_artifact_audit.json): '
        'all 12 endpoint payload hashes and encoded-weight constraints passed, with frozen source identities checked.',
        '- [Hardware protocol](../../../hardware/COLLISION_FRONTEND_PROTOCOL.md) and '
        '[preserved failure](../collision_frontend_20261122/result.json), '
        '[measured continuation](../collision_frontend_20261122c/result.json), '
        '[compiler continuation](../../../hardware/COLLISION_COMPILER_CONTINUATION.md).',
        '- [Hardware archive manifest](../collision_frontend_20261122c/archive_manifest.json): '
        'six complete cases, source/library identities, vectors, mapped and final netlists, '
        'logs and physical outputs; the private GCS copy is identified by its '
        '[object metadata](../collision_frontend_20261122c/archive_gcs_object.json). '
        '[Archive verification](../collision_frontend_20261122c/archive_verification.json) '
        'checks all 126 member hashes and the GCS transport checksum.',
        '- Endpoint payloads remain on persistent VM disks and in the private research GCS bucket. '
        'The local numerical replay checks recorded identities and window arithmetic; it is not a '
        'download-and-hash audit of every multi-gigabyte endpoint.', '',
        '- [GCS inventory audit](gcs_inventory_audit.json): all 1,080 expected endpoint objects '
        'are present with recorded generations and transport checksums. The three raw JSON '
        'records match their GCS MD5 values. Endpoint payload SHA256 values remain recorded '
        'references, not independently verified downloads.',
        '- [GPU execution completion](execution_completion.json), [final backup status](backup-status.json), '
        '[bootstrap completion](bootstrap-status.json). The cloud study finished and the workers stopped.', '',
        'Eight focused unit tests passed during this stage: sequential calibration/gates (2), '
        'SparseGPT normalization (1), the independent FP16 oracle (1), conditional recoding (2), '
        'and shared-polarity selection (2). Numerical replay, local endpoint auditing and '
        'circuit validation above are separate checks; a full-project test suite was not run.', '',
        'The next comparison should first add optimized/reordered axis-only CC or 2:4 with the '
        'same LS protocol at 1.3B, rather than treating contiguous SparseGPT as the strongest '
        'possible grouping control. The earlier 125M study contains such partition controls '
        'under a different calibration protocol; its numbers cannot be spliced into this table. '
        'Stronger weight-quantization controls and matched-quality costs remain required.', '',
        'A paper claim still needs an effective novel method, a fresh-seed/new-data confirmation, '
        'another architecture and downstream tests, and a full cost comparison. Input service '
        'must supply two raw operands per coded coefficient; reducing multiplications does not '
        'halve activation bandwidth. Do not launch a larger sweep merely because one descriptive '
        'curve is favorable.', '',
        '![Development quality and model-size evidence](figures/quality.png)', '']
    (output/'REPORT.md').write_text('\n'.join(text),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes=plt.subplots(2,2,figsize=(11,7.5),layout='constrained',sharey='row')
    colors={'int8_rtn':'#999999','sparsegpt_2of4':'#d95f02','coded4':'#1b9e77','coded_budget2':'#7570b3'}
    labels={'int8_rtn':'INT8 weight RTN','sparsegpt_2of4':'SparseGPT 2:4','coded4':'Full codes','coded_budget2':'Budgeted codes'}
    for column,dataset in enumerate(('wikitext_validation','c4_development')):
        ax = axes[0,column]
        for method in METHODS[1:]:
            values=[100*next(r['relative_ppl'] for r in rows if r['model']==record['model']['model_id'] and r['dataset']==dataset and r['method']==method) for record in records]
            ax.plot([0,1],values,'o-',label=labels[method],color=colors[method])
        ax.axhline(10,color='black',ls='--',lw=.8,label='+10% target')
        ax.set(xticks=[0,1],xticklabels=['OPT-125M','OPT-1.3B'],ylabel='PPL increase over dense (%)',
               title='WikiText validation' if dataset.startswith('wiki') else 'Historical C4 development')
        ax.spines[['top','right']].set_visible(False)
        zoom = axes[1,column]
        for method in ('int8_rtn','coded4'):
            values=[100*next(r['relative_ppl'] for r in rows if r['model']==record['model']['model_id'] and r['dataset']==dataset and r['method']==method) for record in records]
            zoom.plot([0,1],values,'o-',label=labels[method],color=colors[method])
            if method == 'coded4':
                for x,y in enumerate(values):
                    zoom.annotate(f'{y:+.1f}%',(x,y),xytext=(0,9),textcoords='offset points',ha='center',fontsize=9)
        zoom.axhline(10,color='black',ls='--',lw=.8)
        zoom.set(xticks=[0,1],xticklabels=['OPT-125M','OPT-1.3B'],ylim=(-1,21),
                 ylabel='PPL increase over dense (%)',title='Full-code trend and INT8 reference (zoom)')
        zoom.spines[['top','right']].set_visible(False)
    axes[0,1].legend(fontsize=8)
    fig.suptitle('One-shot all-block-linear compression: one seed, 32 windows per corpus')
    figures=output/'figures'
    figures.mkdir(exist_ok=True)
    fig.savefig(figures/'quality.png',dpi=170)
    fig.savefig(figures/'quality.pdf')
    plt.close(fig)
    print(json.dumps({'audits_passed':all(x['passed'] for x in audits+correction_audits),'rows':len(rows)}))


if __name__=='__main__':
    main()

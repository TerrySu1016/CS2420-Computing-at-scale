"""Secondary execution analysis of the completed historical 1.3B scale screen."""
import json
import hashlib
import math
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from hardware.generation_cost_core import profile, cost, attention_head, tail_correction
from validation.paired_inference import paired_interval


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    destination = ROOT / 'validation/results/scale13_execution_audit_v2.json'
    assert not destination.exists(), 'Preserve secondary scale analysis'
    source = ROOT / 'validation/results/direction_b.jsonl'
    rows = [r for r in map(json.loads, source.read_text().splitlines())
            if r['status'] == 'completed' and r['config']['recipe'] != 'prepare']
    assert len(rows) == 5
    dense = next(r for r in rows if r['config']['recipe'] == 'dense')
    report = {'status': 'running', 'source_ledger_sha256': digest(source),
              'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in
                [Path(__file__), ROOT / 'hardware/generation_cost_core.py',
                 ROOT / 'validation/paired_inference.py', ROOT / 'hardware/aperiodic_schedule.py',
                 ROOT / 'hardware/uniform_issue_schedule.py', ROOT / 'hardware/weight_stationary_schedule.py']},
              'analysis_stage': 'Secondary descriptive analysis chosen after historical scale and broadcast outcomes',
              'new_model_evaluations': 0, 'independent_confirmation_opened': False,
              'seed_count': 1, 'main_result_gate_pass': False, 'layouts': {}, 'workloads': [], 'quality': []}
    start = time.perf_counter()
    for row in rows:
        recipe, rho = row['config']['recipe'], row['config']['rho']
        name = f'{recipe}|{rho}'
        assert row['validation_sha256'] == dense['validation_sha256']
        assert row['heldout_sha256'] == dense['heldout_sha256']
        for benchmark in ['validation', 'c4_heldout']:
            assert math.exp(np.mean(row[benchmark]['window_nll'])) == row[benchmark]['ppl']
        details = {d['block']: d for d in row['layers']}
        ops = []
        for key, (m, stored_n) in row['hardware']['shapes'].items():
            index, module_name = key.split('.', 1)
            n, groups = stored_n, None
            if recipe == 'cc' and module_name == 'fc2' and int(index) in details:
                compact = details[int(index)]['compact']
                n, groups = compact['width'], compact['groups']
                assert len(groups) == compact['group_count'] == stored_n
                assert sorted(j for group in groups for j in group) == list(range(n))
                assert all(len(group) in [1, 2] for group in groups)
                assert row['hardware']['shapes'][f'{index}.fc1'][0] == n
                if not compact.get('identity_noop'):
                    assert compact['packed_values_unchanged'] and compact['selector_original_inputs_unchanged']
            ops.append(profile(key, m, n, groups))
        ops.append(profile('lm_head', 50272, 2048))
        assert sum(math.ceil(op['m'] / 128) * len(op['chunks']) for op in ops) == row['hardware']['linear_total_tiles']
        report['layouts'][name] = ops
        report['quality'].append({'layout': name, 'wt': row['validation']['ppl'], 'c4': row['c4_heldout']['ppl'],
            'passes_two_development_gates': all(row[k]['ppl'] <= dense[k]['ppl'] * 1.1 for k in ['validation', 'c4_heldout'])})
        for cluster in [1, 4, 8]:
            for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
                tokens = length if kind == 'prefill' else 1
                for bandwidth in [64, 128, 256]:
                    linear = cost(ops, tokens, bandwidth, cluster)
                    tail = tail_correction(ops, 23, tokens, bandwidth, cluster, True)
                    attn = 32 * (23 * attention_head(length, tokens, bandwidth, cluster)
                                 + attention_head(length, 1, bandwidth, cluster))
                    report['workloads'].append({'layout': name, 'alpha': 2 if recipe == 'cc' else 1,
                        'cluster': cluster, 'kind': kind, 'length': length, 'input_words_per_cycle': bandwidth,
                        'cycles': linear['cycles'] + tail + attn, 'linear_cycles_before_tail': linear['cycles'],
                        'tail_correction': tail, 'attention_cycles': attn})
        print('SCALE13 COST', name, time.perf_counter() - start, flush=True)
    hardware_path = ROOT / 'validation/results/broadcast_frontier_summary.json'
    hardware = json.loads(hardware_path.read_text())
    assert hardware['status'] == 'audited'
    report['hardware_summary_sha256'] = digest(hardware_path)
    designs = hardware['designs']
    assert len(designs) == 6
    for name, sha in hardware['source_records_sha256'].items():
        assert digest(ROOT / name) == sha, name
    for design in designs:
        final = json.loads((ROOT / f"validation/results/post_route_hold/k{design['cluster']}_a{design['alpha']}/record.json").read_text())
        certificate = json.loads((ROOT / f"validation/results/final_netlist_certificate_v2/{design['id']}/record.json").read_text())
        assert final['status'] == certificate['status'] == 'completed'
        assert final['timing_closed'] and final['electrical_checks_passed']
        assert certificate['certificate']['certified']
        assert certificate['final_netlist_sha256'] == final['physical_netlist_sha256']
        assert design['area_um2'] == final['physical']['cell_area_um2']
    frontier = []
    for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
        for bandwidth in [64, 128, 256]:
            options = {1: [], 2: []}
            for design in designs:
                for r in report['workloads']:
                    if (r['kind'], r['length'], r['input_words_per_cycle'], r['cluster'], r['alpha']) != (
                        kind, length, bandwidth, design['cluster'], design['alpha']):
                        continue
                    options[r['alpha']].append({'layout': r['layout'], 'design': design['id'],
                        'cycles': r['cycles'], 'area_um2': design['area_um2'],
                        'area_times_cycles': r['cycles'] * design['area_um2']})
            direct, cc = (min(options[a], key=lambda x: x['area_times_cycles']) for a in [1, 2])
            frontier.append({'kind': kind, 'length': length, 'input_words_per_cycle': bandwidth,
                             'direct': direct, 'cc': cc, 'ratio': cc['area_times_cycles'] / direct['area_times_cycles']})
    report['six_circuit_frontier'] = frontier
    hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
    samples = json.loads((ROOT / hold['sample_manifest']).read_text())
    records = samples['samples']
    ids = [s['text_sha256'] for s in records]
    assert len(ids) == 64
    report['paired_c4_descriptive'] = []
    for rho in [.9, .875]:
        cc = next(r for r in rows if r['config'] == {'recipe': 'cc', 'rho': rho})
        graph = next(r for r in rows if r['config'] == {'recipe': 'graph', 'rho': rho})
        report['paired_c4_descriptive'].append({'rho': rho, **paired_interval(
            [cc['c4_heldout']['window_nll']], [graph['c4_heldout']['window_nll']],
            candidate_ids=ids, reference_ids=ids, seed_ids=[0], family_size=2)})
    report.update(status='audited', seconds=time.perf_counter() - start,
                  limitations=['Historical FFN-only structural controls, not a refined head/FFN frontier.',
                    'One development calibration seed; neither a scaling law nor independent confirmation.',
                    'Saved compact group identities suffice for this group-service schedule; no new support reconstruction or quality evaluation.',
                    'Six completed circuits only; connected predecode is still pending.',
                    '8x4 macro area joined to 128x128 logical cycles is scaling sensitivity, not measured chip speedup.'])
    destination.write_text(json.dumps(report, indent=2) + '\n')
    lines = ['# Historical OPT-1.3B scale point under the corrected execution contract', '',
        'Secondary analysis of existing results; no new model run or confirmation data. The structural controls are the historical compensated FFN-only family. This cannot establish superiority over the refined baseline family.', '',
        '| Workload | Input words/clock | Direct layout | CC layout | CC/direct area-times-cycles |',
        '|---|---:|---|---|---:|']
    for row in frontier:
        lines.append(f"| {row['kind']} {row['length']} | {row['input_words_per_cycle']} | {row['direct']['layout']} | {row['cc']['layout']} | {row['ratio']:.6f} |")
    lines += ['', 'Both platforms choose their least-cost option among the six timing-closed original/broadcast circuits; direct also has dense fallback. Values below one favor CC only in this stated cross-scale model.', '',
              '## Same-budget C4 comparisons', '']
    for row in report['paired_c4_descriptive']:
        lines.append(f"- Budget {row['rho']}: CC/graph PPL ratio {row['ppl_geometric_mean_ratio']:.6f}, nominal paired-document 95% interval {row['ppl_ratio_nominal_95_interval']}. Conditional on one construction; chosen after observing development outcomes.")
    lines += ['', '## Limits', ''] + ['- ' + item for item in report['limitations']]
    (ROOT / 'validation/SCALE13_EXECUTION_REPORT.md').write_text('\n'.join(lines) + '\n')
    print('SCALE13 AUDITED', min(x['ratio'] for x in frontier), max(x['ratio'] for x in frontier), flush=True)


if __name__ == '__main__':
    main()

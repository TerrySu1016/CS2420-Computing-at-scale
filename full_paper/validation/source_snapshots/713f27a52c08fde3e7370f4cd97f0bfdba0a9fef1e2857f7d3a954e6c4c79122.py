"""Join complete development families to their strongest certified circuits."""
import json, math, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_strong_control_schedule_v2 import profile, cost, attention_head, tail_correction


def main():
    destination = ROOT / 'validation/results/final_development_frontier.json'
    if destination.exists():
        raise RuntimeError('Preserve complete development-frontier analysis')
    sources = {}
    def read(name):
        path = ROOT / name
        sources[name] = digest(path)
        return json.loads(path.read_text())

    hardware = read('validation/results/implementation_frontier_summary.json')
    assert hardware['status'] == 'audited'
    designs = []
    for item in hardware['designs']:
        label = item['id'].removeprefix('one_hop_')
        certificate = read(f'validation/results/final_netlist_certificate_v2/{label}/record.json')
        assert certificate['status'] == 'completed'
        final = read(item['final'] + '/record.json')
        parent = read(item['parent'] + '/record.json')
        assert certificate['final_record_sha256'] == sources[item['final'] + '/record.json']
        assert certificate['parent_record_sha256'] == sources[item['parent'] + '/record.json']
        assert certificate['final_netlist_sha256'] == final['physical_netlist_sha256']
        designs.append({**item, 'connectivity_certified': certificate['certificate']['certified'],
                        'eligible': item['eligible'] and certificate['certificate']['certified']})
    table_check = read('validation/results/cell_truth_table_simulation/record.json')
    assert table_check['status'] == 'passed' and table_check['total_cells'] == 96
    second = read('validation/results/opt350_extended_schedule.json')
    first = read('validation/results/opt125_moderate_batch_summary.json')
    assert second['status'] == 'completed' and first['status'] == 'audited'
    head_launch = read('validation/opt125_head_grid_launch.json')
    for name, sha in {**head_launch['source_sha256'], **head_launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    head_points = {}
    head_family = {}
    dense_path = ROOT / 'validation/results/phase3.jsonl'
    sources['validation/results/phase3.jsonl'] = digest(dense_path)
    dense125 = next(r for r in map(json.loads, dense_path.read_text().splitlines())
                    if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
    for seed in [0, 1, 2]:
        r = read(f'validation/results/opt125_head_grid_seed{seed}.json')
        assert r['status'] == 'completed' and r['seed'] == seed
        assert r['launch_sha256'] == sources['validation/opt125_head_grid_launch.json']
        assert r['validation_sha256'] == dense125['validation_sha256']
        assert r['development_c4_sha256'] == dense125['heldout_sha256']
        assert digest(ROOT / r['candidate_path']) == r['candidate_sha256']
        assert [p['rho'] for p in r['points']] == [.775, .80, .82, .85, .875]
        for point in r['points']:
            assert digest(ROOT / point['endpoint_path']) == point['endpoint_sha256']
            assert point['choice']['proxy'] <= point['pure_ffn_proxy_control']['proxy'] + 1e-12
            shape = point['hardware']['shapes']
            assert sum(math.ceil(m / 128) * math.ceil(n / 128) for m, n in shape.values()) == point['hardware']['decoder_tiles']
            key = 'heads_ffn|' + str(point['rho'])
            row = {'seed': seed, 'quality': {}, 'endpoint_sha256': point['endpoint_sha256']}
            for metric in ['validation', 'c4_development']:
                value = point[metric]
                assert abs(math.log(value['ppl']) - sum(value['window_nll']) / len(value['window_nll'])) < 2e-7
                row['quality'][metric] = value['ppl']
            row['passes_both'] = all(row['quality'][k] <= 1.1 * first['dense_reference'][k] for k in first['dense_reference'])
            head_family.setdefault(key, {'rows': []})['rows'].append(row)
            head_points[key, seed] = point
    for family in head_family.values():
        assert sorted(r['seed'] for r in family['rows']) == [0, 1, 2]
        family['eligible'] = all(r['passes_both'] for r in family['rows'])

    def head_cost(point, kind, length, bw, cluster):
        hw = point['hardware']
        ops = [profile(key, *shape) for key, shape in hw['shapes'].items()] + [profile('lm_head', 50272, 768)]
        tokens = length if kind == 'prefill' else 1
        return cost(ops, tokens, bw, cluster)['cycles'] + tail_correction(ops, 11, tokens, bw, cluster, True) + sum(
            heads * attention_head(length, 1 if i == 11 else tokens, bw, cluster)
            for i, heads in enumerate(hw['heads_per_block']))

    result = {'status': 'audited', 'created_unix': time.time(), 'source_records_sha256': sources,
              'source_sha256': snapshot([Path(__file__), ROOT / 'validation/run_strong_control_schedule_v2.py']),
              'designs': designs, 'new_quality_evaluations': 0, 'confirmation_opened': False,
              'main_result_gate_pass': False, 'opt125_head_families': head_family,
              'primary_recipe': {'opt125': 'obs_parallel|0.82', 'opt350': 'obs_parallel|0.875'},
              'workloads': [], 'scope': 'Complete development frontiers; measured 8x4 macro times logical 128x128 cycles; not whole-chip speed or energy.'}

    def collect(model, design, kind, length, bw):
        cluster = design['cluster']
        options = []
        if model == 'opt350':
            for key, family in second['families'].items():
                if not family['eligible'] or family['alpha'] != design['alpha']:
                    continue
                rows = sorted([r for r in second['workloads'] if r['family'] == key and r['cluster'] == cluster
                    and r['kind'] == kind and r['length'] == length and r['input_words_per_cycle'] == bw], key=lambda r: r['seed'])
                values = [r['cycles'] for r in rows]
                if family['method'] == 'dense':
                    values *= 3
                assert len(values) == 3
                options.append((key, values))
        else:
            row = next(r for r in first['workloads'] if r['cluster'] == cluster and r['kind'] == kind
                       and r['length'] == length and r['input_words_per_cycle'] == bw)
            if design['alpha'] == 1:
                options += [(r['family'], r['cycles']) for r in row['all_eligible_direct_options']]
                options += [(key, [head_cost(head_points[key, seed], kind, length, bw, cluster) for seed in [0, 1, 2]])
                            for key, family in head_family.items() if family['eligible']]
            elif first['primary_development_quality_gate']:
                # These quality measurements belong to the saved FP16 shape.
                # Cleanup is retained as a separate sensitivity until its changed-shape endpoint is evaluated.
                options.append(('obs_parallel|0.82', row['cc']['saved']['cycles']))
        return [{'family': key, 'design': design['id'], 'area_um2': design['final_area_um2'], 'cycles': values,
                 'area_times_cycles': [v * design['final_area_um2'] for v in values],
                 'worst_seed_cost': max(values) * design['final_area_um2']} for key, values in options]

    for model in ['opt125', 'opt350']:
        for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
            for bw in [64, 128, 256]:
                options = {1: [], 2: []}
                for design in designs:
                    if design['eligible']:
                        options[design['alpha']] += collect(model, design, kind, length, bw)
                assert options[1]
                select = lambda items: min(items, key=lambda r: (r['worst_seed_cost'], r['family'], r['design']))
                direct = select(options[1])
                primary_options = [r for r in options[2] if r['family'] == result['primary_recipe'][model]]
                row = {'model': model, 'kind': kind, 'length': length, 'input_words_per_cycle': bw,
                       'direct': direct, 'all_eligible_options': options,
                       'descriptive_cc': select(options[2]) if options[2] else None,
                       'primary_cc': select(primary_options) if primary_options else None}
                for label in ['descriptive_cc', 'primary_cc']:
                    cc = row[label]
                    if cc is None:
                        continue
                    ratios = [a / b for a, b in zip(cc['area_times_cycles'], direct['area_times_cycles'])]
                    cc['paired_cost_ratios'] = ratios
                    cc['passes_all_development_seeds'] = max(ratios) < 1
                    difference = cc['area_um2'] - direct['area_um2']
                    cc['common_unmodeled_cycle_allowance'] = (
                        [(d - c) / difference for d, c in zip(direct['area_times_cycles'], cc['area_times_cycles'])]
                        if difference > 0 else None)
                result['workloads'].append(row)
    assert len(result['workloads']) == 24
    result['primary_positive_workloads'] = [
        {k: row[k] for k in ['model', 'kind', 'length', 'input_words_per_cycle']}
        for row in result['workloads'] if row['primary_cc'] and row['primary_cc']['passes_all_development_seeds']]
    destination.write_text(json.dumps(result, indent=2) + '\n')
    text = '# Complete development quality/circuit frontier\n\n'
    text += 'Both platforms choose their own certified, timing-closed implementation and one quality-eligible family/budget by worst-seed cost. All alternatives are retained. The new batch-OBS recipe remains the primary transfer interpretation; a separate descriptive frontier includes older and diagonal-OBS candidates on 350M.\n\n'
    text += '| Model | Workload | Input words/clock | Best direct family | Primary CC cost-ratio range | All three favorable |\n|---|---|---:|---|---|---|\n'
    for row in result['workloads']:
        cc = row['primary_cc']
        value = 'Quality gate failed' if cc is None else f"{min(cc['paired_cost_ratios']):.6f} to {max(cc['paired_cost_ratios']):.6f}"
        passed = bool(cc and cc['passes_all_development_seeds'])
        text += f"| {row['model']} | {row['kind']} {row['length']} | {row['input_words_per_cycle']} | {row['direct']['family']} | {value} | {passed} |\n"
    text += '\nThese are development results with the old seeds. The 8-by-4 physical macro joined to 128-by-128 scheduling is a scaling sensitivity, not a routed full array or measured whole-chip latency/energy. Exact connectivity is ideal zero-delay behavior; timing remains a separate typical-corner/global-route result. SRAM/banking, global control/wiring, output buffering and nonlinear work are not measured here.\n\n'
    text += 'The common-unmodeled-cycle allowances in the [full audit](results/final_development_frontier.json) show one sensitivity to omitted serial work; they are not a bound on all omitted implementation costs. Support-based producer cleanup on 125M is not used to inherit unchanged-shape PPL without an explicit deployment check. Recovery comparisons are a separate matched-training study. No independent confirmation or paper main-result gate has passed through this analysis alone.\n'
    (ROOT / 'validation/FINAL_DEVELOPMENT_FRONTIER_REPORT.md').write_text(text, encoding='utf8')
    print('FINAL DEVELOPMENT FRONTIER AUDITED', len(result['primary_positive_workloads']), flush=True)


if __name__ == '__main__':
    main()

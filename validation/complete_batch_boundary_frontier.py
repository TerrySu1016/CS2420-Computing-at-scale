"""Complete the symmetric tested frontier without replacing earlier evidence."""
import copy
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.main_cost_layout import build_layout, generation_work
from validation.prepare_phase3 import digest


def main():
    launchpath = ROOT / 'validation/batch_boundary_analysis_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in launch['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    output = ROOT / 'validation/results/complete_batch_boundary_frontier.json'
    if output.exists():
        raise RuntimeError('Preserve the symmetric boundary frontier')
    sources = {str(launchpath.relative_to(ROOT)): digest(launchpath)}
    def read(name, lines=False):
        path = ROOT / name
        sources[name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    parent = read('validation/results/development_boundary_frontier.json')
    assert parent['status'] == 'audited' and parent['confirmation_opened'] is False
    for category in ['source_sha256', 'source_records_sha256']:
        for name, sha in parent[category].items():
            assert digest(ROOT / name) == sha, name
    construction = read('validation/batch_lower_boundary_launch.json')
    for name, sha in {**construction['source_sha256'], **construction['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    families, layouts = {}, {}
    for model in ['opt-125m', 'opt-350m']:
        original = read('validation/results/' + ('phase3.jsonl' if model == 'opt-125m' else 'opt350_phase4.jsonl'), True)
        dense = next(r for r in original if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
        reference = {'validation': dense['validation']['ppl'], 'c4_development': dense['c4_heldout']['ppl']}
        config = read('.cache/proposalc/' + model + '/config.json')
        families[model] = {}
        for seed in [0, 1, 2]:
            name = f'validation/results/batch_lower_{model}_seed{seed}.json'
            record = read(name)
            assert record['status'] == 'completed' and record['model'] == model and record['seed'] == seed
            assert record['launch_sha256'] == sources['validation/batch_lower_boundary_launch.json']
            assert record['confirmation_opened'] is False and record['new_scoring_evaluations'] == 0
            assert record['gradient_updates'] == 0 and record['independent_calibration_opened'] is False
            for path, sha in record['inputs_sha256'].items():
                assert digest(ROOT / path) == sha, path
            assert record['validation_sha256'] == dense['validation_sha256']
            assert record['development_c4_sha256'] == dense['heldout_sha256']
            assert [p['rho'] for p in record['points']] == construction['ratios'][model]
            for point in record['points']:
                assert digest(ROOT / point['endpoint_path']) == point['endpoint_sha256']
                detail = point['construction']
                assert detail['support_cleanup_applied'] is False and detail['decoder_tiles'] == detail['tile_cap']
                assert all(r['status'] == 'passed' for r in point['packed_mapping_checks'].values())
                assert set(point['packed_mapping_checks']) == {r['key'] for r in detail['layers']}
                assert all(r['solver']['fits'] == 2 and r['solver']['anchored_after'] <= r['solver']['anchored_before'] * (1 + 1e-7) for r in detail['layers'])
                # The saved profile was built directly from the endpoint's
                # groups and shapes at construction; its enclosing raw record
                # and every tensor artifact are content-addressed above.
                layout = point['layout']
                assert layout['heads'] == detail['heads_per_block']
                assert layout['decoder_tiles'] == detail['decoder_tiles']
                assert all(op['m'] == detail['decoder_shapes'][op['key']][0] and op['n'] == detail['decoder_shapes'][op['key']][1]
                           for op in layout['ops'] if op['key'] in detail['decoder_shapes'])
                quality = {}
                for metric, value in reference.items():
                    score = point[metric]
                    assert len(score['window_nll']) == score['windows'] and all(math.isfinite(v) for v in score['window_nll'])
                    assert abs(math.log(score['ppl']) - sum(score['window_nll']) / score['windows']) < 2e-7
                    quality[metric] = {'ppl': score['ppl'], 'dense_ratio': score['ppl'] / value,
                                      'point_pass': score['ppl'] <= 1.1 * value}
                key = 'obs_parallel|' + str(point['rho'])
                families[model].setdefault(key, {'rho': point['rho'], 'method': 'cc_batch_obs', 'rows': []})['rows'].append({
                    'seed': seed, 'quality': quality, 'passes_both': all(r['point_pass'] for r in quality.values()),
                    'endpoint_path': point['endpoint_path'], 'endpoint_sha256': point['endpoint_sha256'],
                    'raw_record_path': name, 'decoder_tiles': detail['decoder_tiles']})
                layouts[model, key, seed] = layout
        for family in families[model].values():
            assert [r['seed'] for r in family['rows']] == [0, 1, 2]
            family['eligible'] = all(r['passes_both'] for r in family['rows'])
    result = copy.deepcopy(parent)
    result.update(created_utc=datetime.now(timezone.utc).isoformat(),
        parent_frontier_sha256=sources['validation/results/development_boundary_frontier.json'],
        source_sha256={**parent['source_sha256'], **launch['source_sha256']},
        source_records_sha256={**parent['source_records_sha256'], **sources},
        additional_batch_families=families,
        lower_batch_boundary_bracketed={model: not families[model]['obs_parallel|' + str(min(construction['ratios'][model]))]['eligible'] for model in families},
        primary_selection_workload=launch['primary_selection_workload'],
        main_result_gate_pass=False, minimum_cost_over_tested_grid_only=True)
    model_names = {'opt125': 'opt-125m', 'opt350': 'opt-350m'}
    choose = lambda rows: min(rows, key=lambda r: (r['worst_seed_cost'], r['family'], r['design']))
    for row in result['workloads']:
        model = model_names[row['model']]
        options = row['all_eligible_options']['2']
        for circuit in result['designs']:
            if not circuit['eligible'] or circuit['alpha'] != 2:
                continue
            for key, family in families[model].items():
                if not family['eligible']:
                    continue
                cycles = [generation_work(layouts[model, key, seed], kind=row['kind'], length=row['length'],
                    bandwidth=row['input_words_per_cycle'], cluster=circuit['cluster'])['cycles'] for seed in [0, 1, 2]]
                area = circuit['final_area_um2']
                options.append({'family': key, 'design': circuit['id'], 'area_um2': area, 'cycles': cycles,
                    'area_times_cycles': [v * area for v in cycles], 'worst_seed_cost': max(cycles) * area})
        row['descriptive_cc'] = choose(options)
    primary = launch['primary_selection_workload']
    for model in model_names:
        row = next(r for r in result['workloads'] if r['model'] == model and all(r[k] == v for k, v in primary.items()))
        options = [r for r in row['all_eligible_options']['2'] if r['family'].startswith('obs_parallel|')]
        result['primary_recipe'][model] = choose(options)['family']
    for row in result['workloads']:
        options = [r for r in row['all_eligible_options']['2'] if r['family'] == result['primary_recipe'][row['model']]]
        row['primary_cc'] = choose(options)
        for label in ['primary_cc', 'descriptive_cc']:
            cc = row[label]
            cc['paired_cost_ratios'] = [a / b for a, b in zip(cc['area_times_cycles'], row['direct']['area_times_cycles'])]
            cc['passes_all_development_seeds'] = max(cc['paired_cost_ratios']) < 1
            difference = cc['area_um2'] - row['direct']['area_um2']
            cc['common_unmodeled_cycle_allowance'] = ([(d - c) / difference for d, c in zip(row['direct']['area_times_cycles'], cc['area_times_cycles'])] if difference > 0 else None)
    result['primary_positive_workloads'] = [{k: r[k] for k in ['model', 'kind', 'length', 'input_words_per_cycle']}
        for r in result['workloads'] if r['primary_cc']['passes_all_development_seeds']]
    output.write_text(json.dumps(result, indent=2) + '\n')
    lines = ['# Symmetric batch/structural development frontier', '',
             'All fifteen lower CC endpoints, including failures, are retained. Eligibility requires all three seeds and both dense +10% limits. Selection is over the declared discrete grid only.', '',
             '| Model | Retention | Seed | WT PPL | C4 PPL | Both pass |', '|---|---:|---:|---:|---:|---|']
    for model, ff in families.items():
        for f in ff.values():
            for r in f['rows']:
                lines.append(f"| {model} | {f['rho']} | {r['seed']} | {r['quality']['validation']['ppl']:.5f} | {r['quality']['c4_development']['ppl']:.5f} | {r['passes_both']} |")
    lines += ['', '| Model | Workload | Words/clock | Selected CC | Best direct | Actual cost ratio range |', '|---|---|---:|---|---|---:|']
    for r in result['workloads']:
        ratios = r['primary_cc']['paired_cost_ratios']
        lines.append(f"| {r['model']} | {r['kind']} {r['length']} | {r['input_words_per_cycle']} | {r['primary_cc']['family']} | {r['direct']['family']} | {min(ratios):.6f}--{max(ratios):.6f} |")
    lines += ['', 'These are development observations. The 8-by-4 physical macro / 128-by-128 logical schedule remains a cross-scale sensitivity, not measured whole-chip acceleration.', '',
              '[Raw audit](results/complete_batch_boundary_frontier.json) | [Declared extension](BATCH_LOWER_BOUNDARY_EXTENSION.md)', '']
    (ROOT / 'validation/COMPLETE_BATCH_BOUNDARY_FRONTIER_REPORT.md').write_text('\n'.join(lines), encoding='utf8')
    print('SYMMETRIC BOUNDARY AUDITED', result['primary_recipe'], result['lower_batch_boundary_bracketed'], flush=True)


if __name__ == '__main__':
    main()

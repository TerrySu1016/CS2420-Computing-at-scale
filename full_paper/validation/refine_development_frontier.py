"""Add the finer structural grid and rejoin both execution sensitivities."""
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
    launchpath = ROOT / 'validation/refined_frontier_analysis_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in launch['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    frontpath = ROOT / 'validation/results/refined_development_frontier.json'
    servicepath = ROOT / 'validation/results/refined_service_sensitivities.json'
    assert not frontpath.exists() and not servicepath.exists(), 'Preserve refined analysis'
    sources = {str(launchpath.relative_to(ROOT)): digest(launchpath)}
    def read(name, lines=False):
        path = ROOT / name
        sources[name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    parent = read('validation/results/complete_batch_boundary_frontier.json')
    services = read('validation/results/complete_batch_service_sensitivities.json')
    assert parent['status'] == 'audited' and services['status'] == 'completed'
    for record in [parent, services]:
        assert record['confirmation_opened'] is False
        for category in ['source_sha256', 'source_records_sha256']:
            for name, sha in record[category].items():
                assert digest(ROOT / name) == sha, name
    midpoint = read('validation/opt125_head_midpoints_launch.json')
    for name, sha in {**midpoint['source_sha256'], **midpoint['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    assert midpoint['ratios'] == [.825, .830, .835, .840] and midpoint['seeds'] == [0, 1, 2]
    dense = next(r for r in read('validation/results/phase3.jsonl', True) if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
    reference = {'validation': dense['validation']['ppl'], 'c4_development': dense['c4_heldout']['ppl']}
    config = read('.cache/proposalc/opt-125m/config.json')
    families, layouts = {}, {}
    for seed in [0, 1, 2]:
        raw = read(f'validation/results/opt125_head_midpoints_seed{seed}.json')
        original = read(f'validation/results/opt125_head_grid_seed{seed}.json')
        assert raw['status'] == 'completed' and raw['seed'] == seed
        assert raw['confirmation_opened'] is False and raw['gradient_updates'] == 0 and raw['new_scoring_evaluations'] == 0
        assert raw['launch_sha256'] == sources['validation/opt125_head_midpoints_launch.json']
        assert raw['parent_result_sha256'] == sources[f'validation/results/opt125_head_grid_seed{seed}.json']
        assert raw['candidate_sha256'] == original['candidate_sha256'] == digest(ROOT / raw['candidate_path'])
        assert raw['validation_sha256'] == dense['validation_sha256']
        assert raw['development_c4_sha256'] == dense['heldout_sha256']
        assert [p['rho'] for p in raw['points']] == midpoint['ratios']
        for point in raw['points']:
            assert digest(ROOT / point['endpoint_path']) == point['endpoint_sha256']
            detail = point['construction']
            assert detail['support_cleanup_applied'] is False and detail['endpoint_format'] == 'decoder_state'
            layout = build_layout(config, detail['decoder_shapes'], {}, detail['heads_per_block'])
            assert layout == point['layout'] and layout['decoder_tiles'] == detail['decoder_tiles'] <= detail['tile_cap']
            key = 'heads_ffn|' + str(point['rho'])
            quality = {}
            for name, value in reference.items():
                score = point[name]
                assert len(score['window_nll']) == score['windows'] and all(math.isfinite(v) for v in score['window_nll'])
                assert abs(math.log(score['ppl']) - sum(score['window_nll']) / score['windows']) < 2e-7
                quality[name] = {'ppl': score['ppl'], 'dense_ratio': score['ppl'] / value,
                                 'point_pass': score['ppl'] <= 1.1 * value}
            families.setdefault(key, {'rho': point['rho'], 'method': 'heads_ffn', 'rows': []})['rows'].append({
                'seed': seed, 'quality': quality, 'passes_both': all(r['point_pass'] for r in quality.values()),
                'decoder_tiles': detail['decoder_tiles'], 'remaining_heads': sum(detail['heads_per_block']),
                'endpoint_path': point['endpoint_path'], 'endpoint_sha256': point['endpoint_sha256']})
            layouts[key, seed] = layout
    for family in families.values():
        assert [r['seed'] for r in family['rows']] == [0, 1, 2]
        family['eligible'] = all(r['passes_both'] for r in family['rows'])
    result = copy.deepcopy(parent)
    result.update(created_utc=datetime.now(timezone.utc).isoformat(), additional_opt125_head_midpoints=families,
        source_sha256={**parent['source_sha256'], **launch['source_sha256']},
        source_records_sha256={**parent['source_records_sha256'], **sources},
        parent_frontier_sha256=sources['validation/results/complete_batch_boundary_frontier.json'])
    choose = lambda rows: min(rows, key=lambda r: (r['worst_seed_cost'], r['family'], r['design']))
    for row in result['workloads']:
        if row['model'] == 'opt125':
            for circuit in result['designs']:
                if not circuit['eligible'] or circuit['alpha'] != 1:
                    continue
                for key, family in families.items():
                    if not family['eligible']:
                        continue
                    cycles = [generation_work(layouts[key, seed], kind=row['kind'], length=row['length'],
                        bandwidth=row['input_words_per_cycle'], cluster=circuit['cluster'])['cycles'] for seed in [0, 1, 2]]
                    area = circuit['final_area_um2']
                    row['all_eligible_options']['1'].append({'family': key, 'design': circuit['id'], 'area_um2': area,
                        'cycles': cycles, 'area_times_cycles': [v * area for v in cycles], 'worst_seed_cost': max(cycles) * area})
        row['direct'] = choose(row['all_eligible_options']['1'])
        for label in ['primary_cc', 'descriptive_cc']:
            cc = row[label]
            cc['paired_cost_ratios'] = [a / b for a, b in zip(cc['area_times_cycles'], row['direct']['area_times_cycles'])]
            cc['passes_all_development_seeds'] = max(cc['paired_cost_ratios']) < 1
            difference = cc['area_um2'] - row['direct']['area_um2']
            cc['common_unmodeled_cycle_allowance'] = ([(d - c) / difference for d, c in zip(row['direct']['area_times_cycles'], cc['area_times_cycles'])] if difference > 0 else None)
    result['primary_positive_workloads'] = [{k: r[k] for k in ['model', 'kind', 'length', 'input_words_per_cycle']}
        for r in result['workloads'] if r['primary_cc']['passes_all_development_seeds']]
    frontpath.write_text(json.dumps(result, indent=2) + '\n')
    refined = copy.deepcopy(services)
    refined.update(created_utc=datetime.now(timezone.utc).isoformat(),
        parent_service_sha256=sources['validation/results/complete_batch_service_sensitivities.json'],
        source_sha256={**services['source_sha256'], **launch['source_sha256']},
        source_records_sha256={**services['source_records_sha256'], **sources,
                              str(frontpath.relative_to(ROOT)): digest(frontpath)},
        prior_mapping_and_service_proofs_reused_exactly=True, direct_frontier_refined=True)
    def baseline(model, row):
        name = {'opt-125m': 'opt125', 'opt-350m': 'opt350'}[model]
        return next(r for r in result['workloads'] if r['model'] == name and all(r[k] == row[k] for k in ['kind', 'length', 'input_words_per_cycle']))
    for entry in refined['service_records']:
        for row in entry['workloads']:
            direct = baseline(entry['model'], row)['direct']
            row['strongest_direct_family'] = direct['family']
            row['cost_ratio_to_strongest_direct'] = row['best_measured_packed_area_um2'] * row['compacted_service_cycles'] / direct['area_times_cycles'][entry['seed']]
    for row in refined['oracle_records']:
        direct = baseline(row['model'], row)['direct']
        row['strongest_direct'] = direct
        ratios = [a / b for a, b in zip(row['best_oracle']['costs'], direct['area_times_cycles'])]
        row['paired_oracle_cost_ratios'] = ratios
        row['oracle_loses_every_seed'] = min(ratios) >= 1
    servicepath.write_text(json.dumps(refined, indent=2) + '\n')
    lines = ['# Refined final development frontier', '',
        'The four additional 125M structural budgets close a coarse sampling gap. Every earlier endpoint, both lower-budget extensions, ten physical implementations and both service sensitivities remain represented. Independent confirmation is still unopened.', '',
        '| Retention | Seed | WT PPL | C4 PPL | Both pass |', '|---:|---:|---:|---:|---|']
    for family in families.values():
        for r in family['rows']:
            lines.append(f"| {family['rho']} | {r['seed']} | {r['quality']['validation']['ppl']:.5f} | {r['quality']['c4_development']['ppl']:.5f} | {r['passes_both']} |")
    lines += ['', '| Model | Workload | Words/clock | CC | Strong direct | Actual ratio range | Free-selector oracle range |', '|---|---|---:|---|---|---:|---:|']
    names = {'opt125': 'opt-125m', 'opt350': 'opt-350m'}
    for row in result['workloads']:
        cc = row['primary_cc']
        oracle = next(r for r in refined['oracle_records'] if r['model'] == names[row['model']] and r['family'] == cc['family']
                      and all(r[k] == row[k] for k in ['kind', 'length', 'input_words_per_cycle']))
        a, b = cc['paired_cost_ratios'], oracle['paired_oracle_cost_ratios']
        lines.append(f"| {row['model']} | {row['kind']} {row['length']} | {row['input_words_per_cycle']} | {cc['family']} | {row['direct']['family']} | {min(a):.6f}--{max(a):.6f} | {min(b):.6f}--{max(b):.6f} |")
    lines += ['', 'The oracle is an intentionally optimistic synthetic execution sensitivity. All cost conclusions retain the small-macro / logical-array and single-corner limitations.', '',
        '[Actual frontier](results/refined_development_frontier.json) | [Complete service audit](results/refined_service_sensitivities.json)', '']
    (ROOT / 'validation/REFINED_DEVELOPMENT_FRONTIER_REPORT.md').write_text('\n'.join(lines), encoding='utf8')
    print('REFINED DEVELOPMENT COMPLETE', result['primary_recipe'], len(result['primary_positive_workloads']), flush=True)


if __name__ == '__main__':
    main()

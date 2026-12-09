"""Retain the original full frontier and add the lower head/FFN budgets."""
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
from validation.prepare_main_confirmation import local_sources


def main():
    output = ROOT / 'validation/results/development_boundary_frontier.json'
    if output.exists():
        raise RuntimeError('Preserve the development boundary audit')
    sources = {}
    def read(name, lines=False):
        path = ROOT / name
        sources[name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    parent = read('validation/results/final_development_frontier.json')
    assert parent['status'] == 'audited' and parent['confirmation_opened'] is False
    for key in ['source_sha256', 'source_records_sha256']:
        for name, sha in parent[key].items():
            assert digest(ROOT / name) == sha, name
    launchpath = 'validation/opt350_head_boundary_launch.json'
    launch = read(launchpath)
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    assert launch['ratios'] == [.80, .825, .85, .875] and launch['seeds'] == [0, 1, 2]
    dense = next(r for r in read('validation/results/opt350_phase4.jsonl', True)
                 if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
    reference = {'validation': dense['validation']['ppl'], 'c4_development': dense['c4_heldout']['ppl']}
    config = read('.cache/proposalc/opt-350m/config.json')
    families, layouts = {}, {}
    for seed in [0, 1, 2]:
        record = read(f'validation/results/opt350_head_boundary_seed{seed}.json')
        originalpath = f'validation/results/opt350_head_ffn_seed{seed}.json'
        original = read(originalpath)
        assert record['status'] == original['status'] == 'completed'
        assert record['seed'] == original['seed'] == seed
        assert record['parent_result_sha256'] == sources[originalpath]
        assert record['launch_sha256'] == sources[launchpath]
        assert record['parent_launch_sha256'] == launch['parent_launch_sha256']
        assert record['candidate_scores_reused_exactly'] is True and record['new_scoring_evaluations'] == 0
        assert record['candidate_sha256'] == original['candidate_sha256'] == digest(ROOT / record['candidate_path'])
        assert record['validation_sha256'] == dense['validation_sha256']
        assert record['development_c4_sha256'] == dense['heldout_sha256']
        assert [p['rho'] for p in record['points']] == launch['ratios']
        for point in record['points']:
            assert digest(ROOT / point['endpoint_path']) == point['endpoint_sha256']
            assert point['choice']['proxy'] <= point['pure_ffn_proxy_control']['proxy'] + 1e-12
            hw = point['hardware']
            assert hw['heads_per_block'] == [len(c['heads']) for c in point['choice']['choices']]
            layout = build_layout(config, hw['shapes'], {}, hw['heads_per_block'])
            assert layout['decoder_tiles'] == hw['decoder_tiles'] == point['choice']['decoder_tiles']
            key = 'heads_ffn|' + str(point['rho'])
            quality = {}
            for metric, value in reference.items():
                score = point[metric]
                assert len(score['window_nll']) == score['windows']
                assert all(math.isfinite(x) for x in score['window_nll'])
                assert abs(math.log(score['ppl']) - sum(score['window_nll']) / score['windows']) < 2e-7
                quality[metric] = {'ppl': score['ppl'], 'dense_ratio': score['ppl'] / value,
                                   'point_pass': score['ppl'] <= 1.1 * value}
            families.setdefault(key, {'method': 'heads_ffn', 'rho': point['rho'], 'rows': []})['rows'].append({
                'seed': seed, 'quality': quality, 'passes_both': all(r['point_pass'] for r in quality.values()),
                'endpoint_path': point['endpoint_path'], 'endpoint_sha256': point['endpoint_sha256'],
                'decoder_tiles': hw['decoder_tiles'], 'remaining_heads': sum(hw['heads_per_block'])})
            layouts[key, seed] = layout
    for family in families.values():
        assert [r['seed'] for r in family['rows']] == [0, 1, 2]
        family['eligible'] = all(r['passes_both'] for r in family['rows'])
    result = copy.deepcopy(parent)
    result.update(created_utc=datetime.now(timezone.utc).isoformat(),
                  parent_frontier_sha256=sources['validation/results/final_development_frontier.json'],
                  source_records_sha256={**parent['source_records_sha256'], **sources},
                  source_sha256=local_sources(ROOT, ['validation/summarize_head_boundary.py']),
                  opt350_additional_head_families=families, minimum_cost_over_tested_grid_only=True)
    for row in result['workloads']:
        options = row['all_eligible_options']
        direct = options['1'] if '1' in options else options[1]
        packed = options['2'] if '2' in options else options[2]
        if row['model'] == 'opt350':
            for circuit in result['designs']:
                if not circuit['eligible'] or circuit['alpha'] != 1:
                    continue
                for key, family in families.items():
                    if not family['eligible']:
                        continue
                    cycles = [generation_work(layouts[key, seed], kind=row['kind'], length=row['length'],
                        bandwidth=row['input_words_per_cycle'], cluster=circuit['cluster'])['cycles'] for seed in [0, 1, 2]]
                    area = circuit['final_area_um2']
                    direct.append({'family': key, 'design': circuit['id'], 'area_um2': area, 'cycles': cycles,
                                   'area_times_cycles': [v * area for v in cycles], 'worst_seed_cost': max(cycles) * area})
        select = lambda entries: min(entries, key=lambda r: (r['worst_seed_cost'], r['family'], r['design']))
        row['direct'] = select(direct)
        primary = [r for r in packed if r['family'] == result['primary_recipe'][row['model']]]
        row['primary_cc'] = select(primary) if primary else None
        row['descriptive_cc'] = select(packed) if packed else None
        for label in ['primary_cc', 'descriptive_cc']:
            cc = row[label]
            if cc is None:
                continue
            cc['paired_cost_ratios'] = [a / b for a, b in zip(cc['area_times_cycles'], row['direct']['area_times_cycles'])]
            cc['passes_all_development_seeds'] = max(cc['paired_cost_ratios']) < 1
            difference = cc['area_um2'] - row['direct']['area_um2']
            cc['common_unmodeled_cycle_allowance'] = (
                [(d - c) / difference for d, c in zip(row['direct']['area_times_cycles'], cc['area_times_cycles'])]
                if difference > 0 else None)
    result['primary_positive_workloads'] = [{k: r[k] for k in ['model', 'kind', 'length', 'input_words_per_cycle']}
        for r in result['workloads'] if r['primary_cc'] and r['primary_cc']['passes_all_development_seeds']]
    result['lower_structural_boundary_bracketed'] = {
        'opt-350m': not families['heads_ffn|0.8']['eligible'],
        'opt-125m': not result['opt125_head_families']['heads_ffn|0.775']['eligible']}
    output.write_text(json.dumps(result, indent=2) + '\n')
    text = '# Development frontier after completing the lower structural grid\n\n'
    text += 'The additional 350M budgets reuse the original candidate scores exactly. All three seeds and both dense +10% limits are required. The original alternatives and fixed batch-OBS interpretation remain in this audit. These are development observations, not independent confirmation.\n\n'
    text += '| Retention | Seed | WT PPL | C4 PPL | Both pass |\n|---|---:|---:|---:|---|\n'
    for family in families.values():
        for r in family['rows']:
            text += f"| {family['rho']} | {r['seed']} | {r['quality']['validation']['ppl']:.5f} | {r['quality']['c4_development']['ppl']:.5f} | {r['passes_both']} |\n"
    text += '\n| Model | Workload | Input words/clock | Best direct family | Primary CC cost-ratio range |\n|---|---|---:|---|---|\n'
    for r in result['workloads']:
        cc = r['primary_cc']
        value = 'Quality gate failed' if cc is None else f"{min(cc['paired_cost_ratios']):.6f} to {max(cc['paired_cost_ratios']):.6f}"
        text += f"| {r['model']} | {r['kind']} {r['length']} | {r['input_words_per_cycle']} | {r['direct']['family']} | {value} |\n"
    text += '\nMinimum means minimum among the tested methods, budgets and implementations, not a global optimum. Area-times-cycles remains an 8-by-4 physical macro joined to a 128-by-128 logical schedule; memory and full-array physical costs are unmeasured.\n\n'
    text += '[Full audit](results/development_boundary_frontier.json) | [Declared extension](OPT350_HEAD_BOUNDARY_EXTENSION.md)\n'
    (ROOT / 'validation/DEVELOPMENT_BOUNDARY_FRONTIER_REPORT.md').write_text(text, encoding='utf8')
    print('DEVELOPMENT BOUNDARY AUDITED', result['lower_structural_boundary_bracketed'], len(result['primary_positive_workloads']), flush=True)


if __name__ == '__main__':
    main()

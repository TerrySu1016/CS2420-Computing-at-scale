"""Compare the free-selection execution oracle with the complete development grid."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.main_cost_layout import build_layout, generation_work
from validation.perfect_service_oracle import perfect_service_layout
from validation.prepare_phase3 import digest


def main():
    launchpath = ROOT / 'validation/perfect_service_oracle_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in launch['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    output = ROOT / 'validation/results/perfect_service_development.json'
    if output.exists():
        raise RuntimeError('Preserve the original free-selection sensitivity')
    sources = {str(launchpath.relative_to(ROOT)): digest(launchpath)}
    def read(name, lines=False):
        path = ROOT / name
        sources[name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    frontier = read('validation/results/development_boundary_frontier.json')
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    designs = [d for d in frontier['designs'] if d['eligible'] and d['alpha'] == 1]
    assert len(designs) == 5
    torch.set_num_threads(2)
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'source_records_sha256': sources, 'source_sha256': launch['source_sha256'],
              'new_quality_evaluations': 0, 'confirmation_opened': False,
              'empirical_implementation': False, 'records': [], 'main_result_gate_pass': False}
    for model, family, filename in launch['families']:
        raw = read('validation/results/' + filename, True)
        assert len(raw) == 3 and all(r['status'] == 'completed' for r in raw)
        assert sorted(r['config']['seed'] for r in raw) == [0, 1, 2]
        config = read('.cache/proposalc/' + model + '/config.json')
        h, w, layers, heads = [config[k] for k in ['hidden_size', 'ffn_dim', 'num_hidden_layers', 'num_attention_heads']]
        shapes = {f'{i}.{name}': shape for i in range(layers) for name, shape in {
            'fc1': [w, h], 'fc2': [h, w], **{f'self_attn.{p}_proj': [h, h] for p in ['q', 'k', 'v', 'out']}}.items()}
        layouts = []
        endpoints = []
        for result in sorted(raw, key=lambda r: r['config']['seed']):
            path = ROOT / result['endpoint_path']
            assert digest(path) == result['endpoint_sha256']
            saved = torch.load(path, map_location='cpu', weights_only=True)
            for key, item in saved.items():
                assert list(item['weights'].shape) == shapes[key]
            layout = build_layout(config, shapes, {k: v['groups'] for k, v in saved.items()}, [heads] * layers)
            layouts.append(perfect_service_layout(layout))
            endpoints.append({'seed': result['config']['seed'], 'path': result['endpoint_path'], 'sha256': result['endpoint_sha256']})
            del saved
        model_key = {'opt-125m': 'opt125', 'opt-350m': 'opt350'}[model]
        for baseline in [r for r in frontier['workloads'] if r['model'] == model_key]:
            choices = []
            for design in designs:
                values = [generation_work(layout, kind=baseline['kind'], length=baseline['length'],
                    bandwidth=baseline['input_words_per_cycle'], cluster=design['cluster'])['cycles'] for layout in layouts]
                costs = [v * design['final_area_um2'] for v in values]
                choices.append({'design': design['id'], 'cycles': values, 'costs': costs,
                                'worst_seed_cost': max(costs), 'area_um2': design['final_area_um2']})
            best = min(choices, key=lambda c: (c['worst_seed_cost'], c['design']))
            direct = baseline['direct']
            ratios = [a / b for a, b in zip(best['costs'], direct['area_times_cycles'])]
            record['records'].append({'model': model, 'family': family, 'endpoints': endpoints,
                **{k: baseline[k] for k in ['kind', 'length', 'input_words_per_cycle']},
                'quality_eligible': any(r['family'] == family for r in baseline['all_eligible_options']['2']),
                'strongest_direct': direct, 'all_oracle_options': choices, 'best_oracle': best,
                'paired_oracle_cost_ratios': ratios, 'oracle_loses_every_seed': min(ratios) >= 1})
        output.write_text(json.dumps(record, indent=2) + '\n')
        print('PERFECT SERVICE FAMILY AUDITED', model, family, flush=True)
    assert len(record['records']) == 36
    record.update(status='completed', finished_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Optimistic execution lower-cost sensitivity conditional on tested endpoints, fixed tiling and serial operator schedule; not a universal CC impossibility result.')
    output.write_text(json.dumps(record, indent=2) + '\n')
    lines = ['# Perfect-service development sensitivity', '',
             'All original CC weights and packed tile counts are fixed. Selection, row-dependent gather and selector metadata are free; CC receives the best direct macro area. This is an optimistic synthetic cost, not achieved hardware.', '',
             '| Model / recipe | Workload | Words/clock | Quality eligible | Best direct | Oracle/direct range |',
             '|---|---|---:|---|---|---:|']
    for r in record['records']:
        ratios = r['paired_oracle_cost_ratios']
        lines.append(f"| {r['model']} / {r['family']} | {r['kind']} {r['length']} | {r['input_words_per_cycle']} | {r['quality_eligible']} | {r['strongest_direct']['family']} | {min(ratios):.6f}--{max(ratios):.6f} |")
    lines += ['', 'Ratios above one favor the strong structural control. The scope is the fixed arithmetic/tiling/preload contract, not all architectures or possible CC quality endpoints.', '',
              '[Raw record](results/perfect_service_development.json) | [Protocol](PERFECT_SERVICE_ORACLE_PROTOCOL.md)', '']
    (ROOT / 'validation/PERFECT_SERVICE_DEVELOPMENT_REPORT.md').write_text('\n'.join(lines), encoding='utf8')


if __name__ == '__main__':
    main()

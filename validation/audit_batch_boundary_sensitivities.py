"""Extend both service sensitivities to every declared lower-batch endpoint."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.audit_unused_candidate_service import selected_arities, saved_cycles
from validation.main_cost_layout import build_layout, generation_work
from validation.perfect_service_oracle import perfect_service_layout
from validation.prepare_phase3 import digest
from validation.run_opt import digest_tensor


def main():
    launchpath = ROOT / 'validation/batch_service_sensitivity_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in launch['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    output = ROOT / 'validation/results/complete_batch_service_sensitivities.json'
    if output.exists():
        raise RuntimeError('Preserve complete service sensitivity')
    sources = {str(launchpath.relative_to(ROOT)): digest(launchpath)}
    def read(name):
        path = ROOT / name
        sources[name] = digest(path)
        return json.loads(path.read_text())
    frontier = read('validation/results/complete_batch_boundary_frontier.json')
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    old_frontier = read('validation/results/development_boundary_frontier.json')
    assert [r['direct'] for r in frontier['workloads']] == [r['direct'] for r in old_frontier['workloads']]
    service = read('validation/results/unused_candidate_service.json')
    oracle = read('validation/results/perfect_service_development.json')
    for parent in [service, oracle]:
        assert parent['status'] == 'completed' and parent['confirmation_opened'] is False
        for category in ['source_sha256', 'source_records_sha256']:
            for name, sha in parent[category].items():
                assert digest(ROOT / name) == sha, name
    assert len(service['records']) == 9 and len(oracle['records']) == 36
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'source_records_sha256': sources, 'source_sha256': launch['source_sha256'],
              'new_quality_evaluations': 0, 'confirmation_opened': False,
              'new_gpu_inference': False, 'quality_endpoints_unchanged': True,
              'main_result_gate_pass': False, 'oracle_is_empirical': False,
              'service_records': copy.deepcopy(service['records']), 'oracle_records': copy.deepcopy(oracle['records'])}
    torch.set_num_threads(2)
    def save():
        output.write_text(json.dumps(record, indent=2) + '\n')
    save()
    for model, families in frontier['additional_batch_families'].items():
        model_key = {'opt-125m': 'opt125', 'opt-350m': 'opt350'}[model]
        config = read('.cache/proposalc/' + model + '/config.json')
        baselines = [r for r in frontier['workloads'] if r['model'] == model_key]
        for family_name, family in families.items():
            layouts, endpoints = [], []
            for point in family['rows']:
                path = ROOT / point['endpoint_path']
                assert digest(path) == point['endpoint_sha256']
                raw = read(point['raw_record_path'])
                actual = next(p for p in raw['points'] if p['rho'] == family['rho'])
                detail = actual['construction']
                expected = {r['key']: r for r in detail['layers']}
                saved = torch.load(path, map_location='cpu', weights_only=True)
                groups, rowprofiles, proof = {}, {}, []
                assert set(saved) == set(expected)
                for key, item in saved.items():
                    assert list(item['weights'].shape) == detail['decoder_shapes'][key]
                    assert digest_tensor(item['weights']) == expected[key]['weight_sha256']
                    assert digest_tensor(item['keep']) == expected[key]['mask_sha256']
                    assert torch.all(item['weights'][~item['keep']] == 0)
                    groups[key] = item['groups']
                    rowprofiles[key], omitted, checked = selected_arities(item['keep'].numpy(), item['groups'])
                    proof.append({'key': key, 'omitted_candidate_words_per_token': omitted,
                        'selected_input_identity_checks': checked,
                        'group_row_tiles': sum(len(r['arities']) for r in rowprofiles[key])})
                layout = build_layout(config, detail['decoder_shapes'], groups, detail['heads_per_block'])
                assert layout == actual['layout']
                layouts.append(perfect_service_layout(layout))
                endpoints.append({'seed': point['seed'], 'path': point['endpoint_path'], 'sha256': point['endpoint_sha256']})
                entry = {'model': model, 'family': family_name, 'seed': point['seed'],
                    'endpoint_path': point['endpoint_path'], 'endpoint_sha256': point['endpoint_sha256'],
                    'mapping_identity_checks': proof, 'workloads': []}
                ops = {o['key']: o for o in layout['ops']}
                final = {f"{config['num_hidden_layers'] - 1}.{n}" for n in ['self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']}
                for baseline in baselines:
                    for cluster in [1, 4, 8]:
                        kind, length, bandwidth = baseline['kind'], baseline['length'], baseline['input_words_per_cycle']
                        old = generation_work(layout, kind=kind, length=length, bandwidth=bandwidth, cluster=cluster)
                        savings = sum(saved_cycles(ops[key], rows, tokens=1 if kind == 'decode' or key in final else length,
                            bandwidth=bandwidth, cluster=cluster) for key, rows in rowprofiles.items())
                        designs = [d for d in frontier['designs'] if d['eligible'] and d['alpha'] == 2 and d['cluster'] == cluster]
                        area = min(d['final_area_um2'] for d in designs)
                        entry['workloads'].append({'kind': kind, 'length': length, 'input_words_per_cycle': bandwidth,
                            'cluster': cluster, 'original_cycles': old['cycles'], 'cycles_saved': savings,
                            'compacted_service_cycles': old['cycles'] - savings, 'quality_eligible': family['eligible'],
                            'best_measured_packed_area_um2': area, 'strongest_direct_family': baseline['direct']['family'],
                            'cost_ratio_to_strongest_direct': area * (old['cycles'] - savings) / baseline['direct']['area_times_cycles'][point['seed']]})
                record['service_records'].append(entry)
                save()
                print('LOWER BATCH SERVICE AUDITED', model, family_name, point['seed'], flush=True)
                del saved
            for baseline in baselines:
                choices = []
                for design in [d for d in frontier['designs'] if d['eligible'] and d['alpha'] == 1]:
                    cycles = [generation_work(layout, kind=baseline['kind'], length=baseline['length'],
                        bandwidth=baseline['input_words_per_cycle'], cluster=design['cluster'])['cycles'] for layout in layouts]
                    costs = [v * design['final_area_um2'] for v in cycles]
                    choices.append({'design': design['id'], 'cycles': cycles, 'costs': costs,
                        'worst_seed_cost': max(costs), 'area_um2': design['final_area_um2']})
                best = min(choices, key=lambda c: (c['worst_seed_cost'], c['design']))
                ratios = [a / b for a, b in zip(best['costs'], baseline['direct']['area_times_cycles'])]
                record['oracle_records'].append({'model': model, 'family': family_name, 'endpoints': endpoints,
                    **{k: baseline[k] for k in ['kind', 'length', 'input_words_per_cycle']},
                    'quality_eligible': family['eligible'], 'strongest_direct': baseline['direct'],
                    'all_oracle_options': choices, 'best_oracle': best,
                    'paired_oracle_cost_ratios': ratios, 'oracle_loses_every_seed': min(ratios) >= 1})
            save()
    assert len(record['service_records']) == 24 and len(record['oracle_records']) == 96
    record.update(status='completed', finished_utc=datetime.now(timezone.utc).isoformat(),
        scope='Actual endpoint masks; lossless omission retains old metadata charge. Oracle grants free selection and direct macro area. Neither sensitivity establishes unmeasured whole-chip acceleration.')
    save()
    lines = ['# Complete service sensitivities', '',
        'All original nine and fifteen additional CC endpoints are included. Direct comparators are unchanged from the completed structural frontier. Quality failures remain visible.', '',
        '| Model / family | Workload | Words/clock | Quality eligible | Oracle/direct range |', '|---|---|---:|---|---:|']
    for row in record['oracle_records']:
        ratios = row['paired_oracle_cost_ratios']
        lines.append(f"| {row['model']} / {row['family']} | {row['kind']} {row['length']} | {row['input_words_per_cycle']} | {row['quality_eligible']} | {min(ratios):.6f}--{max(ratios):.6f} |")
    lines += ['', 'The full mask identity counts, omitted candidates, per-seed service schedules and every physical implementation choice are retained in the [raw audit](results/complete_batch_service_sensitivities.json).', '',
        'The oracle can exclude input-selection optimization only within the declared fixed arithmetic, tiling, preload and serial scheduling contract. It is not an impossibility claim for CC in general.', '']
    (ROOT / 'validation/COMPLETE_BATCH_SERVICE_REPORT.md').write_text('\n'.join(lines), encoding='utf8')


if __name__ == '__main__':
    main()

"""Keep every selected input identical; recount a conservatively charged stream."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from hardware.generation_cost_core import tile
from hardware.weight_stationary_schedule import preload_cycles
from validation.main_cost_layout import build_layout, generation_work
from validation.prepare_phase3 import digest


def selected_arities(keep, groups, row_size=128):
    mask = np.asarray(keep, dtype=bool)
    assert sorted(j for g in groups for j in g) == list(range(mask.shape[1]))
    rows, omitted, checks = [], 0, 0
    for r0 in range(0, len(mask), row_size):
        block = mask[r0:r0 + row_size]
        arities = []
        for group in groups:
            original = block[:, group]
            assert np.all(original.sum(axis=1) == 1)
            live = np.flatnonzero(original.any(axis=0))
            assert 1 <= len(live) <= len(group) <= 2
            selected = np.asarray(group)[original.argmax(axis=1)]
            new_group = np.asarray(group)[live]
            compact = original[:, live]
            assert np.array_equal(selected, new_group[compact.argmax(axis=1)])
            arities.append(len(live))
            omitted += len(group) - len(live)
            checks += len(block)
        rows.append({'rows': len(block), 'arities': arities})
    return rows, omitted, checks


def saved_cycles(profile, rows, *, tokens, bandwidth, cluster):
    """Same physical rows/columns/weights; preserve old metadata preload cost."""
    saved = 0
    for row in rows:
        for index, old in enumerate(profile['chunks']):
            original = tuple(old['arities'])
            compact = tuple(row['arities'][index * 128:(index + 1) * 128])
            assert len(compact) == len(original) and all(a <= b for a, b in zip(compact, original))
            if compact == original:
                continue
            before = tile(original, row['rows'], profile['n'], tokens, bandwidth, old['mapped'], cluster)[0]
            after = tile(compact, row['rows'], profile['n'], tokens, bandwidth, old['mapped'], cluster)[0]
            p0 = preload_cycles(row['rows'], original, profile['n'], 128, mapped=old['mapped'])['preload_cycles']
            p1 = preload_cycles(row['rows'], compact, profile['n'], 128, mapped=old['mapped'])['preload_cycles']
            after += p0 - p1
            saved += max(0, before - after)
    return saved


def main():
    launchpath = ROOT / 'validation/unused_candidate_service_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in launch['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    output = ROOT / 'validation/results/unused_candidate_service.json'
    if output.exists():
        raise RuntimeError('Preserve lossless service audit')
    frontierpath = ROOT / 'validation/results/development_boundary_frontier.json'
    frontier = json.loads(frontierpath.read_text())
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    torch.set_num_threads(2)
    sources = {str(frontierpath.relative_to(ROOT)): digest(frontierpath), str(launchpath.relative_to(ROOT)): digest(launchpath)}
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'source_records_sha256': sources, 'source_sha256': launch['source_sha256'],
              'new_quality_evaluations': 0, 'confirmation_opened': False, 'records': [],
              'quality_endpoints_unchanged': True, 'main_result_gate_pass': False}
    for model, family, filename in launch['families']:
        rawpath = ROOT / 'validation/results' / filename
        sources[str(rawpath.relative_to(ROOT))] = digest(rawpath)
        raw = list(map(json.loads, rawpath.read_text().splitlines()))
        assert len(raw) == 3 and all(r['status'] == 'completed' for r in raw)
        assert sorted(r['config']['seed'] for r in raw) == [0, 1, 2]
        configpath = ROOT / '.cache/proposalc' / model / 'config.json'
        config = json.loads(configpath.read_text())
        sources[str(configpath.relative_to(ROOT))] = digest(configpath)
        h, w, layers, heads = [config[k] for k in ['hidden_size', 'ffn_dim', 'num_hidden_layers', 'num_attention_heads']]
        shapes = {f'{i}.{name}': shape for i in range(layers) for name, shape in {
            'fc1': [w, h], 'fc2': [h, w], **{f'self_attn.{p}_proj': [h, h] for p in ['q', 'k', 'v', 'out']}}.items()}
        for result in sorted(raw, key=lambda r: r['config']['seed']):
            endpoint = ROOT / result['endpoint_path']
            assert digest(endpoint) == result['endpoint_sha256']
            saved = torch.load(endpoint, map_location='cpu', weights_only=True)
            groups, rowprofiles, proof = {}, {}, []
            for key, item in saved.items():
                assert list(item['weights'].shape) == shapes[key]
                assert torch.all(item['weights'][~item['keep']] == 0)
                groups[key] = item['groups']
                rowprofiles[key], omitted, checked = selected_arities(item['keep'].numpy(), item['groups'])
                proof.append({'key': key, 'omitted_candidate_words_per_token': omitted,
                              'selected_input_identity_checks': checked,
                              'group_row_tiles': sum(len(r['arities']) for r in rowprofiles[key])})
            layout = build_layout(config, shapes, groups, [heads] * layers)
            ops = {o['key']: o for o in layout['ops']}
            entry = {'model': model, 'family': family, 'seed': result['config']['seed'],
                     'endpoint_path': result['endpoint_path'], 'endpoint_sha256': result['endpoint_sha256'],
                     'mapping_identity_checks': proof, 'workloads': []}
            final = {f'{layers - 1}.{n}' for n in ['self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']}
            for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
                for bandwidth in [64, 128, 256]:
                    model_key = {'opt-125m': 'opt125', 'opt-350m': 'opt350'}[model]
                    baseline = next(r for r in frontier['workloads'] if r['model'] == model_key
                                    and r['kind'] == kind and r['length'] == length and r['input_words_per_cycle'] == bandwidth)
                    quality_eligible = any(o['family'] == family for o in baseline['all_eligible_options']['2'])
                    for cluster in [1, 4, 8]:
                        old = generation_work(layout, kind=kind, length=length, bandwidth=bandwidth, cluster=cluster)
                        savings = sum(saved_cycles(ops[key], rows,
                            tokens=1 if kind == 'decode' or key in final else length,
                            bandwidth=bandwidth, cluster=cluster) for key, rows in rowprofiles.items())
                        circuits = [d for d in frontier['designs'] if d['eligible'] and d['alpha'] == 2 and d['cluster'] == cluster]
                        area = min(d['final_area_um2'] for d in circuits)
                        direct = baseline['direct']['area_times_cycles'][entry['seed']]
                        entry['workloads'].append({'kind': kind, 'length': length, 'input_words_per_cycle': bandwidth,
                            'cluster': cluster, 'original_cycles': old['cycles'], 'cycles_saved': savings,
                            'compacted_service_cycles': old['cycles'] - savings, 'quality_eligible': quality_eligible,
                            'best_measured_packed_area_um2': area, 'strongest_direct_family': baseline['direct']['family'],
                            'cost_ratio_to_strongest_direct': area * (old['cycles'] - savings) / direct})
            record['records'].append(entry)
            output.write_text(json.dumps(record, indent=2) + '\n')
            print('UNUSED CANDIDATE AUDIT', model, family, entry['seed'], sum(p['omitted_candidate_words_per_token'] for p in proof), flush=True)
            del saved
    record.update(status='completed', finished_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Lossless selected-input service sensitivity; same measured macro, original metadata preload retained; external memory/controller cost remains unmeasured.')
    assert len(record['records']) == 9
    output.write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    main()

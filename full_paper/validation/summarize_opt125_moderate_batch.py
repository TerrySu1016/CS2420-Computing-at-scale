"""Audit all fixed moderate endpoints and their actual FFN-frontier costs."""
import json, math, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from ccpack.core import pack
from ccpack.producer_compaction import compact_packed
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import digest_tensor
from validation.run_strong_control_schedule_v2 import profile, cost, attention_head, tail_correction


def main():
    destination = ROOT / 'validation/results/opt125_moderate_batch_summary.json'
    if destination.exists():
        raise RuntimeError('Preserve moderate batch audit attempt')
    torch.set_num_threads(2)
    result = {'started_unix': time.time(), 'source_records_sha256': {},
              'source_sha256': snapshot([Path(__file__), ROOT / 'validation/OPT125_MODERATE_COST_PROTOCOL.md',
                  ROOT / 'ccpack/producer_compaction.py', ROOT / 'ccpack/core.py',
                  ROOT / 'validation/run_strong_control_schedule_v2.py',
                  ROOT / 'hardware/aperiodic_schedule.py', ROOT / 'hardware/uniform_issue_schedule.py',
                  ROOT / 'hardware/weight_stationary_schedule.py']),
              'new_quality_evaluations': 0, 'confirmation_opened': False,
              'main_result_gate_pass': False, 'rows': [], 'structural_families': {}, 'workloads': []}

    def read(name, lines=False):
        path = ROOT / name
        result['source_records_sha256'][name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())

    def quality(row, c4='c4_heldout'):
        scores = {}
        for key, field in [('validation', 'validation'), ('c4_development', c4)]:
            q = row[field]
            assert math.isfinite(q['ppl']) and q['ppl'] > 0
            assert abs(math.log(q['ppl']) - sum(q['window_nll']) / len(q['window_nll'])) < 2e-7
            scores[key] = q['ppl']
        return {'quality': scores, 'passes_both': all(scores[k] <= 1.1 * dense[k] for k in dense)}

    names = ['self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']
    def original_shapes(widths):
        return {f'{i}.{n}': ([widths[i], 768] if n == 'fc1' else
                 [768, widths[i]] if n == 'fc2' else [768, 768]) for i in range(12) for n in names}

    def profiles(shapes, groups=None):
        groups = groups or {}
        return [profile(k, *shape, groups.get(k)) for k, shape in shapes.items()] + [profile('lm_head', 50272, 768)]

    def cycles(ops, kind, length, bw, cluster):
        tokens = length if kind == 'prefill' else 1
        return (cost(ops, tokens, bw, cluster)['cycles'] + tail_correction(ops, 11, tokens, bw, cluster, True)
                + 12 * (11 * attention_head(length, tokens, bw, cluster) + attention_head(length, 1, bw, cluster)))

    try:
        dense_row = next(r for r in read('validation/results/phase3.jsonl', True)
                         if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
        dense = {'validation': dense_row['validation']['ppl'], 'c4_development': dense_row['c4_heldout']['ppl']}
        result['dense_reference'] = dense
        families = result['structural_families']
        structural_layouts = {'dense': [profiles(original_shapes([3072] * 12))] * 3}
        families['dense'] = {'eligible': True, 'rows': [{'seed': s, **quality(dense_row)} for s in [0, 1, 2]]}
        for stem in ['phase4_curves', 'phase4_refined']:
            for r in read(f'validation/results/{stem}.jsonl', True):
                if r['status'] != 'completed' or r['config']['recipe'] != 'graph_sensitive':
                    continue
                assert r['validation_sha256'] == dense_row['validation_sha256']
                assert r['heldout_sha256'] == dense_row['heldout_sha256']
                key = 'graph_sensitive|' + str(r['config']['rho'])
                family = families.setdefault(key, {'rows': []})
                assert r['config']['seed'] not in [v['seed'] for v in family['rows']]
                shapes = original_shapes(r['allocation'])
                assert sum(math.ceil(m / 128) * math.ceil(n / 128) for m, n in shapes.values()) == r['hardware']['tiles']
                family['rows'].append({'seed': r['config']['seed'], **quality(r), 'tiles': r['hardware']['tiles']})
                structural_layouts.setdefault(key, {})[r['config']['seed']] = profiles(shapes)
        for key, family in families.items():
            assert sorted(r['seed'] for r in family['rows']) == [0, 1, 2]
            family['eligible'] = all(r['passes_both'] for r in family['rows'])
            if key != 'dense':
                structural_layouts[key] = [structural_layouts[key][s] for s in [0, 1, 2]]
        launchpath = 'validation/opt125_moderate_batch_v2_launch.json'
        launch = read(launchpath)
        for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
            assert digest(ROOT / name) == sha, name
        rows = read('validation/results/opt125_moderate_batch.jsonl', True)
        assert len(rows) == 3 and all(r['status'] == 'completed' for r in rows)
        assert sorted(r['config']['seed'] for r in rows) == [0, 1, 2]
        packed_layouts = {'saved': [], 'support_cleanup': []}
        for r in sorted(rows, key=lambda r: r['config']['seed']):
            assert r['config']['method'] == 'obs_parallel' and r['config']['rho'] == .82
            assert r['launch_sha256'] == result['source_records_sha256'][launchpath]
            assert r['validation_sha256'] == dense_row['validation_sha256']
            assert r['development_c4_sha256'] == dense_row['heldout_sha256']
            endpoint = ROOT / r['endpoint_path']
            assert digest(endpoint) == r['endpoint_sha256']
            saved = torch.load(endpoint, map_location='cpu', weights_only=True)
            expected = {v['key']: v for v in r['layers']}
            assert len(saved) == len(expected) == len(r['parent_initial_mask_checks'])
            groups, compact_groups, cleanup = {}, {}, []
            shapes = original_shapes([3072] * 12)
            compact_shapes = {k: v.copy() for k, v in shapes.items()}
            for key, item in saved.items():
                w, mask = item['weights'], item['keep']
                assert list(w.shape) == shapes[key] and mask.shape == w.shape
                assert digest_tensor(w) == expected[key]['weight_sha256']
                assert digest_tensor(mask) == expected[key]['mask_sha256']
                solver = expected[key]['solver']
                assert solver['fits'] == 2 and solver['anchored_after'] <= solver['anchored_before'] * (1 + 1e-7)
                packed, actual = pack(w.float().numpy(), item['groups'], allowed=mask.numpy())
                np.testing.assert_array_equal(actual, mask.numpy())
                groups[key] = compact_groups[key] = item['groups']
                if key.endswith('.fc2'):
                    small, used = compact_packed(packed)
                    compact_shapes[key][1] = len(used)
                    compact_shapes[key.removesuffix('fc2') + 'fc1'][0] = len(used)
                    compact_groups[key] = small.groups
                    cleanup.append({'key': key, 'original_width': w.shape[1], 'live_width': len(used),
                                    'removed_producers': w.shape[1] - len(used), 'groups_unchanged': len(small.groups) == len(packed.groups)})
            ops = profiles(shapes, groups)
            assert sum(math.ceil(op['m'] / 128) * len(op['chunks']) for op in ops if op['key'] != 'lm_head') == 4248
            packed_layouts['saved'].append(ops)
            packed_layouts['support_cleanup'].append(profiles(compact_shapes, compact_groups))
            result['rows'].append({'seed': r['config']['seed'], **quality(r, 'c4_development'),
                'endpoint_sha256': r['endpoint_sha256'], 'compression_seconds': r['compression_seconds'],
                'support_cleanup': cleanup, 'removed_producers': sum(v['removed_producers'] for v in cleanup)})
            print('MODERATE AUDIT SEED', r['config']['seed'], flush=True)
            del saved
        result['primary_development_quality_gate'] = all(r['passes_both'] for r in result['rows'])
        for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
            for bw in [64, 128, 256]:
                for cluster in [1, 4, 8]:
                    options = []
                    for key, family in families.items():
                        if family['eligible']:
                            values = [cycles(ops, kind, length, bw, cluster) for ops in structural_layouts[key]]
                            options.append({'family': key, 'cycles': values, 'worst_seed_cycles': max(values)})
                    direct = min(options, key=lambda x: (x['worst_seed_cycles'], x['family']))
                    row = {'kind': kind, 'length': length, 'input_words_per_cycle': bw, 'cluster': cluster,
                           'direct': direct, 'all_eligible_direct_options': options, 'cc': {}}
                    for variant, layouts in packed_layouts.items():
                        values = [cycles(ops, kind, length, bw, cluster) for ops in layouts]
                        allowances = [d / c - 1 for d, c in zip(direct['cycles'], values)]
                        row['cc'][variant] = {'cycles': values, 'paired_allowable_area_premiums': allowances,
                            'minimum_allowable_area_premium': min(allowances),
                            'quality_eligible': result['primary_development_quality_gate']}
                    result['workloads'].append(row)
        assert len(result['workloads']) == 36
        result.update(status='audited', finished_unix=time.time())
    except Exception as exc:
        result.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    destination.write_text(json.dumps(result, indent=2) + '\n')
    if result['status'] != 'audited':
        raise RuntimeError('Moderate audit failure retained')
    text = '# Fixed moderate-budget batch selection on OPT-125M\n\n'
    text += 'All three development endpoints and the original structural grid were audited. No new quality data or independent confirmation was read.\n\n'
    text += '| Seed | WT PPL | C4 PPL | Both pass +10% | Unused FFN producers |\n|---|---:|---:|---|---:|\n'
    for r in result['rows']:
        text += f"| {r['seed']} | {r['quality']['validation']:.5f} | {r['quality']['c4_development']:.5f} | {r['passes_both']} | {r['removed_producers']} |\n"
    text += f"\nThe fixed family quality gate is **{result['primary_development_quality_gate']}**. Original and support-cleaned schedules, all direct budget alternatives, and per-seed area allowances are in the [audit](results/opt125_moderate_batch_summary.json).\n\n"
    text += 'The direct frontier here is compensated FFN pruning. Coupled head/FFN controls and the measured hardware frontier remain necessary for a stronger claim. Cleanup is an exact finite-input algebraic transformation, but these quality scores belong to the original FP16 operator shapes; changed-shape deployment must be checked. An allowance from a failed quality point cannot establish an accelerator benefit.\n'
    (ROOT / 'validation/OPT125_MODERATE_BATCH_REPORT.md').write_text(text, encoding='utf8')
    print('MODERATE BATCH AUDITED', result['primary_development_quality_gate'], flush=True)


if __name__ == '__main__':
    main()

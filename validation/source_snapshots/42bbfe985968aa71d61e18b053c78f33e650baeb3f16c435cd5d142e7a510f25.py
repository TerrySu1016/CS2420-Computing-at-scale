"""Validate real packed subtiles and sweep explicit input delivery constraints."""
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from hardware.weight_stationary_schedule import execute, pack_matrix, schedule_cost, preload_cycles
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT/'validation/results/array_schedule.json'
if destination.exists(): raise RuntimeError('Preserve completed schedule sweep')
torch.set_num_threads(2)
launch = json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
parent = launch['cc_parent']
assert digest(ROOT/parent['endpoint_path']) == parent['endpoint_sha256']
state = torch.load(ROOT/parent['endpoint_path'], map_location='cpu', weights_only=True)
checks = []
for key in ['0.self_attn.q_proj', '0.self_attn.k_proj', '0.self_attn.out_proj', '0.fc2']:
    item = state[key]; old_groups = item['groups'][:16]
    columns = [c for group in old_groups for c in group]
    mapping = {old: new for new, old in enumerate(columns)}
    groups = [[mapping[c] for c in group] for group in old_groups]
    w = item['weights'][:8, columns].double().numpy()
    keep = item['keep'][:8, columns].numpy()
    packed, selections = pack_matrix(w, groups, keep)
    x = np.random.default_rng(242113).normal(size=(33, len(columns)))
    for bw in [8, 16, 32]:
        actual, cost = execute(packed, selections, groups, x, bw)
        expected = x@w.T
        error = float(np.max(np.abs(actual-expected)))
        assert error < 1e-10
        checks.append({'key': key, 'rows': 8, 'groups': 16, 'input_words_per_cycle': bw,
                       'max_abs_error': error, **cost})

names = ['self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']
models = {}
for mode in ['dense', 'cc', 'graph_fine', 'graph_kl']:
    specs = []
    widths = launch['graph_parents'][mode]['hardware']['allocation'] if mode.startswith('graph') else [3072]*12
    for i in range(12):
        for name in names:
            m, n = (widths[i], 768) if name == 'fc1' else ((768, widths[i]) if name == 'fc2' else (768, 768))
            key = f'{i}.{name}'
            groups = state[key]['groups'] if mode == 'cc' and key in state else [[j] for j in range(n)]
            assert sorted(c for group in groups for c in group) == list(range(n))
            specs.append((key, m, n, groups))
    specs.append(('lm_head', 50272, 768, [[j] for j in range(768)]))
    assert len(specs) == 73
    models[mode] = specs

records = []
for tokens in [1, 16, 128, 2048]:
    for bw in [64, 128, 256]:
        for mode, specs in models.items():
            serial = overlapped = total_tiles = activation_words = preload_words = 0
            ii_counts = {}; layer_rows = []
            for key, m, n, groups in specs:
                matrix_serial = matrix_overlap = 0
                for c0 in range(0, len(groups), 128):
                    tile_groups = groups[c0:c0+128]; arities = list(map(len, tile_groups))
                    mapped = tile_groups != [[j] for j in range(c0, c0+len(tile_groups))]
                    for r0 in range(0, m, 128):
                        r = min(128, m-r0)
                        cost = schedule_cost(arities, r, tokens, bw)
                        preload = preload_cycles(r, arities, n, 128, mapped=mapped)
                        s = cost['compute_cycles']+preload['preload_cycles']
                        o = max(cost['compute_cycles'], preload['preload_cycles'])
                        serial += s; overlapped += o; matrix_serial += s; matrix_overlap += o
                        total_tiles += 1
                        activation_words += cost['activation_words']
                        preload_words += preload['weight_words']+preload['metadata_words']
                        ii = cost['initiation_interval']; ii_counts[ii] = ii_counts.get(ii, 0)+1
                layer_rows.append({'key': key, 'serial_cycles': matrix_serial, 'ideal_overlap_bound_cycles': matrix_overlap})
            expected_tiles = 7542 if mode == 'dense' else (6246 if mode == 'cc' else 6366)
            assert total_tiles == expected_tiles, (mode, total_tiles)
            records.append({'mode': mode, 'tokens': tokens, 'input_words_per_cycle': bw,
                            'serial_preload_linear_cycles': serial, 'ideal_overlap_bound_linear_cycles': overlapped,
                            'static_linear_tiles': total_tiles, 'activation_words': activation_words,
                            'weight_and_metadata_words': preload_words, 'tile_initiation_interval_histogram': ii_counts,
                            'per_matrix': layer_rows})
            print('SCHEDULE', mode, tokens, bw, serial, ii_counts, flush=True)
sources = [Path(__file__), ROOT/'hardware/weight_stationary_schedule.py',
           ROOT/'validation/ARRAY_SCHEDULE_PROTOCOL.md', ROOT/'tests/test_weight_stationary_schedule.py']
report = {'created_utc': datetime.now(timezone.utc).isoformat(), 'status': 'completed',
          'source_sha256': snapshot(sources), 'launch_sha256': digest(ROOT/'validation/diverse_recovery_launch.json'),
          'parent_endpoint_sha256': parent['endpoint_sha256'], 'checks': checks, 'records': records,
          'scope': 'Logical scalar-MAC cycle schedule and serialization model; not measured hardware latency.'}
destination.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
print('COMPLETE', len(checks), 'actual-weight functional checks;', len(records), 'schedule scenarios', flush=True)

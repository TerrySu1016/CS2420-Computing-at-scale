"""Replay the final layout helper against completed full generation schedules."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.main_cost_layout import build_layout, generation_work
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT / 'validation/results/main_cost_layout_parity.json'
assert not destination.exists()
sources = {}


def read(path):
    path = ROOT / path
    sources[str(path.relative_to(ROOT))] = digest(path)
    return json.loads(path.read_text())


torch.set_num_threads(2)
config = read('.cache/proposalc/opt-125m/config.json')
reference = read('validation/results/strong_control_schedule_v2.json')
assert reference['status'] == 'completed'
parent = read('validation/diverse_recovery_launch.json')['cc_parent']
path = ROOT / parent['endpoint_path']
assert digest(path) == parent['endpoint_sha256']
sources[parent['endpoint_path']] = digest(path)
saved = torch.load(path, map_location='cpu', weights_only=True)
head_record = read('validation/results/head_ffn_baseline.json')
rows = []
for method in ['dense', 'cc', 'graph_fine', 'graph_kl', 'graph_heads']:
    old = reference['layouts'][method]
    shapes = {o['key']: [o['m'], o['n']] for o in old if o['key'] != 'lm_head'}
    groups = {key: item['groups'] for key, item in saved.items()} if method == 'cc' else {}
    heads = head_record['hardware']['heads_per_block'] if method == 'graph_heads' else [12] * 12
    layout = build_layout(config, shapes, groups, heads)
    assert layout['ops'] == old
    for record in reference['workloads']:
        if record['model'] != 'opt125' or record['method'] != method or not record['final_query_only']:
            continue
        observed = generation_work(layout, kind=record['kind'], length=record['length'],
                                   bandwidth=record['input_words_per_cycle'], cluster=record['cluster'])
        assert observed['cycles'] == record['cycles']
        assert observed['dynamic_attention_cycles'] == record['attention_cycles']
        assert observed['kv_cache_fp16_words'] == record['kv_cache_fp16_words']
        rows.append({'method': method, 'kind': record['kind'], 'length': record['length'],
            'input_words_per_cycle': record['input_words_per_cycle'], 'cluster': record['cluster'],
            'cycles': observed['cycles'], 'exact': True})
assert len(rows) == 180
result = {'status': 'passed', 'rows': rows, 'source_records_sha256': sources,
          'source_sha256': snapshot([Path(__file__), ROOT / 'validation/main_cost_layout.py',
                                    ROOT / 'hardware/generation_cost_core.py']),
          'new_model_evaluations': 0, 'independent_data_opened': False,
          'scope': 'Five existing 125M layouts and all 36 generation settings; unequal-embedding case has a separate numerical unit test.'}
destination.write_text(json.dumps(result, indent=2) + '\n')
print('MAIN COST PARITY', len(rows), 'passed', flush=True)

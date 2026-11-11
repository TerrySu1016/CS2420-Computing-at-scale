"""Check the fresh-construction allocator calls against recorded development allocations."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.frontier import cc_counts, graph_widths
from validation.run_opt350 import allocation as allocation350
from validation.main_construction import cap_for
from validation.prepare_phase3 import digest

destination = ROOT / 'validation/results/main_allocation_parity.json'
assert not destination.exists()
records, sources = [], {}


def read(path, lines=False):
    path = ROOT / path
    sources[str(path.relative_to(ROOT))] = digest(path)
    return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())


for model, files in [('opt-125m', ['phase4_curves', 'phase4_refined']),
                     ('opt-350m', ['opt350_phase4', 'opt350_refined'])]:
    rows = [r for stem in files for r in read(f'validation/results/{stem}.jsonl', True)]
    for row in rows:
        config = row.get('config', {})
        method = config.get('recipe')
        if row['status'] != 'completed' or 'allocation' not in row or method not in ['cc_sensitive', 'graph_sensitive']:
            continue
        seed, rho = config['seed'], config['rho']
        if seed not in [0, 1, 2]:
            continue
        cap = cap_for(model, rho)
        if model == 'opt-125m':
            relative = f'.cache/proposalc/phase3/sensitivity_seed{seed}.json' if method == 'cc_sensitive' else f'.cache/proposalc/phase4/graph_sensitivity_seed{seed}.json'
            values = read(relative)['values']
            observed = cc_counts(cap, values) if method == 'cc_sensitive' else graph_widths(cap, values)
        else:
            values = read(f'.cache/proposalc/phase4_opt350/seed{seed}/sensitivity.json')
            observed = allocation350(method, rho, values)
        assert observed == row['allocation'], (model, config)
        records.append({'model': model, 'config': config, 'tile_cap': cap, 'exact_allocation_match': True})
assert len(records) >= 30 and {r['model'] for r in records} == {'opt-125m', 'opt-350m'}
assert {r['config']['seed'] for r in records} == {0, 1, 2}
output = {'status': 'passed', 'records': records, 'source_records_sha256': sources,
          'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__),
              ROOT / 'validation/main_construction.py', ROOT / 'ccpack/frontier.py', ROOT / 'validation/run_opt350.py']},
          'new_model_evaluations': 0, 'new_calibration_opened': False,
          'scope': 'Exact allocation-call parity; not numerical equivalence of the full constructor or moment collector.'}
destination.write_text(json.dumps(output, indent=2) + '\n')
print('MAIN ALLOCATION PARITY', len(records), 'passed', flush=True)

"""Descriptive uncertainty for the two completed historical 1.3B budget pairs."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.paired_inference import paired_interval
from validation.prepare_phase3 import digest

out = ROOT / 'validation/results/scale13_quality_analysis.json'
assert not out.exists()
path = ROOT / 'validation/results/direction_b.jsonl'
rows = [r for r in map(json.loads, path.read_text().splitlines()) if r['status'] == 'completed']
hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
ids = [s['text_sha256'] for s in json.loads((ROOT / hold['sample_manifest']).read_text())['samples']]
assert len(ids) == len(set(ids)) == 64
comparisons = []
for rho in [.9, .875]:
    cc, graph = (next(r for r in rows if r['config'] == {'recipe': method, 'rho': rho}) for method in ['cc', 'graph'])
    assert cc['heldout_sha256'] == graph['heldout_sha256'] == hold['token_sha256']
    assert cc['calibration_sha256'] == graph['calibration_sha256']
    paired = paired_interval([cc['c4_heldout']['window_nll']], [graph['c4_heldout']['window_nll']],
        candidate_ids=ids, reference_ids=ids, seed_ids=[0], family_size=2)
    comparisons.append({'rho': rho, 'cc_wt_ppl': cc['validation']['ppl'], 'graph_wt_ppl': graph['validation']['ppl'],
                        'cc_c4_ppl': cc['c4_heldout']['ppl'], 'graph_c4_ppl': graph['c4_heldout']['ppl'], **paired})
record = {'status': 'audited', 'source_ledger_sha256': digest(path),
          'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT / 'validation/paired_inference.py']},
          'stage': 'Post-outcome descriptive development analysis, not preregistered confirmation',
          'new_quality_evaluations': 0, 'confirmation_opened': False, 'comparisons': comparisons,
          'main_result_gate_pass': False,
          'limitations': ['One compression seed and only 64 documents.',
                          'Historical compensated FFN-only controls; no refined head/FFN comparison.',
                          'The two-budget interval does not correct selection among the broader research history.']}
out.write_text(json.dumps(record, indent=2) + '\n')
for row in comparisons:
    print('SCALE13 PAIRED', row['rho'], row['ppl_geometric_mean_ratio'], row['ppl_ratio_nominal_95_interval'], flush=True)

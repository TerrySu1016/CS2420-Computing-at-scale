"""Descriptive paired C4 uncertainty for completed matched-text context arms."""
import hashlib, json, math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / 'validation/results/context_paired_analysis.json'
assert not out.exists()
source = ROOT / 'validation/results/context_recovery.jsonl'
rows = [r for r in map(json.loads, source.read_text().splitlines()) if r['status'] == 'completed']
assert len(rows) == 2
data = {r['config']['context']: next(e for e in r['endpoints'] if e['updates'] == 1024)['after'] for r in rows}
assert set(data) == {512, 2048}
assert rows[0]['development_c4_sha256'] == rows[1]['development_c4_sha256']
rng = np.random.default_rng(24201110)
long = np.asarray(data[2048]['c4_development']['window_nll'])
short = np.asarray(data[512]['c4_development']['window_nll'])
assert len(long) == len(short) == 64
delta = long - short
indices = rng.integers(0, 64, size=(20000, 64))
bootstrap = delta[indices].mean(1)
low, high = np.quantile(bootstrap, [.025, .975])
record = {'status': 'audited', 'analysis_stage': 'Descriptive development analysis chosen after endpoint evaluation',
          'new_quality_evaluations': 0, 'confirmation_opened': False, 'main_result_gate_pass': False,
          'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'ledger_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'contrast': 'Context 2048 minus context 512, same 4,194,304 input tokens and 1,024 updates',
          'c4_documents': 64, 'conditional_on_one_construction_seed': True,
          'bootstrap_replicates': 20000, 'bootstrap_rng_seed': 24201110,
          'paired_document_nll_differences': delta.tolist(), 'mean_nll_difference': float(delta.mean()),
          'paired_document_nll_percentile_95_ci': [float(low), float(high)],
          'ppl_ratio': math.exp(float(delta.mean())), 'ppl_ratio_percentile_95_ci': [math.exp(low), math.exp(high)],
          'wikitext_ppl_ratio_descriptive_only': data[2048]['validation']['ppl'] / data[512]['validation']['ppl'],
          'limits': ['No interval over the population of compression/calibration seeds.',
                     'WikiText windows are not treated as independent documents.',
                     'No superiority over structural controls is tested here.',
                     'Training attention cost and positional exposure differ between contexts.']}
out.write_text(json.dumps(record, indent=2) + '\n')
print('CONTEXT PAIRED C4', record['ppl_ratio'], record['ppl_ratio_percentile_95_ci'], flush=True)

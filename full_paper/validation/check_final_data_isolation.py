"""Check only sample metadata; never read reserved calibration/evaluation tensors."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sources = {}
def read(name):
    path = ROOT / name
    sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return json.loads(path.read_text(encoding='utf8'))
def identifiers(samples):
    return ({row['document_index'] for row in samples}, {row['text_sha256'] for row in samples})

out = ROOT / 'validation/results/final_data_isolation.json'
assert not out.exists()
calibration = read('validation/main_calibration_data.json')
diverse = read('validation/diverse_recovery_data.json')
context = read('validation/context_recovery_data.json')
hold = read('validation/phase3_holdout.json')
old_eval = read(hold['sample_manifest'])
benchmark = read('validation/standard_benchmark_data.json')
groups = {f'calibration_seed{seed}': identifiers(calibration['groups'][str(seed)]['samples']) for seed in [5, 6, 7]}
groups['confirmation'] = identifiers(diverse['groups']['confirmation']['samples'])
groups['recovery_diverse'] = identifiers(diverse['groups']['recovery']['samples'])
groups['recovery_context'] = identifiers(context['samples'])
groups['old_development_c4'] = identifiers(old_eval['samples'])
checks = []
for left in ['calibration_seed5', 'calibration_seed6', 'calibration_seed7', 'confirmation']:
    for right in groups:
        if left == right:
            continue
        docs = groups[left][0] & groups[right][0]
        texts = groups[left][1] & groups[right][1]
        assert not docs and not texts, (left, right)
        checks.append({'first': left, 'second': right, 'document_id_overlap': 0, 'exact_text_overlap': 0})
official = set(benchmark['c4_first_1100_text_sha256'])
for name, (_, hashes) in groups.items():
    assert not official & hashes, name
    checks.append({'first': 'official_validation_prefix', 'second': name, 'exact_text_overlap': 0})
result = {'status': 'audited', 'source_records_sha256': sources,
          'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'tensor_files_opened': 0, 'model_predictions_used': False,
          'groups': {k: {'distinct_document_ids': len(a), 'distinct_text_hashes': len(b)} for k, (a, b) in groups.items()},
          'checks': checks, 'scope': 'Exact document/text isolation within these sample manifests; no semantic near-duplicate or pretraining-overlap claim.'}
out.write_text(json.dumps(result, indent=2) + '\n')
print('FINAL DATA ISOLATION AUDITED', len(checks), 'checks; no tensor files opened', flush=True)

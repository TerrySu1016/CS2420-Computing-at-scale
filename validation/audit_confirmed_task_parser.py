"""Validate the new confirmation parser against existing full task records."""
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.confirmed_task_items import task_items

out = ROOT / 'validation/results/confirmed_task_parser_audit.json'
assert not out.exists()
manifestpath = ROOT / 'validation/lmeval_task_manifest.json'
manifest_sha = hashlib.sha256(manifestpath.read_bytes()).hexdigest()
manifest = json.loads(manifestpath.read_text())
checks, reference, sources = [], {}, {}
paths = sorted((ROOT / 'validation/results/lmeval').glob('*.json'))
assert len(paths) == 5
for path in paths:
    record = json.loads(path.read_text())
    sources[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    for expected in manifest['records']:
        task = expected['task']
        for metric in ['acc', 'acc_norm']:
            ids, values = task_items(record, task, metric=metric, expected_count=expected['documents'],
                                     task_manifest_sha256=manifest_sha)
            if task in reference:
                assert ids == reference[task]
            else:
                reference[task] = ids
            checks.append({'record': path.name, 'task': task, 'metric': metric, 'items': len(ids),
                           'aggregate_and_prompt_identity_passed': True})
result = {'status': 'passed', 'checks': checks, 'source_records_sha256': sources,
          'task_manifest_sha256': manifest_sha,
          'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [Path(__file__), ROOT / 'validation/confirmed_task_items.py']},
          'new_task_evaluations': 0, 'confirmation_opened': False,
          'scope': 'Parser and pairing validation on five historical model outputs, not new independent downstream evidence.'}
out.write_text(json.dumps(result, indent=2) + '\n')
print('CONFIRMED TASK PARSER', len(checks), 'historical metric extractions passed')

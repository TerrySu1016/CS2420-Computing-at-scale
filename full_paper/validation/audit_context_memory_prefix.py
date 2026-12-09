"""Compare saved partial-run objectives to the unchanged restart token prefix."""
import hashlib
import json
from pathlib import Path
import re
import time
ROOT = Path(__file__).resolve().parents[1]
oldpath = ROOT / 'validation/logs/context_controls/graph_heads.log'
newpath = ROOT / 'validation/logs/context_memory/graph_heads_full.log'
out = ROOT / 'validation/results/context_memory_prefix_audit.json'
assert not out.exists()
pattern = re.compile(r'^CONTEXT RECOVERY 2048 (\d+) ([0-9.eE+-]+) ([0-9.eE+-]+)$', re.MULTILINE)


def read(path):
    return {int(step): {'objective': float(loss), 'reported_seconds': float(seconds)}
            for step, loss, seconds in pattern.findall(path.read_text())}


old = read(oldpath)
assert old and max(old) < 256
while True:
    if newpath.exists():
        new = read(newpath)
        if old.keys() <= new.keys():
            break
        if 'Traceback (most recent call last)' in newpath.read_text():
            raise RuntimeError('Inspect failed full context restart before prefix audit')
    time.sleep(10)
rows = [{'updates': step, 'original_objective': old[step]['objective'], 'restart_objective': new[step]['objective'],
         'exact_float_equal': old[step]['objective'] == new[step]['objective'],
         'absolute_difference': abs(old[step]['objective'] - new[step]['objective'])} for step in sorted(old)]
record = {'status': 'audited', 'rows': rows, 'all_logged_objectives_exact': all(r['exact_float_equal'] for r in rows),
          'maximum_absolute_difference': max(r['absolute_difference'] for r in rows),
          'original_log_sha256': hashlib.sha256(oldpath.read_bytes()).hexdigest(),
          'restart_log_prefix_sha256': hashlib.sha256(newpath.read_bytes()).hexdigest(),
          'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'scope': 'Logged objective equality at shared early checkpoints, not a full state/gradient or completed-trajectory equivalence certificate.',
          'new_quality_evaluations': 0}
out.write_text(json.dumps(record, indent=2) + '\n')
print('CONTEXT PREFIX AUDIT', record['all_logged_objectives_exact'], len(rows), record['maximum_absolute_difference'], flush=True)

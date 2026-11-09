"""One-off local queue finalizer; not a scheduled automation."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for name, expected in [('followup350_mild', 9), ('compaction_followup', 51), ('followup350_bracket', 9)]:
    while True:
        path = ROOT / 'validation/results' / (name + '.jsonl')
        rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
        latest = {json.dumps(r['config'], sort_keys=True): r for r in rows}
        if any(r['status'] == 'failed' or r.get('equivalence_gate_passed') is False for r in latest.values()):
            raise RuntimeError('Inspect retained failure in ' + name)
        if sum(r['status'] == 'completed' for r in rows) == expected:
            break
        time.sleep(20)
    print('Verified queue stage present:', name, expected, flush=True)
for script in ['summarize_compaction_followup.py', 'plot_compaction_followup.py']:
    subprocess.run([sys.executable, '-X', 'utf8', '-u', str(ROOT / 'validation' / script)], cwd=ROOT, check=True)
print('New follow-up report and scientific figure are ready for review.', flush=True)

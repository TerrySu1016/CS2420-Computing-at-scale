"""Wait for the complete fixed family before reading its development result."""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
while True:
    path = ROOT / 'validation/results/opt125_moderate_batch.jsonl'
    if path.exists():
        try:
            rows = list(map(json.loads, path.read_text().splitlines()))
        except json.JSONDecodeError:
            rows = []
        if any(r['status'] == 'failed' for r in rows):
            raise RuntimeError('Inspect moderate-family failure')
        if len(rows) == 3 and all(r['status'] == 'completed' for r in rows):
            break
    time.sleep(20)
path = ROOT / 'validation/logs/pending_audits/opt125_moderate.log'
with path.open('x', encoding='utf8') as stream:
    subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/summarize_opt125_moderate_batch.py'],
                   cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
print('MODERATE FAMILY AUDIT COMPLETED', flush=True)

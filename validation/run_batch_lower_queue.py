"""Serialize lower batch budgets after every already-queued GPU study."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
while True:
    records = []
    for seed in [0, 1, 2]:
        path = ROOT / f'validation/results/opt350_head_boundary_seed{seed}.json'
        if path.exists():
            record = json.loads(path.read_text())
            if record['status'] == 'failed':
                raise RuntimeError('Review the queued structural-boundary failure')
            records.append(record)
    if len(records) == 3 and all(r['status'] == 'completed' for r in records):
        break
    time.sleep(20)
directory = ROOT / 'validation/logs/batch_lower_boundary'
directory.mkdir()
for model in ['opt-125m', 'opt-350m']:
    for seed in [0, 1, 2]:
        with (directory / f'{model}_seed{seed}.log').open('w', encoding='utf8') as stream:
            subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_batch_lower_boundary.py',
                            '--model', model, '--seed', str(seed)], cwd=ROOT,
                           stdout=stream, stderr=subprocess.STDOUT, check=True)
        print('LOWER BATCH SEED COMPLETE', model, seed, flush=True)

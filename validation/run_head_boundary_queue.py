"""Serialize the extra boundary after both already queued development replays."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
while True:
    records = []
    for model in ['opt-125m', 'opt-350m']:
        path = ROOT / f'validation/results/main_replay_{model}.json'
        if path.exists():
            record = json.loads(path.read_text())
            if record['status'] == 'failed':
                raise RuntimeError('Review construction replay failure before continuing')
            records.append(record)
    if len(records) == 2 and all(r['status'] == 'passed' for r in records):
        break
    time.sleep(20)
directory = ROOT / 'validation/logs/opt350_head_boundary'
directory.mkdir()
for seed in [0, 1, 2]:
    with (directory / f'seed{seed}.log').open('w', encoding='utf8') as stream:
        subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_opt350_head_boundary.py',
                        '--seed', str(seed)], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
    print('HEAD BOUNDARY SEED COMPLETE', seed, flush=True)

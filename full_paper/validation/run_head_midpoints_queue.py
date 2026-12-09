"""Run the final 125M grid refinement after the lower CC GPU family."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
while True:
    ready = []
    for model in ['opt-125m', 'opt-350m']:
        for seed in [0, 1, 2]:
            path = ROOT / f'validation/results/batch_lower_{model}_seed{seed}.json'
            if path.exists():
                try:
                    status = json.loads(path.read_text())['status']
                except json.JSONDecodeError:
                    continue
                if status == 'failed':
                    raise RuntimeError('Review lower batch failure before midpoint execution')
                ready.append(status == 'completed')
    if len(ready) == 6 and all(ready):
        break
    time.sleep(20)
directory = ROOT / 'validation/logs/opt125_head_midpoints'
directory.mkdir()
for seed in [0, 1, 2]:
    with (directory / f'seed{seed}.log').open('w', encoding='utf8') as stream:
        subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_opt125_head_midpoints.py', '--seed', str(seed)],
                       cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
    print('HEAD MIDPOINT SEED COMPLETE', seed, flush=True)

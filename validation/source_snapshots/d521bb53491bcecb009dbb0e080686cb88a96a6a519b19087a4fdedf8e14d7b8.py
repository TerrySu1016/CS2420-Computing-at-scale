"""Use the GPU only after every development head-grid endpoint is complete."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
while True:
    records = []
    for seed in [0, 1, 2]:
        path = ROOT / f'validation/results/opt125_head_grid_seed{seed}.json'
        if path.exists():
            item = json.loads(path.read_text())
            if item['status'] == 'failed':
                raise RuntimeError('Inspect development failure before replay')
            records.append(item)
    if len(records) == 3 and all(r['status'] == 'completed' for r in records):
        break
    time.sleep(20)
directory = ROOT / 'validation/logs/main_replay'
directory.mkdir()
for model in ['opt-125m', 'opt-350m']:
    with (directory / f'{model}.log').open('w', encoding='utf8') as stream:
        subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/replay_main_construction.py',
                        '--model', model], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
    print('MAIN REPLAY STAGE DONE', model, flush=True)

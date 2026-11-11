"""Continue the single-GPU queue with the complete stronger control family."""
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
directory = ROOT / 'validation/logs/opt125_head_grid'
directory.mkdir()
for seed in [0, 1, 2]:
    with (directory / f'seed{seed}.log').open('w', encoding='utf8') as stream:
        subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_opt125_head_grid.py', '--seed', str(seed)],
                       cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
    print('OPT125 FINE HEAD SEED DONE', seed, flush=True)

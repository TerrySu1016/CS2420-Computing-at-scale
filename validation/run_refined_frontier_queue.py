"""Wait for full numerical and service evidence, then make one final join."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
paths = [ROOT / 'validation/results/complete_batch_boundary_frontier.json', ROOT / 'validation/results/complete_batch_service_sensitivities.json']
paths += [ROOT / f'validation/results/opt125_head_midpoints_seed{s}.json' for s in [0, 1, 2]]
while True:
    ready = []
    for path in paths:
        if path.exists():
            try:
                status = json.loads(path.read_text())['status']
            except json.JSONDecodeError:
                continue
            if status in ['failed', 'incomplete']:
                raise RuntimeError('Review retained failure: ' + str(path))
            ready.append(status in ['completed', 'audited'])
    if len(ready) == len(paths) and all(ready):
        break
    time.sleep(20)
subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/refine_development_frontier.py'], cwd=ROOT, check=True)

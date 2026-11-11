"""Run the additional frontier after the complete declared lower CC family."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
required = [ROOT / 'validation/results/development_boundary_frontier.json']
required += [ROOT / f'validation/results/batch_lower_{model}_seed{seed}.json' for model in ['opt-125m', 'opt-350m'] for seed in [0, 1, 2]]
while True:
    ready = []
    for path in required:
        if path.exists():
            try:
                status = json.loads(path.read_text())['status']
            except json.JSONDecodeError:
                continue
            if status in ['failed', 'incomplete']:
                raise RuntimeError('Review prerequisite failure: ' + str(path))
            ready.append(status in ['completed', 'audited'])
    if len(ready) == len(required) and all(ready):
        break
    time.sleep(20)
subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/complete_batch_boundary_frontier.py'], cwd=ROOT, check=True)

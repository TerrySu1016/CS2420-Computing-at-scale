"""Run the complete sensitivity only after all immutable parent audits exist."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
paths = [ROOT / 'validation/results' / name for name in ['complete_batch_boundary_frontier.json',
         'unused_candidate_service.json', 'perfect_service_development.json']]
while True:
    statuses = []
    for path in paths:
        if path.exists():
            try:
                status = json.loads(path.read_text())['status']
            except json.JSONDecodeError:
                continue
            if status in ['failed', 'incomplete']:
                raise RuntimeError('Review the prior sensitivity failure: ' + str(path))
            statuses.append(status in ['completed', 'audited'])
    if len(statuses) == len(paths) and all(statuses):
        break
    time.sleep(20)
subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/audit_batch_boundary_sensitivities.py'], cwd=ROOT, check=True)

"""Wait for the complete development boundary, then run one CPU sensitivity."""
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'validation/results/development_boundary_frontier.json'
while True:
    if path.exists():
        record = json.loads(path.read_text())
        if record['status'] in ['failed', 'incomplete']:
            raise RuntimeError('Review the development frontier before oracle analysis')
        if record['status'] == 'audited':
            break
    time.sleep(20)
subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/audit_perfect_service_development.py'], cwd=ROOT, check=True)

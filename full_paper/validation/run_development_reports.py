"""One-off CPU report queue for the two later development extensions."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
targets = {'opt350': ('opt350_refined.jsonl', 18), 'components': ('component_ablations.jsonl', 9)}
done = set()
while len(done) != len(targets):
    for stage, (filename, required) in targets.items():
        if stage in done:
            continue
        path = ROOT / 'validation/results' / filename
        try:
            rows = [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()] if path.exists() else []
        except json.JSONDecodeError:
            continue
        if sum(r['status'] == 'completed' for r in rows) == required:
            subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_development_extensions.py', stage],
                           cwd=ROOT, check=True)
            done.add(stage)
            print('REPORT READY', stage, flush=True)
    if len(done) != len(targets):
        time.sleep(20)
print('Both later development reports complete.', flush=True)

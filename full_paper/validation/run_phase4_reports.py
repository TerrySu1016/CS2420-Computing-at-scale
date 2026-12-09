"""One-off CPU reporting when each declared experiment stage is complete."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
completed = set()
targets = {
    'second_model': ('opt350_phase4.jsonl', 7),
    'alpha': ('alpha_ablation.jsonl', 6),
    'confirmation': ('phase4_confirmation.jsonl', 5),
    'hybrid': ('hybrid.jsonl', 9),
}
while len(completed) < 5:
    for stage, (name, count) in targets.items():
        if stage in completed:
            continue
        path = ROOT / 'validation/results' / name
        try:
            rows = list(map(json.loads, path.read_text().splitlines())) if path.exists() else []
        except json.JSONDecodeError:
            continue  # A producer may still be writing its last complete record.
        if sum(r['status'] == 'completed' for r in rows) == count:
            subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_phase4_extensions.py', stage],
                           cwd=ROOT, check=True)
            completed.add(stage)
            print('REPORT READY', stage, flush=True)
    if 'lmeval' not in completed:
        configs = [('dense', 1.)] + [(m, r) for r in [.875, .75] for m in ['cc_sensitive', 'graph_sensitive']]
        paths = [ROOT / f'validation/results/lmeval/{m}_rho{r}_seed0.json' for m, r in configs]
        if all(p.exists() for p in paths):
            try:
                ready = all(json.loads(p.read_text())['status'] == 'completed' for p in paths)
            except json.JSONDecodeError:
                ready = False
            if ready:
                subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_lmeval.py'], cwd=ROOT, check=True)
                completed.add('lmeval')
                print('REPORT READY lmeval', flush=True)
    if len(completed) < 5:
        time.sleep(20)
print('All extension reports complete.', flush=True)

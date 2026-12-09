"""Wait for all required model and physical families before joining evidence."""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
required = [
    ('validation/results/implementation_frontier_summary.json', 'audited'),
    ('validation/results/opt350_extended_schedule.json', 'completed'),
    ('validation/results/opt125_moderate_batch_summary.json', 'audited'),
] + [(f'validation/results/opt125_head_grid_seed{s}.json', 'completed') for s in [0, 1, 2]]
labels = [f'k1_a{a}' for a in [1, 2]] + [f'{family}_k{k}_a{a}' for family in ['broadcast', 'predecode']
    for k in [4, 8] for a in [1, 2]]
required += [(f'validation/results/final_netlist_certificate_v2/{label}/record.json', 'completed') for label in labels]
while True:
    ready = True
    for name, status in required:
        path = ROOT / name
        if not path.exists():
            ready = False
            continue
        try:
            row = json.loads(path.read_text())
        except json.JSONDecodeError:
            ready = False
            continue
        if row['status'] == 'failed':
            raise RuntimeError('Inspect final-development prerequisite: ' + name)
        ready &= row['status'] == status
    if ready:
        break
    time.sleep(20)
with (ROOT / 'validation/logs/pending_audits/final_development.log').open('x', encoding='utf8') as stream:
    subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/summarize_final_development.py'],
                   cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
print('COMPLETE DEVELOPMENT AUDIT FINISHED', flush=True)

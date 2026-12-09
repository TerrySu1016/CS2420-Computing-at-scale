"""Freeze scale-extension settings now; serialize behind existing GPU jobs."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

paths = [ROOT / p for p in ['validation/run_opt350.py', 'validation/run_opt350_refined.py',
         'validation/prepare_opt350.py', 'validation/OPT350_REFINEMENT_PROTOCOL.md',
         'validation/run_opt350_refinement_suite.py', 'ccpack/dual_ls.py']]
sources = snapshot(paths)
launch = ROOT / 'validation/opt350_refinement_launch.json'
if launch.exists():
    assert json.loads(launch.read_text())['source_sha256'] == sources
else:
    launch.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(),
                                 'source_sha256': sources, 'seeds': [0, 1, 2],
                                 'ratios': [.9, .875, .85], 'methods': ['cc_sensitive', 'graph_sensitive'],
                                 'status': 'Adaptive development after initial 87.5% seed-0 outcomes.'}, indent=2))
print('Waiting for hybrid prototype; no GPU allocation yet.', flush=True)
while True:
    path = ROOT / 'validation/results/hybrid.jsonl'
    rows = list(map(json.loads, path.read_text().splitlines())) if path.exists() else []
    latest = {json.dumps(r['config'], sort_keys=True): r['status'] for r in rows}
    if any(s == 'failed' for s in latest.values()):
        raise RuntimeError('Inspect hybrid failure before scale extension')
    if sum(r['status'] == 'completed' for r in rows) == 9:
        break
    time.sleep(20)
original = ROOT / 'validation/results/opt350_phase4.jsonl'
ledger = ROOT / 'validation/results/opt350_refined.jsonl'
old = list(map(json.loads, original.read_text().splitlines()))
existing = list(map(json.loads, ledger.read_text().splitlines())) if ledger.exists() else []
for method in ['cc_sensitive', 'graph_sensitive']:
    row = next(r for r in old if r['status'] == 'completed' and r['config'] == {'recipe': method, 'rho': .875, 'seed': 0})
    if not any(r['config'] == row['config'] and r['status'] == 'completed' for r in existing):
        record = {**row, 'record_type': 'explicit_historical_reuse', 'source_ledger_sha256': digest(original),
                  'source_config': row['config'], 'extension_launch_sha256': digest(launch)}
        with ledger.open('a') as stream:
            stream.write(json.dumps(record) + '\n')
log = ROOT / 'validation/logs/opt350_refinement'
log.mkdir(parents=True, exist_ok=True)


def run(name, args):
    print('START', name, flush=True)
    with (log / (name + '.log')).open('a', encoding='utf8') as stream:
        process = subprocess.run([sys.executable, '-X', 'utf8', '-u', *args], cwd=ROOT,
                                 stdout=stream, stderr=subprocess.STDOUT)
    if process.returncode:
        raise RuntimeError(f'Inspect {name}; child exit code={process.returncode}')
    print('DONE', name, flush=True)


for seed in [0, 1, 2]:
    if seed:
        run(f'cache{seed}', ['validation/prepare_opt350.py', '--seed', str(seed)])
        run(f'sensitivity{seed}', ['validation/run_opt350_refined.py', '--recipe', 'sensitivity', '--seed', str(seed)])
    for rho in [.9, .875, .85]:
        for method in ['cc_sensitive', 'graph_sensitive']:
            run(f'{method}_seed{seed}_rho{rho}', ['validation/run_opt350_refined.py', '--recipe', method,
                                               '--rho', str(rho), '--seed', str(seed)])
print('OPT350 robustness extension complete.', flush=True)

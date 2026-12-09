"""Freeze all mixed candidates and queue behind the nine mild-baseline jobs."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.hybrid import allocate
from ccpack.frontier import tile_cap
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation import run_opt350 as opt350

paths = [ROOT / p for p in [
    'validation/FOLLOWUP_COMPACTION_PROTOCOL.md', 'ccpack/producer_compaction.py',
    'validation/test_producer_compaction.py', 'validation/run_compaction_followup.py',
    'validation/run_compaction_followup_suite.py', 'ccpack/hybrid.py', 'ccpack/core.py',
    'ccpack/torch_methods.py', 'ccpack/moderate.py', 'ccpack/frontier.py', 'ccpack/dual_ls.py',
    'validation/run_opt.py', 'validation/run_opt350.py', 'validation/run_phase3.py',
    'validation/run_phase4_curves.py']]
sources = snapshot(paths)
assert json.loads((ROOT / 'validation/results/producer_compaction_unit.json').read_text())['passed']
plans = []
for seed in [0, 1, 2]:
    cp = ROOT / f'.cache/proposalc/phase3/sensitivity_seed{seed}.json'
    gp = ROOT / f'.cache/proposalc/phase4/graph_sensitivity_seed{seed}.json'
    mp = ROOT / f'.cache/proposalc/phase3/cache_seed{seed}.json'
    cc, graph = json.loads(cp.read_text())['values'], json.loads(gp.read_text())['values']
    for rho in [.875, .85, .75]:
        for mode in ['graph', 'cc', 'hybrid']:
            plans.append({'config': {'model': 'opt125', 'mode': mode, 'rho': rho, 'seed': seed},
                          'allocation': {'rho': rho, **allocate(tile_cap(rho), cc, graph, mode)},
                          'asset_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [cp, gp, mp]}})
for seed in [0, 1, 2]:
    sp = opt350.DEST / f'seed{seed}/sensitivity.json'
    mp = opt350.DEST / f'seed{seed}/manifest.json'
    plans.append({'config': {'model': 'opt350', 'mode': 'cc', 'rho': .9, 'seed': seed},
                  'allocation': opt350.allocation('cc_sensitive', .9, json.loads(sp.read_text())),
                  'asset_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [sp, mp]}})
path = ROOT / 'validation/compaction_followup_launch.json'
if path.exists():
    previous = json.loads(path.read_text())
    assert previous['source_sha256'] == sources and previous['plans'] == plans
else:
    path.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(),
                               'source_sha256': sources, 'plans': plans,
                               'unit_test_report_sha256': digest(ROOT / 'validation/results/producer_compaction_unit.json'),
                               'development_only': True}, indent=2))
print('Frozen 30 pipeline specifications; waiting for mild-baseline GPU work.', flush=True)
while True:
    mild = ROOT / 'validation/results/followup350_mild.jsonl'
    rows = [json.loads(s) for s in mild.read_text().splitlines()] if mild.exists() else []
    latest = {json.dumps(r['config'], sort_keys=True): r['status'] for r in rows}
    if any(v == 'failed' for v in latest.values()):
        raise RuntimeError('Inspect mild-baseline failure before allocating GPU')
    if sum(r['status'] == 'completed' for r in rows) == 9:
        break
    time.sleep(20)
log = ROOT / 'validation/logs/compaction_followup'
log.mkdir(parents=True, exist_ok=True)
# Test the larger checkpoint's opportunity early, then complete the entire fixed matrix.
for plan in plans[-3:] + plans[:-3]:
    config = plan['config']
    name = '_'.join(str(config[k]) for k in ['model', 'mode', 'rho', 'seed'])
    print('START', name, flush=True)
    with (log / (name + '.log')).open('a', encoding='utf8') as stream:
        cmd = [sys.executable, '-X', 'utf8', '-u', 'validation/run_compaction_followup.py']
        for key, value in config.items():
            cmd += ['--' + key, str(value)]
        result = subprocess.run(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Inspect {name}; child exit {result.returncode}')
    print('DONE', name, flush=True)
print('All compaction and mixed-robustness pipelines complete.', flush=True)

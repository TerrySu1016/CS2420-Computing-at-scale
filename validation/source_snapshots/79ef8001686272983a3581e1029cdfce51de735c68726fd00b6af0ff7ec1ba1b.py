"""Freeze the refinement and run after the complete compaction matrix."""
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
from validation.prepare_opt350 import DEST

paths = [ROOT / p for p in [
    'validation/FOLLOWUP350_BRACKET_PROTOCOL.md', 'validation/run_followup350_bracket.py',
    'validation/run_followup350_bracket_suite.py', 'validation/run_opt350.py',
    'validation/run_phase4_curves.py', 'validation/run_opt.py', 'ccpack/torch_methods.py',
    'ccpack/dual_ls.py', 'ccpack/moderate.py', 'ccpack/frontier.py']]
sources = snapshot(paths)
plans = [{'recipe': 'graph_sensitive', 'rho': rho, 'seed': seed}
         for rho in [.93, .935, .94] for seed in [0, 1, 2]]
assets = {str(p.relative_to(ROOT)): digest(p) for seed in [0, 1, 2]
          for p in [DEST / f'seed{seed}/manifest.json', DEST / f'seed{seed}/sensitivity.json']}
launch = ROOT / 'validation/followup350_bracket_launch.json'
if launch.exists():
    previous = json.loads(launch.read_text())
    assert previous['source_sha256'] == sources and previous['plans'] == plans
    assert previous['asset_sha256'] == assets
else:
    launch.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(),
                                 'source_sha256': sources, 'asset_sha256': assets,
                                 'plans': plans, 'development_only': True}, indent=2))
print('Nine bracket controls frozen; waiting for compaction matrix.', flush=True)
while True:
    path = ROOT / 'validation/results/compaction_followup.jsonl'
    rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    latest = {json.dumps(r['config'], sort_keys=True): r for r in rows}
    if any(r['status'] == 'failed' or (r['config']['variant'] == 'compact' and
           r['status'] == 'completed' and not r['equivalence_gate_passed']) for r in latest.values()):
        raise RuntimeError('Inspect compaction failure before refinement')
    if sum(r['status'] == 'completed' for r in rows) == 51:
        break
    time.sleep(20)
log = ROOT / 'validation/logs/followup350_bracket'
log.mkdir(parents=True, exist_ok=True)
for plan in plans:
    for name, sha in assets.items():
        assert digest(ROOT / name) == sha
    name = f"seed{plan['seed']}_rho{plan['rho']}"
    print('START', name, flush=True)
    with (log / (name + '.log')).open('a', encoding='utf8') as stream:
        result = subprocess.run([sys.executable, '-X', 'utf8', '-u',
                                 'validation/run_followup350_bracket.py', '--recipe', plan['recipe'],
                                 '--rho', str(plan['rho']), '--seed', str(plan['seed'])],
                                cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Inspect retained failure: {name}, exit {result.returncode}')
    print('DONE', name, flush=True)
print('All nine bracket controls completed.', flush=True)

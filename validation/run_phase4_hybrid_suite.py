"""Freeze prototype allocations now; run serially after primary confirmation."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.frontier import tile_cap, graph_widths
from ccpack.hybrid import allocate, decode_choices
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

cc_path = ROOT / '.cache/proposalc/phase3/sensitivity_seed0.json'
graph_path = ROOT / '.cache/proposalc/phase4/graph_sensitivity_seed0.json'
cc = json.loads(cc_path.read_text())['values']
graph = json.loads(graph_path.read_text())['values']
source_paths = [ROOT / p for p in ['validation/run_hybrid.py', 'ccpack/hybrid.py',
                'validation/run_phase3.py', 'validation/run_phase4_curves.py',
                'validation/HYBRID_PROTOCOL.md', 'validation/run_phase4_hybrid_suite.py']]
sources = snapshot(source_paths)
allocations = []
for rho in [.875, .85, .75]:
    for mode in ['graph', 'cc', 'hybrid']:
        plan = allocate(tile_cap(rho), cc, graph, mode)
        _, widths = decode_choices(plan)
        if mode == 'graph':
            assert widths == graph_widths(tile_cap(rho), graph)
        allocations.append({'rho': rho, **plan})
path = ROOT / 'validation/hybrid_launch.json'
if path.exists():
    previous = json.loads(path.read_text())
    assert previous['source_sha256'] == sources and previous['allocations'] == allocations
else:
    path.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(),
                               'source_sha256': sources, 'allocations': allocations,
                               'sensitivity_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [cc_path, graph_path]}}, indent=2))
for plan in allocations:
    print('FROZEN', plan['mode'], plan['rho'], plan['proxy'],
          {kind: sum(c['kind'] == kind for c in plan['choices']) for kind in ['dense', 'graph', 'cc']}, flush=True)
print('Waiting for primary confirmation; no GPU allocation yet.', flush=True)
while True:
    ledger = ROOT / 'validation/results/phase4_confirmation.jsonl'
    rows = list(map(json.loads, ledger.read_text().splitlines())) if ledger.exists() else []
    latest = {json.dumps(r['config'], sort_keys=True): r['status'] for r in rows}
    if any(x == 'failed' for x in latest.values()):
        raise RuntimeError('Inspect confirmation failure before prototype')
    if len([r for r in rows if r['status'] == 'completed']) == 5:
        break
    time.sleep(20)
log = ROOT / 'validation/logs/hybrid'
log.mkdir(parents=True, exist_ok=True)
for plan in allocations:
    name = f"{plan['mode']}_{plan['rho']}"
    print('START', name, flush=True)
    with (log / (name + '.log')).open('a', encoding='utf8') as stream:
        process = subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_hybrid.py',
                                  '--mode', plan['mode'], '--rho', str(plan['rho'])],
                                 cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    if process.returncode:
        raise RuntimeError(f'Inspect {name}; child exit code={process.returncode}')
    print('DONE', name, flush=True)
print('Hybrid development prototype complete.', flush=True)

"""Freeze nine component configurations; run after scale robustness work."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.provenance import snapshot

configs = [(m, 128) for m in ['ria', 'graph', 'fixed', 'swap', 'ria_no_ls']]
configs += [(m, n) for n in [32, 64] for m in ['ria', 'graph']]
paths = [ROOT / p for p in ['validation/run_component_ablations.py', 'ccpack/core.py', 'ccpack/torch_methods.py',
         'validation/run_phase3.py', 'validation/run_phase4_curves.py', 'validation/prepare_phase3.py',
         'validation/COMPONENT_ABLATION_PROTOCOL.md', 'validation/run_component_ablation_suite.py']]
sources = snapshot(paths)
launch = ROOT / 'validation/component_ablation_launch.json'
if launch.exists():
    assert json.loads(launch.read_text())['source_sha256'] == sources
else:
    launch.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(),
                                 'source_sha256': sources, 'configs': configs}, indent=2))
print('Waiting for OPT350 robustness; no GPU allocation yet.', flush=True)
while True:
    path = ROOT / 'validation/results/opt350_refined.jsonl'
    rows = list(map(json.loads, path.read_text().splitlines())) if path.exists() else []
    latest = {json.dumps(r['config'], sort_keys=True): r['status'] for r in rows}
    if any(s == 'failed' for s in latest.values()):
        raise RuntimeError('Inspect scale extension failure first')
    if sum(r['status'] == 'completed' for r in rows) == 18:
        break
    time.sleep(20)
log = ROOT / 'validation/logs/components'
log.mkdir(parents=True, exist_ok=True)
for method, count in configs:
    name = f'{method}_n{count}'
    print('START', name, flush=True)
    with (log / (name + '.log')).open('a', encoding='utf8') as stream:
        process = subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_component_ablations.py',
                                  '--method', method, '--ncal', str(count)], cwd=ROOT,
                                 stdout=stream, stderr=subprocess.STDOUT)
    if process.returncode:
        raise RuntimeError(f'Inspect {name}; child exit code={process.returncode}')
    print('DONE', name, flush=True)
print('All component checks completed.', flush=True)

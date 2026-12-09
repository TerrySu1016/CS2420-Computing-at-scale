"""Serial local-GPU queue; all three methods finish all declared budgets."""
import subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
directory = ROOT/'validation/logs/diverse_recovery'; directory.mkdir(exist_ok=True)
for mode in ['cc', 'graph_fine', 'graph_kl']:
    path = directory/(mode+'.log')
    if path.exists(): raise RuntimeError('Preserve prior queue output; inspect before resuming')
    print('START', mode, datetime.now(timezone.utc).isoformat(), flush=True)
    with path.open('w', encoding='utf8') as log:
        result = subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/run_diverse_recovery.py',
                                 '--mode', mode], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode: raise RuntimeError('Inspect failed '+mode)
    print('DONE', mode, datetime.now(timezone.utc).isoformat(), flush=True)
print('ALL THREE TRAJECTORIES COMPLETED', flush=True)

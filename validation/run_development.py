"""Run the frozen development configurations sequentially on one local GPU."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
protocol = json.loads((root/'validation/g2_protocol.json').read_text(encoding='utf-8'))
logdir = root/'validation/logs'/datetime.now().strftime('%Y%m%d_%H%M%S')
logdir.mkdir(parents=True, exist_ok=False)
configs = [{'grouping':'dense','compensation':'none'}] + protocol['configurations']
for config in configs:
    name = config['grouping'] + '_' + config['compensation']
    print('Running', name, 'log:', logdir/(name+'.log'), flush=True)
    command = [sys.executable, '-X', 'utf8', '-u', str(root/'validation/run_g2.py'),
               '--grouping', config['grouping'], '--compensation', config['compensation'],
               '--rho', str(protocol['rho']), '--seed', str(protocol['seed'])]
    with (logdir/(name+'.log')).open('w', encoding='utf-8') as log:
        result = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        print('FAILED', name, 'see log and append-only ledger', flush=True)
        raise SystemExit(result.returncode)
    print('Completed', name, flush=True)

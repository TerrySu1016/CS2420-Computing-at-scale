"""Run a finite sequential sweep, keeping each run's log and exit status."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--output', default='C:/CCResearch/lc_mway_20261204')
parser.add_argument('--model', default='125m', choices=['125m', '350m', '1.3b'])
parser.add_argument('--seed', type=int, default=0)
parser.add_argument('--budgets', type=float, nargs='+', default=[.75, .875])
parser.add_argument('--groups', type=int, nargs='+', default=[2, 4, 8])
args = parser.parse_args()
out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
states = []; started = time.monotonic()
for rho in args.budgets:
    for size in args.groups:
        if time.monotonic()-started > 4*3600:
            raise TimeoutError('Four-hour finite campaign budget reached')
        key = f'opt{args.model}_lc_a{size}_r{rho:g}_s{args.seed}'
        command = [sys.executable, '-B', str(HERE/'run.py'), '--model', args.model,
                   '--seed', str(args.seed), '--rho', str(rho), '--max-group', str(size), '--output', str(out)]
        entry = dict(key=key, started_utc=datetime.now(timezone.utc).isoformat(), status='running')
        states.append(entry)
        (out/'campaign.json').write_text(json.dumps(states, indent=2)+'\n')
        with (out/(key+'.log')).open('ab') as log:
            try:
                result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=2700)
                entry.update(status='completed' if result.returncode == 0 else 'failed', returncode=result.returncode)
            except subprocess.TimeoutExpired:
                entry.update(status='timeout', timeout_seconds=2700)
        entry['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (out/'campaign.json').write_text(json.dumps(states, indent=2)+'\n')
        print(json.dumps(entry), flush=True)
        subprocess.run([sys.executable, '-B', str(HERE/'summarize.py'), '--output', str(out)], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
        if entry['status'] != 'completed':
            raise RuntimeError(f"Stopped after {key}: {entry['status']}; inspect the preserved log")

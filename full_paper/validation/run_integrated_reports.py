"""CPU-only one-off reporting for the additional hardware and cost synthesis."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def completed(path):
    try:
        value = json.loads(path.read_text(encoding='utf8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return False
    return value.get('complete') is True or value.get('status') == 'completed'


hardware_reported = False
while True:
    if not hardware_reported and all(completed(ROOT / f'validation/results/fp_broadcast/a{a}/record.json') for a in [1, 2, 4, 8]):
        subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_fp_broadcast.py'], cwd=ROOT, check=True)
        hardware_reported = True
        print('REPORT READY integrated floating-point broadcast', flush=True)
    required = ['phase4_refined_summary.json', 'opt350_refined_summary.json',
                'phase4_confirmation_summary.json', 'fp_broadcast_summary.json']
    if hardware_reported and all(completed(ROOT / 'validation/results' / p) for p in required):
        subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_payoff.py'], cwd=ROOT, check=True)
        print('REPORT READY quality-matched payoff bounds', flush=True)
        break
    time.sleep(20)

"""One-off CPU wait for completed evidence, then consolidate once."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
required = ['phase4_refined_summary.json', 'opt350_refined_summary.json',
            'phase4_confirmation_summary.json', 'component_ablations_summary.json',
            'hybrid_summary.json', 'alpha_ablation_summary.json', 'lmeval_summary.json',
            'payoff_summary.json', 'input_delivery_summary.json']
print('Waiting for all declared evidence summaries; CPU reporting only.', flush=True)
while True:
    try:
        ready = all(json.loads((ROOT / 'validation/results' / name).read_text(encoding='utf8'))['complete']
                    for name in required)
    except (FileNotFoundError, json.JSONDecodeError):
        ready = False
    if ready:
        subprocess.run([sys.executable, '-X', 'utf8', 'validation/finalize_phase4.py'], cwd=ROOT, check=True)
        break
    time.sleep(20)
print('Final campaign report ready for review.', flush=True)

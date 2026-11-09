"""Finer graph baseline, unchanged numerical implementation and new ledger."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation import run_opt350
from validation.prepare_phase3 import digest

launch = json.loads((ROOT / 'validation/followup350_bracket_launch.json').read_text())
for name, sha in launch['source_sha256'].items():
    assert digest(ROOT / name) == sha, name
run_opt350.LEDGER = ROOT / 'validation/results/followup350_bracket.jsonl'
if __name__ == '__main__':
    run_opt350.main()

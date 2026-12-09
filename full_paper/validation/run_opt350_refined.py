"""Isolate the adaptive scale extension without changing numerical code."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation import run_opt350

run_opt350.LEDGER = ROOT / 'validation/results/opt350_refined.jsonl'
if __name__ == '__main__':
    run_opt350.main()

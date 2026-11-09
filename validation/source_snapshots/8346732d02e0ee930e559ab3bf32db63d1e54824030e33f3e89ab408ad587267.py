"""Output routing only; numerical experiment implementation is unchanged."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation import run_phase4_curves as experiment
experiment.LEDGER=ROOT/'validation/results/phase4_refined.jsonl'
if __name__=='__main__':experiment.main()

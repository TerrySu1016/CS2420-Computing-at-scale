#!/bin/bash
# LC-CC development suite on OPT-125M (run from the repo root). Already-recorded configs are skipped.
set -e
python -m pytest -q tests/test_lc.py
python validation/run_lc.py --packing dense --seed 0
for seed in 0 1 2; do for rho in 0.75 0.875; do for packing in cc lc; do
  python validation/run_lc.py --packing $packing --rho $rho --seed $seed
done; done; done
python validation/compare_lc.py

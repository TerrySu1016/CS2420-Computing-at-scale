#!/bin/bash
# How to choose c: OPT-125M, 75% tile work, seed 0 (development). Run from the repo root.
# Already-recorded configs are skipped. Then: python validation/compare_c.py --rho 0.75 --seed 0
set -e
python -m pytest -q tests/test_lc.py tests/test_lc_c_methods.py
python validation/run_lc.py --packing dense --seed 0
python validation/run_lc.py --packing lc --rho 0.75 --seed 0                       # 41-point grid (default)
for pts in 11 21 81; do python validation/run_lc.py --packing lc --rho 0.75 --seed 0 --grid-points $pts; done
python validation/run_lc.py --packing lc --rho 0.75 --seed 0 --c-method refine
python validation/run_lc.py --packing lc --rho 0.75 --seed 0 --c-method alternate
python validation/compare_c.py --rho 0.75 --seed 0

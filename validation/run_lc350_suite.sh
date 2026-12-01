#!/bin/bash
# OPT-350M: LC vs the existing CC recipe. Run from the repo root; recorded configs are skipped.
# Order = priority: seed 0 at 75% first (one-slide result), then the CC gaps, then the rest.
set -e
python validation/run_lc350.py --rho 0.75 --seed 0
for seed in 1 2; do python validation/run_opt350.py --recipe cc_sensitive --rho 0.75 --seed $seed; done   # CC at 75% only exists for seed 0
for seed in 1 2; do python validation/run_lc350.py --rho 0.75 --seed $seed; done
for seed in 0 1 2; do python validation/run_lc350.py --rho 0.875 --seed $seed; done
python validation/compare_lc350.py

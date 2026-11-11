# Fixed moderate-budget batch selection on OPT-125M

All three development endpoints and the original structural grid were audited. No new quality data or independent confirmation was read.

| Seed | WT PPL | C4 PPL | Both pass +10% | Unused FFN producers |
|---|---:|---:|---|---:|
| 0 | 31.02591 | 24.93400 | True | 1 |
| 1 | 30.81563 | 25.05282 | True | 1 |
| 2 | 31.14023 | 25.01607 | True | 2 |

The fixed family quality gate is **True**. Original and support-cleaned schedules, all direct budget alternatives, and per-seed area allowances are in the [audit](results/opt125_moderate_batch_summary.json).

The direct frontier here is compensated FFN pruning. Coupled head/FFN controls and the measured hardware frontier remain necessary for a stronger claim. Cleanup is an exact finite-input algebraic transformation, but these quality scores belong to the original FP16 operator shapes; changed-shape deployment must be checked. An allowance from a failed quality point cannot establish an accelerator benefit.

# Why a low average packing rate does not imply few dual-input columns

This is an exploratory hardware-capacity screen on the existing OPT-350M
rho=0.90 development supports. It changes no weights and performs no quality
evaluation. The idea was to equip only part of the array's columns with two
candidate lanes and selectors, reducing hardware premium while retaining
independent row choices.

For an operator containing G packed groups of which P have two inputs, an
array with C=128 columns and D dual-input columns needs at least

`max(ceil(G / C), ceil(P / D))`

column tiles for each row tile. This counting lower bound permits arbitrary
group reordering and ignores additional holes caused by fixed slot positions.
It is therefore optimistic. Group reordering would also require validating
floating-point accumulation-order effects in an actual implementation.

| Dual columns / 128 | Minimum total tile inflation, three development seeds |
|---:|---:|
| 16 | 58.20–58.60% |
| 32 | 17.97–18.67% |
| 64 | 2.86–3.51% |
| 96 | 0.53–0.97% |
| 128 | 0% |

The unmodified design uses 18,212 static linear tiles. Some selected operators
are fully paired despite the model's mild *global* compression budget. Thus
hardware must accommodate per-layer demand, not merely the average pairing
fraction. Equipping only one quarter of the columns is unattractive for this
fixed allocation. The 64/96-column choices still require full cycle and
physical accounting; the table alone does not prove they lose in runtime.

A future allocator could constrain pairing density per layer and move the
budget elsewhere, but its quality would have to be measured again. This
screen does not establish a dead end for heterogeneous arrays and is not a
novelty claim. The current experiment priority remains the lossless broadcast
implementation and the frozen matched recovery controls.

- [Reproduction script](screen_dual_column_capacity.py)
- [Per-layer raw lower bounds](results/dual_column_capacity_screen.json)

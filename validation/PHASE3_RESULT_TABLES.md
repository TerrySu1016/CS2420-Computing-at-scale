# Phase 3: complete result tables

All 34 original full-model evaluations and six graph-sliced FFN addendum controls are included. PPL is lower-is-better. Seeds identify calibration and pipeline randomness, not independently trained checkpoints.

Dense: WikiText-2 validation **28.802830**, fresh document-disjoint C4 sample **23.269589**. The latter is sampled from the pinned training shard, not the official C4 validation benchmark.

## Per-seed moderate-budget results

| Value-slot retention | Recipe | Seed | Block tiles | WT validation PPL | WT increase | C4 holdout PPL | C4 increase |
|---:|---|---:|---:|---:|---:|---:|---:|
| 87.5% | Shared-channel + LS | 0 | 4,968 | 43.541295 | 51.17% | 31.004267 | 33.24% |
| 87.5% | Shared-channel + LS | 1 | 4,968 | 43.195412 | 49.97% | 31.030096 | 33.35% |
| 87.5% | Shared-channel + LS | 2 | 4,968 | 44.350204 | 53.98% | 30.901389 | 32.80% |
| 87.5% | Uniform CC + LS | 0 | 4,968 | 31.712031 | 10.10% | 25.138907 | 8.03% |
| 87.5% | Uniform CC + LS | 1 | 4,968 | 31.795346 | 10.39% | 25.196982 | 8.28% |
| 87.5% | Uniform CC + LS | 2 | 4,968 | 32.441335 | 12.63% | 25.189432 | 8.25% |
| 87.5% | Tile-family CC + LS | 0 | 4,536 | 30.318986 | 5.26% | 24.695427 | 6.13% |
| 87.5% | Tile-family CC + LS | 1 | 4,536 | 30.277095 | 5.12% | 24.865005 | 6.86% |
| 87.5% | Tile-family CC + LS | 2 | 4,536 | 30.952457 | 7.46% | 24.826387 | 6.69% |
| 87.5% | Tile-sensitive CC + LS | 0 | 4,536 | 29.977866 | 4.08% | 24.482198 | 5.21% |
| 87.5% | Tile-sensitive CC + LS | 1 | 4,536 | 29.989669 | 4.12% | 24.639033 | 5.89% |
| 87.5% | Tile-sensitive CC + LS | 2 | 4,536 | 30.709084 | 6.62% | 24.622184 | 5.81% |
| 87.5% | Graph-sliced FFN + LS | 0 | 4,608 | 31.699678 | 10.06% | 25.309483 | 8.77% |
| 87.5% | Graph-sliced FFN + LS | 1 | 4,608 | 31.340722 | 8.81% | 25.456977 | 9.40% |
| 87.5% | Graph-sliced FFN + LS | 2 | 4,608 | 32.707891 | 13.56% | 25.322781 | 8.82% |
| 75.0% | Shared-channel + LS | 0 | 4,176 | 115.618422 | 301.41% | 66.235015 | 184.64% |
| 75.0% | Shared-channel + LS | 1 | 4,176 | 111.075603 | 285.64% | 63.143525 | 171.36% |
| 75.0% | Shared-channel + LS | 2 | 4,176 | 122.050614 | 323.75% | 64.572506 | 177.50% |
| 75.0% | Uniform CC + LS | 0 | 4,176 | 37.283137 | 29.44% | 28.343202 | 21.80% |
| 75.0% | Uniform CC + LS | 1 | 4,176 | 37.419272 | 29.92% | 28.352267 | 21.84% |
| 75.0% | Uniform CC + LS | 2 | 4,176 | 38.082227 | 32.22% | 28.295824 | 21.60% |
| 75.0% | Tile-family CC + LS | 0 | 3,888 | 36.081848 | 25.27% | 27.218984 | 16.97% |
| 75.0% | Tile-family CC + LS | 1 | 3,888 | 36.192465 | 25.66% | 27.333296 | 17.46% |
| 75.0% | Tile-family CC + LS | 2 | 3,888 | 36.416249 | 26.43% | 27.191359 | 16.85% |
| 75.0% | Tile-sensitive CC + LS | 0 | 3,888 | 35.651626 | 23.78% | 27.002172 | 16.04% |
| 75.0% | Tile-sensitive CC + LS | 1 | 3,888 | 35.695229 | 23.93% | 27.105833 | 16.49% |
| 75.0% | Tile-sensitive CC + LS | 2 | 3,888 | 35.753531 | 24.13% | 26.902315 | 15.61% |
| 75.0% | Graph-sliced FFN + LS | 0 | 3,888 | 39.865858 | 38.41% | 30.445263 | 30.84% |
| 75.0% | Graph-sliced FFN + LS | 1 | 3,888 | 40.618705 | 41.02% | 30.648020 | 31.71% |
| 75.0% | Graph-sliced FFN + LS | 2 | 3,888 | 43.124081 | 49.72% | 30.446060 | 30.84% |

Uniform recipes match retained input columns in every matrix. Tile-aligned recipes match the global number of value slots, weighted by output rows. These are not identical local sparsity constraints. Equal ideal tile work does not establish equal area, clock, memory traffic or speed.

The graph-sliced control uses FFN widths 2,496 and 1,920 while leaving attention dense. It matches the respective global value budgets. At 75% it matches aligned CC at 3,888 tiles; at 87.5% it uses 4,608 tiles versus CC's 4,536. It requires neither per-cell selectors nor runtime input gathers. Its explicit addendum was declared after the five early seed-0 uniform/dense evaluations, before SliceGPT and allocation outcomes, and does not change CC recipes.

## Unchanged quality gate: no more than 10% PPL increase

| Retention | Recipe | WT passes / 3 | C4 passes / 3 | Ideal block work ratio | Decode work ratio including head |
|---:|---|---:|---:|---:|---:|
| 87.5% | Shared-channel + LS | 0 | 0 | 1.043478 | 1.029484 |
| 87.5% | Uniform CC + LS | 0 | 3 | 1.043478 | 1.029484 |
| 87.5% | Tile-family CC + LS | 3 | 3 | 1.142857 | 1.093995 |
| 87.5% | Tile-sensitive CC + LS | 3 | 3 | 1.142857 | 1.093995 |
| 87.5% | Graph-sliced FFN + LS | 1 | 3 | 1.125000 | 1.082687 |
| 75.0% | Shared-channel + LS | 0 | 0 | 1.241379 | 1.154270 |
| 75.0% | Uniform CC + LS | 0 | 0 | 1.241379 | 1.154270 |
| 75.0% | Tile-family CC + LS | 0 | 0 | 1.333333 | 1.207493 |
| 75.0% | Tile-sensitive CC + LS | 0 | 0 | 1.333333 | 1.207493 |
| 75.0% | Graph-sliced FFN + LS | 0 | 0 | 1.333333 | 1.207493 |

## Paired C4 comparisons

Negative mean token NLL difference favors the first recipe. Conditional 95% intervals use 5,000 paired document resamples after averaging each document difference across the three seeds. They do not quantify uncertainty over new calibration seeds, checkpoints or model families. No multiplicity-adjusted hypothesis test is claimed.

| Retention | First minus second | Seed 0 NLL difference | Seed 1 | Seed 2 | Mean [conditional 95% CI] |
|---:|---|---:|---:|---:|---:|
| 87.5% | Uniform CC + LS minus Shared-channel + LS | -0.209708 | -0.208233 | -0.204377 | -0.207439 [-0.223130, -0.193319] |
| 87.5% | Tile-family CC + LS minus Uniform CC + LS | -0.017799 | -0.013263 | -0.014517 | -0.015193 [-0.018965, -0.011347] |
| 87.5% | Tile-sensitive CC + LS minus Tile-family CC + LS | -0.008672 | -0.009129 | -0.008259 | -0.008687 [-0.009689, -0.007684] |
| 87.5% | Tile-family CC + LS minus Graph-sliced FFN + LS | -0.024561 | -0.023528 | -0.019797 | -0.022629 [-0.028005, -0.017832] |
| 87.5% | Tile-sensitive CC + LS minus Graph-sliced FFN + LS | -0.033233 | -0.032658 | -0.028057 | -0.031316 [-0.036744, -0.026476] |
| 75.0% | Uniform CC + LS minus Shared-channel + LS | -0.848822 | -0.800703 | -0.825074 | -0.824867 [-0.862284, -0.789680] |
| 75.0% | Tile-family CC + LS minus Uniform CC + LS | -0.040473 | -0.036601 | -0.039815 | -0.038963 [-0.044259, -0.034412] |
| 75.0% | Tile-sensitive CC + LS minus Tile-family CC + LS | -0.007997 | -0.008357 | -0.010687 | -0.009014 [-0.012629, -0.006287] |
| 75.0% | Tile-family CC + LS minus Graph-sliced FFN + LS | -0.112016 | -0.114462 | -0.113057 | -0.113179 [-0.131454, -0.095290] |
| 75.0% | Tile-sensitive CC + LS minus Graph-sliced FFN + LS | -0.120013 | -0.122819 | -0.123744 | -0.122192 [-0.139515, -0.105611] |

## SliceGPT at actual transformed cost

| Residual width | Seed | Block tiles incl. shortcuts | Shortcut tiles | Stored parameters | Ideal block ratio | WT validation PPL | C4 holdout PPL |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 672 | 0 | 6,048 | 864 | 159,415,552 | 0.857143 | 35.445527 | 26.944409 |
| 672 | 1 | 6,048 | 864 | 159,415,552 | 0.857143 | 37.782205 | 27.013022 |
| 672 | 2 | 6,048 | 864 | 159,415,552 | 0.857143 | 36.999906 | 27.392978 |
| 576 | 0 | 4,949 | 605 | 141,239,200 | 1.047484 | 57.734216 | 37.670377 |
| 576 | 1 | 4,949 | 605 | 141,239,200 | 1.047484 | 62.844594 | 37.312268 |
| 576 | 2 | 4,949 | 605 | 141,239,200 | 1.047484 | 64.654112 | 38.363133 |
| 512 | 0 | 3,896 | 392 | 129,357,152 | 1.330595 | 92.734496 | 54.231644 |
| 512 | 1 | 3,896 | 392 | 129,357,152 | 1.330595 | 102.133818 | 52.867364 |
| 512 | 2 | 3,896 | 392 | 129,357,152 | 1.330595 | 106.602113 | 55.364657 |

The language head costs another 2,358 tiles in all these models. SliceGPT uses the pinned official implementation on common C4 calibration, with the final width restored and head unsliced. This is not a reproduction of the paper's complete reported protocol. Its residual-width fraction is not a CC input-column fraction. The original dense model has 125,239,296 stored parameters; untied/rotated embedding and head storage must be included for this SliceGPT representation. CC evaluation retains dense-shaped tensors with zeros and does not itself implement a packed storage/inference kernel.

## Secondary mechanism association

| Seed | CC recipe/budget points | Spearman correlation: mean local NMSE vs C4 excess NLL |
|---:|---:|---:|
| 0 | 6 | 0.828571 |
| 1 | 6 | 0.828571 |
| 2 | 6 | 0.828571 |

Mean local NMSE averages all 72 block matrices, including zero error in unchanged matrices. This small, heterogeneous recipe set mixes budgets and allocation scopes; correlations are descriptive, not evidence of predictive generalization or causality.

## Resource accounting

| Seed | Dense moment collection (s) | RIA full-pair partition (s) | 48 sensitivity interventions (s) |
|---:|---:|---:|---:|
| 0 | 20.4 | 374.3 | 54.0 |
| 1 | 22.9 | 402.4 | 54.0 |
| 2 | 22.8 | 402.9 | 53.6 |

| Recipe | Budget or width | Per-recipe preparation/solve seconds, seeds 0 / 1 / 2 |
|---|---:|---|
| Shared-channel + LS | 87.5% | 2.4 / 2.4 / 2.3 |
| Uniform CC + LS | 87.5% | 94.2 / 102.4 / 95.9 |
| Tile-family CC + LS | 87.5% | 30.4 / 30.2 / 30.3 |
| Tile-sensitive CC + LS | 87.5% | 32.0 / 32.2 / 32.4 |
| Graph-sliced FFN + LS | 87.5% | 1.4 / 1.7 / 1.4 |
| Shared-channel + LS | 75.0% | 2.6 / 2.7 / 2.3 |
| Uniform CC + LS | 75.0% | 73.2 / 76.4 / 71.3 |
| Tile-family CC + LS | 75.0% | 29.7 / 27.7 / 28.0 |
| Tile-sensitive CC + LS | 75.0% | 29.9 / 28.3 / 28.0 |
| Graph-sliced FFN + LS | 75.0% | 1.3 / 1.4 / 1.4 |
| SliceGPT | 672 | 119.2 / 131.6 / 118.0 |
| SliceGPT | 576 | 114.8 / 115.4 / 116.1 |
| SliceGPT | 512 | 117.7 / 115.6 / 115.4 |

Maximum allocated GPU memory among full-model runs: **1696.5 MiB**. All runs used the local RTX 3060 Laptop GPU. No paid GPU was used.

CC/channel per-recipe time includes cache verification/loading and solves, but excludes the separately reported dense calibration/RIA preparation and sensitivity work. SliceGPT time includes its calibration/rotation. Initial checkpoint loading is excluded; end-to-end times are not directly comparable by reading only the solve column.

Full provenance, per-window losses, actual shapes, allocations and hashes remain in the [original append-only ledger](./results/phase3.jsonl) and [graph-control ledger](./results/phase3_graph_channel.jsonl). See the [verified consistency record](./results/phase3_consistency.json) and [hardware bounds](./results/phase3_hardware_bounds.json).

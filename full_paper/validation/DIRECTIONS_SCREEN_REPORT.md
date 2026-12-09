# Four-direction development screen

All outcomes below are development results. The fresh confirmation documents are excluded from direction selection.
Numerical queue completed: {'a': 14, 'b': 6, 'c': 3, 'd': 9, 'c4': 3}; expected: {'a': 14, 'b': 6, 'c': 3, 'd': 9, 'c4': 3}. Additional fine-graph controls: 3/3. Hardware profiles completed: 6/6.

## A: fixed-group shared selection

FC2-only, seed 0, fixed k=1 merged pairs and staged allocation. This isolates strict sharing; it does not reject all possible regrouping or vector-wise formats.
Parent block-work budgets: 87.5% for OPT-125M and 90% for OPT-350M. Support cleanup is applied to every point, so actual compiled work can differ with k.
The clustered result restores original output order numerically; scatter hardware cost is unmeasured.

| Model | k | Cluster | WT PPL | C4 PPL | Both within +10% | Block tiles | Selector bits |
|---|---:|---|---:|---:|---|---:|---:|
| opt125 | 1 | False | 29.9781 | 24.4821 | True | 4440 | 8835072 |
| opt125 | 4 | False | 34.3827 | 26.7327 | False | 4416 | 2020992 |
| opt125 | 8 | False | 36.1366 | 27.7340 | False | 4332 | 816480 |
| opt125 | 16 | False | 37.2900 | 28.3827 | False | 4194 | 278448 |
| opt125 | 32 | False | 38.1514 | 28.8050 | False | 4092 | 85464 |
| opt125 | 8 | True | 35.7874 | 27.6416 | False | 4332 | 828096 |
| opt125 | 16 | True | 37.3007 | 28.3343 | False | 4200 | 282288 |
| opt350 | 1 | False | 24.0374 | 20.8270 | True | 16576 | 30405632 |
| opt350 | 4 | False | 27.4332 | 22.5352 | False | 16576 | 7471360 |
| opt350 | 8 | False | 28.7564 | 23.2907 | False | 16520 | 3466112 |
| opt350 | 16 | False | 29.6533 | 23.8313 | False | 16216 | 1444352 |
| opt350 | 32 | False | 30.1761 | 24.1716 | False | 15848 | 527808 |
| opt350 | 8 | True | 28.5371 | 23.1890 | False | 16536 | 3487488 |
| opt350 | 16 | True | 29.2822 | 23.7448 | False | 16248 | 1452416 |

## B: OPT-1.3B

The two budgets compare each method with its own calibration sensitivity under the same tile cap. This is a scale point, not a scaling law.

| Method | Block budget | WT PPL | C4 PPL | Full tiles, parent to compiled | Both within +10% |
|---|---:|---:|---:|---:|---|
| dense | 100.0% | 15.1258 | 14.1597 | 80016 to 80016 | True |
| graph | 90.0% | 15.0343 | 14.5721 | 72624 to 72624 | True |
| cc | 90.0% | 14.9302 | 14.5884 | 72624 to 71280 | True |
| graph | 87.5% | 15.4991 | 14.8450 | 70800 to 70800 | True |
| cc | 87.5% | 15.2994 | 14.8213 | 70800 to 69456 | True |

## C: matched recovery

Fixed masks; retained block weights only; 1,048,576 input tokens, 1,046,528 targets, 256 updates. All methods use the same tokens, order and optimizer schedule. No best-checkpoint selection.
This is recovery training. Thresholds use the original dense model, not a separately recovered dense control.

| Method | WT before | WT after | C4 before | C4 after | Both within +10% after |
|---|---:|---:|---:|---:|---|
| graph | 39.6863 | 36.7063 | 29.4217 | 27.9207 | False |
| cc | 36.0934 | 33.9664 | 27.0965 | 25.8357 | False |
| hybrid | 34.8783 | 33.1802 | 26.8517 | 25.7867 | False |

### C extension: four equal passes over the 1M-token corpus

Declared after all three one-epoch endpoints, before any four-epoch result. This is adaptive development. All methods restart from their original LS recipe with fresh optimizer state and train for 1,024 updates: 4,194,304 processed input tokens, 1,048,576 unique input tokens. Gates and optimizer settings are unchanged; all three fixed endpoints must complete.
See [the extension protocol](DIRECTION_C4_PROTOCOL.md).

| Method | WT before | WT after four epochs | C4 before | C4 after four epochs | Both within +10% |
|---|---:|---:|---:|---:|---|
| graph | 39.6863 | 36.4989 | 29.4217 | 27.9003 | False |
| cc | 36.0934 | 34.3111 | 27.0965 | 26.1334 | False |
| hybrid | 34.8783 | 33.5279 | 26.8517 | 26.0400 | False |

A stronger graph baseline receives the packing macro area budget and the same one-pass training schedule. See [the matched-cost recovery control](DIRECTION_C_COST_REPORT.md); this control must finish before finalist selection.

## D: actual compiled candidates and global area

Same candidate grid, proxy and solver for mixed and pure restrictions. Area is charged globally; storage is bounded separately. A proxy optimum is not a held-out quality guarantee.

Before any D candidates were generated, the proxy was strengthened to isolated-layer whole-model KL on four calibration sequences for every restriction; see [the scoring addendum](DIRECTION_D_SCORING_ADDENDUM.md).

The predeclared activation-predecode control is included, using the strongest valid direct-input baseline on the common floorplan; see [the hardware addendum](DIRECTION_D_HARDWARE_ADDENDUM.md). The predecoded direct control failed routing; it is retained and excluded without imputed area. D v5 reuses unchanged v4 candidates after this reviewed failure, before any D quality evaluation; see [the eligibility addendum](DIRECTION_D_ROUTING_FAILURE_ADDENDUM.md).

| Mode | Cost budget | Architecture k | Circuit | WT PPL | C4 PPL | Full tiles | Area-adjusted tiles |
|---|---:|---:|---|---:|---:|---:|---:|
| graph | 90.0% | 0 | original | 30.6647 | 24.9300 | 6774 | 6774.00 |
| cc | 90.0% | 1 | predecoded | 30.6006 | 24.9541 | 6642 | 6781.88 |
| mixed | 90.0% | 0 | original | 30.6647 | 24.9300 | 6774 | 6774.00 |
| graph | 92.0% | 0 | original | 29.3831 | 24.1984 | 6918 | 6918.00 |
| cc | 92.0% | 1 | predecoded | 29.5270 | 24.3477 | 6792 | 6935.03 |
| mixed | 92.0% | 0 | original | 29.3831 | 24.1984 | 6918 | 6918.00 |
| graph | 94.0% | 0 | original | 28.1051 | 23.6079 | 7086 | 7086.00 |
| cc | 94.0% | 1 | predecoded | 28.6445 | 23.8227 | 6942 | 7088.19 |
| mixed | 94.0% | 0 | original | 28.1051 | 23.6079 | 7086 | 7086.00 |

Architecture k=0 denotes direct input. The additional existing fine-grid graph allocator is evaluated at the same direct-area caps; these points are required before promoting D. See [the control protocol](DIRECTION_D_FINE_GRAPH_CONTROL.md).

| Fine-graph cost budget | WT PPL | C4 PPL | Full linear tiles |
|---:|---:|---:|---:|
| 90.0% | 31.1813 | 24.9023 | 6786 |
| 92.0% | 29.4614 | 24.2552 | 6930 |
| 94.0% | 28.3205 | 23.6964 | 7086 |

## Shared selector hardware

32 receivers, alpha=2, shared activation bank, validated FP16/FP32 FMA, common 10 ns target and floorplan. Global-route area and timing are screening measurements; no CTS, detailed route, SRAM, power or full-array speedup is measured.

| alpha | k | Area (um2) | Ratio to direct | Slack (ns) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 156776.41 | 1.000000 | 0.0633 |
| 2 | 1 | 160632.88 | 1.024599 | 2.5390 |
| 2 | 4 | 163153.49 | 1.040676 | 0.5381 |
| 2 | 8 | 163103.49 | 1.040357 | -0.0428 |
| 2 | 16 | 159894.73 | 1.019890 | 1.1839 |
| 2 | 32 | 159400.50 | 1.016738 | 0.9731 |

## Scope and provenance

Additional activation-predecode controls completed: 1/2. Their common-baseline cost comparison is in [the circuit control report](PREDECODE_CONTROL_REPORT.md).
Retained numerical execution failures: 0. Source and per-window NLL consistency checks passed for 37 full-model records.
Deliberately cancelled executions retained: 1. The generic B calibration was replaced before quality evaluation by validated batched pair scoring; see [the execution note](DIRECTION_B_BATCHED_PAIRING.md).
Pilot results use one calibration seed. Development comparisons and their document intervals do not correct for choosing among directions. The finalist requires a separately frozen comparison on fresh documents.
Prior-work boundaries are recorded in [literature notes](literature/directions_screen_boundaries.md).
The exact protocol is [DIRECTIONS_SCREEN_PROTOCOL.md](DIRECTIONS_SCREEN_PROTOCOL.md).
Cost units and omitted work are explained in [DIRECTIONS_COST_INTERPRETATION.md](DIRECTIONS_COST_INTERPRETATION.md).
Raw ledgers and hashes are retained in [the machine-readable summary](results/directions_screen_summary.json).

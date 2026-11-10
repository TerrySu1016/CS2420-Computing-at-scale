# Maximum group-size ablation

Four new alpha-4/8 evaluations and two explicitly reused alpha-2 evaluations. All use the same seed-0 operator budgets and primal LS. Larger groups do not receive a newly optimized allocation or a larger eligible operator set.

| Budget | Alpha | Block tiles | WT PPL | C4 PPL | C4 / alpha-2 [95% CI] | Minimum selector bits |
|---|---:|---:|---:|---:|---:|---:|
| 87.5% | 2 | 4536 | 29.9779 | 24.4822 | 1.0000 [1.0000, 1.0000] | 10,616,832 |
| 87.5% | 4 | 4536 | 32.2589 | 25.7295 | 1.0509 [1.0467, 1.0552] | 7,080,192 |
| 87.5% | 8 | 4536 | 34.6205 | 27.4244 | 1.1202 [1.1112, 1.1301] | 4,556,544 |
| 75.0% | 2 | 3888 | 35.6516 | 27.0022 | 1.0000 [1.0000, 1.0000] | 21,233,664 |
| 75.0% | 4 | 3888 | 44.0253 | 31.6236 | 1.1711 [1.1616, 1.1814] | 14,164,992 |
| 75.0% | 8 | 3888 | 57.4257 | 39.5341 | 1.4641 [1.4388, 1.4926] | 9,133,824 |

Intervals use 10,000 paired development-document resamples, conditional on one calibration seed. Selector bits are a compact encoding minimum, not actual SRAM allocation. The group builder is a greedy extension of fixed RIA partitions, not an optimal search.

## Selector encoding is not selector logic area

| Budget | Alpha | Compact selector bits | Fixed-width selector bits in compressed operators | Compact total block encoding / dense FP16 values |
|---:|---:|---:|---:|---:|
| 87.5% | 2 | 10,616,832 | 17,694,720 | 0.88315 |
| 87.5% | 4 | 7,080,192 | 35,389,440 | 0.88057 |
| 87.5% | 8 | 4,556,544 | 53,084,160 | 0.87873 |
| 75.0% | 2 | 21,233,664 | 28,311,552 | 0.76618 |
| 75.0% | 4 | 14,164,992 | 56,623,104 | 0.76101 |
| 75.0% | 8 | 9,133,824 | 84,934,656 | 0.75733 |

The compact minimum can fall as alpha rises at fixed group count: more removals are concentrated in fewer multi-input groups, while singleton groups need no selector bits. A fixed-width implementation reserves log2(alpha) bits per packed cell instead. Neither estimate measures allocated SRAM, alignment, traffic or logic area.

Consult [the integrated floating-point broadcast report](./FP_BROADCAST_REPORT.md) for arithmetic and shared-input logic measured together, and [the frontend report](./HARDWARE_FRONTEND_REPORT.md) for the isolated input network. Larger alpha costs more cell area in both studies; neither is a full-chip measurement.

[Protocol](./ALPHA_ABLATION_PROTOCOL.md) · [Raw attempts](./results/alpha_ablation.jsonl)

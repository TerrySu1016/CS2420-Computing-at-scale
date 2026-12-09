# HSP-style mixed-candidate prototype

Six new evaluations plus three exact graph-control references, using development seed 0 only. The mixed solver and both pure restrictions share the same candidates and tile budget. The expanded CC candidates may use attention before exhausting FC2; this differs from the primary staged CC curve. None of these outcomes uses the primary fresh confirmation documents.

| Budget | Method | WT PPL | C4 PPL | Graph / CC blocks | Calibration proxy |
|---|---|---:|---:|---|---:|
| 87.5% | graph | 29.8013 | 24.3980 | 12 / 0 | 0.024593 |
| 87.5% | cc | 30.0331 | 24.3092 | 0 / 12 | 0.020808 |
| 87.5% | hybrid | 29.7118 | 24.1755 | 1 / 11 | 0.017565 |
| 85.0% | graph | 31.4955 | 25.0147 | 12 / 0 | 0.038576 |
| 85.0% | cc | 30.9251 | 24.6804 | 0 / 12 | 0.030691 |
| 85.0% | hybrid | 30.4977 | 24.5464 | 1 / 11 | 0.026649 |
| 75.0% | graph | 39.6863 | 29.4217 | 12 / 0 | 0.133071 |
| 75.0% | cc | 36.0926 | 27.0963 | 0 / 12 | 0.099914 |
| 75.0% | hybrid | 34.8780 | 26.8520 | 3 / 9 | 0.090119 |

## Paired C4 comparisons

Ratios below one favor the first method. Each interval uses 10,000 paired development-document resamples, conditional on the fixed seed. It is not coverage over future calibration seeds.

| Budget | First / second | PPL ratio [95% CI] |
|---|---|---:|
| 87.5% | hybrid / graph | 0.9909 [0.9862, 0.9952] |
| 87.5% | hybrid / expanded cc | 0.9945 [0.9936, 0.9954] |
| 87.5% | expanded cc / staged cc | 0.9929 [0.9900, 0.9957] |
| 85.0% | hybrid / graph | 0.9813 [0.9732, 0.9883] |
| 85.0% | hybrid / expanded cc | 0.9946 [0.9935, 0.9956] |
| 85.0% | expanded cc / staged cc | 0.9882 [0.9845, 0.9918] |
| 75.0% | hybrid / graph | 0.9127 [0.8995, 0.9255] |
| 75.0% | hybrid / expanded cc | 0.9910 [0.9867, 0.9956] |
| 75.0% | expanded cc / staged cc | 1.0035 [1.0014, 1.0058] |

A lower proxy follows from the expanded choice set and is not evidence of improved full-model quality. This adaptation optimizes tile work; it is not a calibrated routing-aware optimizer. Selector area is paid globally on any architecture that supports CC, even in graph-pruned layers.

[Protocol and HSP attribution](./HYBRID_PROTOCOL.md) · [Frozen allocations](./hybrid_launch.json) · [Raw attempts](./results/hybrid.jsonl)

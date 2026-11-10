# Refined development frontier

Adaptive development extension after coarse outcomes. None of these data are a fresh confirmation set.

The primary comparison contains 78 points across two methods, thirteen realized budgets and three calibration seeds. The separate fixed-CC coarse ablation brings the combined campaign to 96 completed points (84 new, 12 historical references).

| Method | Nominal budget | Actual retention | Tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |
|---|---:|---:|---:|---|---|
| graph_sensitive | 75.0000% | 75.0000% | 3888 | 39.6863 / 39.0821 / 40.9524 | 29.4217 / 29.5054 / 29.3860 |
| graph_sensitive | 80.0000% | 79.8611% | 4140 | 35.1662 / 33.7103 / 36.6758 | 26.9007 / 26.9822 / 26.9157 |
| graph_sensitive | 81.0000% | 80.7870% | 4188 | 34.3947 / 32.8465 / 35.9200 | 26.5188 / 26.5860 / 26.5227 |
| graph_sensitive | 82.0000% | 81.9444% | 4248 | 33.5631 / 32.1676 / 34.8364 | 26.0343 / 26.1442 / 26.0276 |
| graph_sensitive | 83.0000% | 82.8704% | 4296 | 32.8788 / 31.7185 / 34.4101 | 25.6963 / 25.8680 / 25.6990 |
| graph_sensitive | 83.3333% | 83.3333% | 4320 | 32.5236 / 31.4393 / 33.9566 | 25.5309 / 25.6602 / 25.5876 |
| graph_sensitive | 84.0000% | 83.7963% | 4344 | 32.2712 / 31.2533 / 33.6996 | 25.3597 / 25.4862 / 25.4391 |
| graph_sensitive | 85.0000% | 84.9537% | 4404 | 31.4955 / 30.6035 / 31.5881 | 25.0147 / 25.1767 / 25.0815 |
| graph_sensitive | 87.5000% | 87.5000% | 4536 | 29.8013 / 29.5874 / 30.7829 | 24.3980 / 24.5530 / 24.4687 |
| graph_sensitive | 88.0000% | 87.9630% | 4560 | 29.5390 / 29.3476 / 30.5747 | 24.2975 / 24.4711 / 24.3643 |
| graph_sensitive | 89.0000% | 88.8889% | 4608 | 28.9405 / 28.9408 / 29.9095 | 24.0719 / 24.1558 / 24.1716 |
| graph_sensitive | 90.0000% | 89.8148% | 4656 | 28.8733 / 28.5418 / 29.2567 | 23.9306 / 23.9842 / 23.9857 |
| graph_sensitive | 95.0000% | 94.9074% | 4920 | 28.0911 / 28.0825 / 28.7116 | 23.3522 / 23.3716 / 23.3987 |
| cc_sensitive | 75.0000% | 75.0000% | 3888 | 35.6516 / 35.6952 / 35.7535 | 27.0022 / 27.1058 / 26.9023 |
| cc_sensitive | 80.0000% | 79.8611% | 4140 | 32.8277 / 32.7859 / 33.2322 | 25.8958 / 26.0446 / 25.9009 |
| cc_sensitive | 81.0000% | 80.7870% | 4188 | 32.4092 / 32.2456 / 32.9140 | 25.7137 / 25.8430 / 25.7277 |
| cc_sensitive | 82.0000% | 81.9444% | 4248 | 31.9234 / 31.9266 / 32.4391 | 25.5115 / 25.7007 / 25.5998 |
| cc_sensitive | 83.0000% | 82.8704% | 4296 | 31.6846 / 31.6529 / 32.2297 | 25.4459 / 25.6362 / 25.5259 |
| cc_sensitive | 83.3333% | 83.3333% | 4320 | 31.5904 / 31.6424 / 32.1867 | 25.4279 / 25.6196 / 25.5049 |
| cc_sensitive | 84.0000% | 83.7963% | 4344 | 31.3597 / 31.4574 / 31.8803 | 25.2697 / 25.4752 / 25.3838 |
| cc_sensitive | 85.0000% | 84.9537% | 4404 | 30.9081 / 30.9207 / 31.2899 | 24.9751 / 25.1752 / 25.1103 |
| cc_sensitive | 87.5000% | 87.5000% | 4536 | 29.9779 / 29.9897 / 30.7091 | 24.4822 / 24.6390 / 24.6222 |
| cc_sensitive | 88.0000% | 87.9630% | 4560 | 29.8405 / 29.8467 / 30.5313 | 24.4008 / 24.5650 / 24.5272 |
| cc_sensitive | 89.0000% | 88.8889% | 4608 | 29.5751 / 29.5336 / 30.2280 | 24.2516 / 24.4219 / 24.3789 |
| cc_sensitive | 90.0000% | 89.8148% | 4656 | 29.2813 / 29.2859 / 29.8767 | 24.1327 / 24.2837 / 24.2109 |
| cc_sensitive | 95.0000% | 94.9074% | 4920 | 28.0956 / 27.9235 / 28.8044 | 23.5419 / 23.6184 / 23.5844 |

## Same-quality break-even

Every development seed must pass. Select only measured points, without interpolation. Extra-work allowance is in equal-time tile units at equal clock; it excludes a complete input schedule. Provisioned frontend area and any global clock loss must be charged separately.

| PPL limit | Criterion | Channel tiles | CC tiles | CC extra-work allowance | Ideal gain including head |
|---:|---|---:|---:|---:|---:|
| +5% | validation | 4608 | 4608 | 0 | 0.000% |
| +5% | c4_heldout | 4608 | 4608 | 0 | 0.000% |
| +5% | both | 4608 | 4608 | 0 | 0.000% |
| +10% | validation | 4404 | 4404 | 0 | 0.000% |
| +10% | c4_heldout | 4344 | 4344 | 0 | 0.000% |
| +10% | both | 4404 | 4404 | 0 | 0.000% |

## Paired C4 NLL: CC minus channel

10,000 paired C4 document resamples conditional on the three fixed calibration pipelines; not population-seed intervals or multiplicity-adjusted tests.

| Budget | Mean difference [95% CI] |
|---:|---:|
| 75.0000% | -0.086315 [-0.102618, -0.070896] |
| 80.0000% | -0.037292 [-0.047947, -0.027725] |
| 81.0000% | -0.029870 [-0.039532, -0.021284] |
| 82.0000% | -0.017989 [-0.026260, -0.010735] |
| 83.0000% | -0.008516 [-0.016326, -0.001557] |
| 83.3333% | -0.002956 [-0.010666, 0.003707] |
| 84.0000% | -0.002054 [-0.009121, 0.004141] |
| 85.0000% | -0.000165 [-0.006611, 0.005472] |
| 87.5000% | 0.004399 [-0.000030, 0.008295] |
| 88.0000% | 0.004914 [0.001390, 0.008131] |
| 89.0000% | 0.008977 [0.006704, 0.011204] |
| 90.0000% | 0.010055 [0.008080, 0.012022] |
| 95.0000% | 0.008832 [0.006362, 0.011659] |

![Refined quality curve](./figures/phase4/refined_curves.png)

See [the declared refinement](./REFINEMENT_PROTOCOL.md), [raw refined ledger](./results/phase4_refined.jsonl), and [hardware frontend measurement](./HARDWARE_FRONTEND_REPORT.md).

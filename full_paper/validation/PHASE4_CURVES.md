# Phase 4: fair development curves

54 points: 42 new evaluations and 12 exact historical references. Calibration seeds 0/1/2 are development evidence.

One child process exited with an empty log before recording a result. Its cause and numeric exit code were unavailable; the unchanged configuration completed on retry. The append-only ledger preserves the failed attempt separately. It is not counted as an additional replicate.

| Budget | Method | Tiles | WT PPL (0 / 1 / 2) | C4 PPL (0 / 1 / 2) |
|---:|---|---:|---|---|
| 95.0% | graph_sensitive | 4920 | 28.0911 / 28.0825 / 28.7116 | 23.3522 / 23.3716 / 23.3987 |
| 90.0% | graph_sensitive | 4656 | 28.8733 / 28.5418 / 29.2567 | 23.9306 / 23.9842 / 23.9857 |
| 87.5% | graph_sensitive | 4536 | 29.8013 / 29.5874 / 30.7829 | 24.3980 / 24.5530 / 24.4687 |
| 85.0% | graph_sensitive | 4404 | 31.4955 / 30.6035 / 31.5881 | 25.0147 / 25.1767 / 25.0815 |
| 80.0% | graph_sensitive | 4140 | 35.1662 / 33.7103 / 36.6758 | 26.9007 / 26.9822 / 26.9157 |
| 75.0% | graph_sensitive | 3888 | 39.6863 / 39.0821 / 40.9524 | 29.4217 / 29.5054 / 29.3860 |
| 95.0% | cc_fixed | 4920 | 28.6419 / 28.7236 / 29.1337 | 23.7205 / 23.8067 / 23.7752 |
| 90.0% | cc_fixed | 4656 | 29.5042 / 29.5731 / 30.1646 | 24.3397 / 24.5093 / 24.4759 |
| 87.5% | cc_fixed | 4536 | 30.3190 / 30.2771 / 30.9525 | 24.6954 / 24.8650 / 24.8264 |
| 85.0% | cc_fixed | 4404 | 31.0651 / 30.9982 / 31.5662 | 25.0956 / 25.2769 / 25.1796 |
| 80.0% | cc_fixed | 4140 | 32.7884 / 32.8291 / 33.5337 | 25.8338 / 25.9920 / 25.8716 |
| 75.0% | cc_fixed | 3888 | 36.0818 / 36.1925 / 36.4162 | 27.2190 / 27.3333 / 27.1914 |
| 95.0% | cc_sensitive | 4920 | 28.0956 / 27.9235 / 28.8044 | 23.5419 / 23.6184 / 23.5844 |
| 90.0% | cc_sensitive | 4656 | 29.2813 / 29.2859 / 29.8767 | 24.1327 / 24.2837 / 24.2109 |
| 87.5% | cc_sensitive | 4536 | 29.9779 / 29.9897 / 30.7091 | 24.4822 / 24.6390 / 24.6222 |
| 85.0% | cc_sensitive | 4404 | 30.9081 / 30.9207 / 31.2899 | 24.9751 / 25.1752 / 25.1103 |
| 80.0% | cc_sensitive | 4140 | 32.8277 / 32.7859 / 33.2322 | 25.8958 / 26.0446 / 25.9009 |
| 75.0% | cc_sensitive | 3888 | 35.6516 / 35.6952 / 35.7535 | 27.0022 / 27.1058 / 26.9023 |

## Equal-quality break-even

Each method must pass the PPL limit for every development seed. Select only measured points; do not interpolate or hide nonmonotonic points. A zero allowance means any positive extra CC cost loses at that grid resolution. The unchanged head (2,358 tiles) cancels only in the equal-clock pairwise difference. Clock changes also affect unchanged work.

| PPL limit | Criterion | Channel tiles | Fixed CC tiles | Adaptive CC tiles | Adaptive CC extra-work allowance |
|---:|---|---:|---:|---:|---:|
| +5% | validation | 4656 | 4656 | 4656 | 0 |
| +5% | c4_heldout | 4656 | 4920 | 4656 | 0 |
| +5% | both | 4656 | 4920 | 4656 | 0 |
| +10% | validation | 4404 | 4404 | 4404 | 0 |
| +10% | c4_heldout | 4404 | 4404 | 4404 | 0 |
| +10% | both | 4404 | 4404 | 4404 | 0 |

## Paired differences

10,000 paired C4 document resamples, averaging each document over the three fixed pipelines; no population-seed, checkpoint, model-family or multiple-comparison coverage.
 Negative differences favor the first method.

| Budget | First minus second | Mean NLL difference [95% CI] |
|---:|---|---:|
| 95.0% | cc_sensitive - graph_sensitive | 0.008832 [0.006395, 0.011650] |
| 95.0% | cc_fixed - graph_sensitive | 0.016684 [0.013520, 0.020407] |
| 95.0% | cc_sensitive - cc_fixed | -0.007852 [-0.009034, -0.006764] |
| 90.0% | cc_sensitive - graph_sensitive | 0.010055 [0.008121, 0.012008] |
| 90.0% | cc_fixed - graph_sensitive | 0.019612 [0.017081, 0.022221] |
| 90.0% | cc_sensitive - cc_fixed | -0.009557 [-0.010851, -0.008267] |
| 87.5% | cc_sensitive - graph_sensitive | 0.004399 [-0.000036, 0.008286] |
| 87.5% | cc_fixed - graph_sensitive | 0.013086 [0.008179, 0.017365] |
| 87.5% | cc_sensitive - cc_fixed | -0.008687 [-0.009656, -0.007687] |
| 85.0% | cc_sensitive - graph_sensitive | -0.000165 [-0.006713, 0.005364] |
| 85.0% | cc_fixed - graph_sensitive | 0.003702 [-0.003323, 0.009609] |
| 85.0% | cc_sensitive - cc_fixed | -0.003867 [-0.004607, -0.003069] |
| 80.0% | cc_sensitive - graph_sensitive | -0.037292 [-0.048055, -0.027738] |
| 80.0% | cc_fixed - graph_sensitive | -0.039141 [-0.050030, -0.029419] |
| 80.0% | cc_sensitive - cc_fixed | 0.001849 [0.000403, 0.003137] |
| 75.0% | cc_sensitive - graph_sensitive | -0.086315 [-0.102666, -0.070957] |
| 75.0% | cc_fixed - graph_sensitive | -0.077302 [-0.094521, -0.060728] |
| 75.0% | cc_sensitive - cc_fixed | -0.009014 [-0.012720, -0.006225] |

Actual integer linear tile counts plus explicit conditional overhead; not measured latency. Graph baseline has its own sensitivity. Eligible operator spaces differ.

The coarse method physically slices FFN producer and consumer weights and applies LS, while CC may also compress selected attention projections. Sensitivity uses the same four calibration sequences and allocation rule, with each method measured through its own intervention. This controls allocation strength without making operator eligibility identical.

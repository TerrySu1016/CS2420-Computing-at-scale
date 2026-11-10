# Full-pipeline component checks

Nine declared configurations at OPT-125M seed 0 and 4,536 block tiles: seven new evaluations plus two exact 128-sequence references. All use development WT/C4 data and the same unchanged 2,358-tile vocabulary head.

| Method | Calibration sequences | WT PPL | C4 PPL |
|---|---:|---:|---:|
| ria | 128 | 29.9779 | 24.4822 |
| graph | 128 | 29.8013 | 24.3980 |
| fixed | 128 | 29.8703 | 24.5954 |
| swap | 128 | 29.9837 | 24.6141 |
| ria_no_ls | 128 | 31.6739 | 25.2713 |
| ria | 32 | 32.4592 | 25.2446 |
| graph | 32 | 31.7280 | 24.9685 |
| ria | 64 | 30.5343 | 24.6738 |
| graph | 64 | 30.5912 | 24.5503 |

## Paired C4 comparisons

10,000 paired C4 document resamples, conditional on the specified fixed calibration pipelines. These are development comparisons, without coverage over future calibration seeds or correction for multiple tests.

Ratios below one favor the first configuration. Calibration amount changes the entire pipeline: moments, grouping, own-method sensitivity and allocation, as well as LS. Grouping uses the frozen 128-sequence allocation. The no-LS control has exactly the same support hashes as its compensated reference.

| First / second | PPL ratio [95% CI] |
|---|---:|
| fixed n=128 / ria n=128 | 1.0046 [1.0025, 1.0067] |
| swap n=128 / ria n=128 | 1.0054 [1.0034, 1.0074] |
| ria_no_ls n=128 / ria n=128 | 1.0322 [1.0281, 1.0366] |
| ria n=32 / ria n=128 | 1.0311 [1.0171, 1.0508] |
| ria n=64 / ria n=128 | 1.0078 [1.0029, 1.0150] |
| graph n=32 / graph n=128 | 1.0234 [1.0058, 1.0481] |
| graph n=64 / graph n=128 | 1.0062 [0.9978, 1.0177] |
| ria n=32 / graph n=32 | 1.0111 [1.0037, 1.0170] |
| ria n=64 / graph n=64 | 1.0050 [0.9978, 1.0109] |
| ria n=128 / graph n=128 | 1.0035 [0.9998, 1.0069] |

The bounded random-swap control uses the existing implementation with 4N proposals; this is not an equal-runtime search comparison. A single calibration seed cannot establish a general ordering of grouping algorithms. Alpha remains 2 in every case.

[Declared protocol](./COMPONENT_ABLATION_PROTOCOL.md) | [Raw attempts](./results/component_ablations.jsonl)

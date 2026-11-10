# OPT-350M adaptive robustness and quality frontier

This extension was declared after viewing the initial seed-0 87.5% result. It is development evidence, not independent confirmation. Eighteen points comprise sixteen new runs and two exact initial references; the earlier 75% failures remain in the [initial report](./OPT350_PHASE4_REPORT.md).

Dense WT PPL: 22.7882; C4 PPL: 19.6518.

| Method | Nominal budget | Block tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |
|---|---:|---:|---|---|
| graph_sensitive | 90.0% | 16576 | 24.7478 / 25.0126 / 25.8589 | 21.2725 / 21.3655 / 21.3775 |
| graph_sensitive | 87.5% | 16128 | 25.7698 / 25.8877 / 26.9796 | 21.8635 / 21.9506 / 21.9682 |
| graph_sensitive | 85.0% | 15664 | 26.8288 / 26.9828 / 28.4652 | 22.5584 / 22.6780 / 22.8268 |
| cc_sensitive | 90.0% | 16576 | 24.0371 / 23.9373 / 24.9291 | 20.8274 / 20.8687 / 20.9118 |
| cc_sensitive | 87.5% | 16128 | 24.7232 / 24.9590 / 25.5631 | 21.2040 / 21.3003 / 21.3203 |
| cc_sensitive | 85.0% | 15664 | 25.5804 / 25.8150 / 26.4211 | 21.7949 / 21.8725 / 21.8775 |

## Matched-work paired comparisons

10,000 paired C4 document resamples, conditional on the specified fixed calibration pipelines. These are development comparisons, without coverage over future calibration seeds or correction for multiple tests.

C4 ratios below one favor CC. Intervals below average document-level NLL differences over the three fixed calibration pipelines before resampling documents.

| Nominal budget | CC / channel C4 PPL [95% CI] | Per-seed mean NLL difference |
|---:|---:|---|
| 90.0% | 0.9780 [0.9721, 0.9832] | -0.021145 / -0.023526 / -0.022026 |
| 87.5% | 0.9702 [0.9624, 0.9774] | -0.030632 / -0.030075 / -0.029938 |
| 85.0% | 0.9630 [0.9532, 0.9720] | -0.034432 / -0.036169 / -0.042479 |

## Same-quality work allowance

Every seed must pass both development datasets. Choose only measured settings, with dense fallback. No interpolation or continuous-optimum claim. One tile denotes a 128-square linear work unit; it is not measured latency.

The three-seed grid starts at 90% retention. A dense fallback means no tested compressed point passes; milder unmeasured budgets above 90% may still satisfy the quality limit.

| PPL limit | Channel tiles | CC tiles | Extra CC-work allowance at equal clock | Ideal linear-only gain, including head/projections |
|---:|---:|---:|---:|---:|
| +5% | 18432 | 18432 | 0 | 0.000% |
| +10% | 18432 | 16576 | 1856 | 10.191% |

The unchanged vocabulary head and embedding projections cost 1,636 additional tiles. Attention products, nonlinearities, memory traffic, selection stalls, clock loss and provisioned selector area are excluded from these work counts. Read the [hardware evidence](./FP_MAC_REPORT.md) before interpreting payoff.

![Development curves](./figures/phase4/opt350_refined.png)

[Declared protocol](./OPT350_REFINEMENT_PROTOCOL.md) | [Raw attempts](./results/opt350_refined.jsonl)

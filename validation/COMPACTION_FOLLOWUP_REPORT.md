# Follow-up: physical producer compaction and robust mixed choices

Completed **51 new full PPL evaluations** plus **18 exact historical references**. All declared configurations are present. This is adaptive development on the existing WT/C4 data; the Phase 4 fresh confirmation set was not consulted. Earlier reports remain historical snapshots.

Retained execution failures: **1**. The bracket-control child for seed 0 at 93.5% exited with native code 0xC0000409 before producing log output or a quality record. Its cause is unconfirmed. The identical configuration and frozen numerical sources were retried; the failed attempt remains in the ledger and does not count as an additional replicate or a model-quality failure.

## Physical compaction: implementation and numerical checks

FC1 rows/bias and FC2 columns are physically reduced. Groups and selectors are remapped to the same original inputs; packed values are unchanged. The pass uses selected support, including selected zero values, with no magnitude threshold. It is established dead-feature elimination.

For the surviving-coordinate selector S, the packed FC2 matrix satisfies W2 = W2 Sᵀ S. Because the OPT FFN activation φ is pointwise, `W2 φ(W1 x + b1) + b2 = (W2 Sᵀ) φ(S W1 x + S b1) + b2` in exact arithmetic. This is a statement about identically zero columns of the modified weight matrix, not an assumption that a calibration-inactive feature stays inactive forever.

All **21** full-model compaction points pass the prespecified numerical gate. Maximum calibration-logit relative L2 error: **0.000948256**. Largest absolute full-PPL log ratio: **2.31472e-05** (limit 0.001). This supports negligible numerical change in these evaluations, not bitwise CUDA identity.

| Model | Method | Nominal budget | Seed | Parent → compact tiles | Removed producers | WT PPL | C4 PPL |
|---|---|---:|---:|---:|---:|---:|---:|
| opt350 | cc | 90.0% | 0 | 16576 → 16576 | 3 | 24.0374 | 20.8270 |
| opt350 | cc | 90.0% | 1 | 16576 → 16576 | 3 | 23.9373 | 20.8692 |
| opt350 | cc | 90.0% | 2 | 16576 → 16576 | 4 | 24.9291 | 20.9117 |
| opt125 | cc | 87.5% | 0 | 4536 → 4440 | 2320 | 30.0330 | 24.3088 |
| opt125 | hybrid | 87.5% | 0 | 4536 → 4494 | 1073 | 29.7117 | 24.1758 |
| opt125 | cc | 85.0% | 0 | 4404 → 4308 | 2320 | 30.9247 | 24.6804 |
| opt125 | hybrid | 85.0% | 0 | 4404 → 4362 | 1073 | 30.4978 | 24.5464 |
| opt125 | cc | 75.0% | 0 | 3888 → 3792 | 2320 | 36.0923 | 27.0963 |
| opt125 | hybrid | 75.0% | 0 | 3888 → 3876 | 324 | 34.8782 | 26.8519 |
| opt125 | cc | 87.5% | 1 | 4536 → 4440 | 2320 | 29.8497 | 24.3920 |
| opt125 | hybrid | 87.5% | 1 | 4536 → 4494 | 1072 | 29.5710 | 24.2948 |
| opt125 | cc | 85.0% | 1 | 4404 → 4308 | 2320 | 30.8190 | 24.8001 |
| opt125 | hybrid | 85.0% | 1 | 4404 → 4362 | 1072 | 30.5012 | 24.6635 |
| opt125 | cc | 75.0% | 1 | 3888 → 3792 | 2320 | 36.2367 | 27.1257 |
| opt125 | hybrid | 75.0% | 1 | 3888 → 3876 | 323 | 35.2500 | 26.9339 |
| opt125 | cc | 87.5% | 2 | 4536 → 4440 | 2320 | 30.6068 | 24.3887 |
| opt125 | hybrid | 87.5% | 2 | 4536 → 4494 | 1075 | 30.2275 | 24.2361 |
| opt125 | cc | 85.0% | 2 | 4404 → 4308 | 2320 | 31.3037 | 24.7224 |
| opt125 | hybrid | 85.0% | 2 | 4404 → 4362 | 1075 | 31.0118 | 24.5903 |
| opt125 | cc | 75.0% | 2 | 3888 → 3792 | 2320 | 36.3269 | 27.0883 |
| opt125 | hybrid | 75.0% | 2 | 3888 → 3870 | 560 | 35.2419 | 26.7045 |

## Mixed choice: same-solver, same-work parent controls

The existing HSP-style candidate generator and quadratic sensitivity proxy are unchanged. At each budget, each method has its own calibration sensitivity and the same solver. A block chooses graph narrowing or CC; within-block combinations are not searched.

| Budget | Method | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |
|---:|---|---|---|
| 87.5% | graph | 29.8013 / 29.5874 / 30.7829 | 24.3980 / 24.5530 / 24.4687 |
| 87.5% | cc | 30.0331 / 29.8497 / 30.6070 | 24.3092 / 24.3922 / 24.3890 |
| 87.5% | hybrid | 29.7118 / 29.5710 / 30.2274 | 24.1755 / 24.2947 / 24.2357 |
| 85.0% | graph | 31.4955 / 30.6035 / 31.5881 | 25.0147 / 25.1767 / 25.0815 |
| 85.0% | cc | 30.9251 / 30.8189 / 31.3041 | 24.6804 / 24.8000 / 24.7224 |
| 85.0% | hybrid | 30.4977 / 30.5011 / 31.0121 | 24.5464 / 24.6634 / 24.5901 |
| 75.0% | graph | 39.6863 / 39.0821 / 40.9524 | 29.4217 / 29.5054 / 29.3860 |
| 75.0% | cc | 36.0926 / 36.2369 / 36.3267 | 27.0963 / 27.1256 / 27.0881 |
| 75.0% | hybrid | 34.8780 / 35.2502 / 35.2422 | 26.8520 / 26.9337 / 26.7044 |

| Budget | Comparison | Wins on both datasets, seeds 0 / 1 / 2 | Paired C4 ratio [95% CI] |
|---:|---|---|---:|
| 87.5% | hybrid / graph | True / True / True | 0.9903 [0.9849, 0.9951] |
| 87.5% | hybrid / cc | True / True / True | 0.9947 [0.9940, 0.9956] |
| 85.0% | hybrid / graph | True / True / True | 0.9804 [0.9724, 0.9876] |
| 85.0% | hybrid / cc | True / True / True | 0.9946 [0.9938, 0.9954] |
| 75.0% | hybrid / graph | True / True / True | 0.9114 [0.8982, 0.9245] |
| 75.0% | hybrid / cc | True / True / True | 0.9899 [0.9866, 0.9935] |

C4 intervals average the three fixed pipelines within each document, then use 10,000 paired document resamples. They do not provide future-seed coverage or multiplicity control. All per-seed ratios are in the machine-readable summary.

## Stronger OPT-350M mild graph baseline

| Nominal budget | Tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |
|---:|---:|---|---|
| 95.0% | 17504 | 23.2188 / 23.1897 / 24.6329 | 20.3024 / 20.3192 / 20.4809 |
| 94.0% | 17312 | 23.4207 / 23.3780 / 24.8989 | 20.4579 / 20.4818 / 20.6171 |
| 93.5% | 17232 | 23.5343 / 23.5843 / 24.9712 | 20.5243 / 20.5630 / 20.7107 |
| 93.0% | 17136 | 23.6877 / 23.9710 / 25.1275 | 20.6077 / 20.7671 / 20.7889 |
| 92.5% | 17040 | 23.7506 / 24.1334 / 25.2880 | 20.6741 / 20.8540 / 20.8935 |
| 91.0% | 16768 | 24.4231 / 24.7409 / 25.4125 | 21.0565 / 21.1694 / 21.1581 |
| 90.0% | 16576 | 24.7478 / 25.0126 / 25.8589 | 21.2725 / 21.3655 / 21.3775 |
| 87.5% | 16128 | 25.7698 / 25.8877 / 26.9796 | 21.8635 / 21.9506 / 21.9682 |
| 85.0% | 15664 | 26.8288 / 26.9828 / 28.4652 | 22.5584 / 22.6780 / 22.8268 |

## Same-quality cost screens

A gate requires every calibration seed to pass on both datasets. The cost of a qualifying configuration is the largest actual tile count among its three seeds. Graph uses its full available grid, including the new mild 350M controls. These are measured-grid frontiers, not continuous optima. A dense fallback requires no selector-equipped architecture.

Dense references (WT / C4 PPL): OPT-125M **28.802830 / 23.269589**; OPT-350M **22.788248 / 19.651758**. Gates use the full-precision recorded values, not rounded table entries.

| Model | PPL gate | Method | Selected budget | Worst-seed tiles | Graph tiles | Extra work allowed, same PE count | Extra work allowed, area screen | Area-screen ratio |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| opt125 | +5% | cc_parent | 100.0% | 5184 | 4608 | -576 | -576.00 | 0.92363 |
| opt125 | +10% | cc_parent | 85.0% | 4404 | 4404 | 0 | -280.97 | 0.95845 |
| opt125 | +5% | cc_compact | 100.0% | 5184 | 4608 | -576 | -576.00 | 0.92363 |
| opt125 | +10% | cc_compact | 85.0% | 4308 | 4404 | 96 | -184.97 | 0.97225 |
| opt125 | +5% | hybrid_parent | 87.5% | 4536 | 4608 | 72 | -217.44 | 0.96846 |
| opt125 | +10% | hybrid_parent | 85.0% | 4404 | 4404 | 0 | -280.97 | 0.95845 |
| opt125 | +5% | hybrid_compact | 87.5% | 4494 | 4608 | 114 | -175.44 | 0.97440 |
| opt125 | +10% | hybrid_compact | 85.0% | 4362 | 4404 | 42 | -238.97 | 0.96444 |
| opt350 | +5% | cc_parent | 100.0% | 18432 | 18432 | 0 | 0.00 | 1.00000 |
| opt350 | +10% | cc_parent | 90.0% | 16576 | 17232 | 656 | -127.98 | 0.99297 |
| opt350 | +5% | cc_compact | 100.0% | 18432 | 18432 | 0 | 0.00 | 1.00000 |
| opt350 | +10% | cc_compact | 90.0% | 16576 | 17232 | 656 | -127.98 | 0.99297 |

The area screen applies the integrated 16-receiver alpha-2 macro ratio 1.04335206251 globally, including graph-selected layers, and includes unchanged head/projection work. It assumes continuously scalable compute throughput and equal clocks, and excludes unknown additional delivery stalls. A ratio above one is conditional headroom, not measured speedup. Memory, full-array input scheduling, nonlinear operations, physical design and actual throughput still need validation. A negative allowance fails this hardware-payoff screen even if PPL improves.

## What this can establish

- Quality improvements must be stated against both matched pure restrictions and with their seed exceptions.
- A support-preserving compiler pass can remove genuine producer work; it does not invent a new pruning method.
- A smaller tile count is useful only if the saved work covers globally provisioned hardware and input delivery.
- Generic hybrid selection, channel permutation, LS recovery and dead-feature elimination are prior ideas. Any contribution here must be the verified CC-specific tradeoff and implementation evidence.

## Reproduction

Use the pinned validation environment and model/calibration caches documented in [the validation README](./README.md). The old Phase 4 sources and ledgers are unchanged. Run the following serially with the validation environment's Python; completed configurations are verified/reused rather than counted again. Frozen launch hashes reject altered experimental sources.

```text
python validation/test_producer_compaction.py
python validation/run_followup350_mild_suite.py
python validation/run_compaction_followup_suite.py
python validation/run_followup350_bracket_suite.py
python validation/summarize_compaction_followup.py
python validation/plot_compaction_followup.py
```

The [compiler pass](../ccpack/producer_compaction.py) and [pipeline runner](./run_compaction_followup.py) implement the new graph and its checks. The parent mixed-quality comparison is at matched work before compaction; after compaction, the two methods can save different work. Compare those final pipelines with the actual cost/quality frontier, not by calling their nominal budgets identical hardware cost.

[Frozen protocol](./FOLLOWUP_COMPACTION_PROTOCOL.md) · [Compaction raw records](./results/compaction_followup.jsonl) · [Stronger baseline raw records](./results/followup350_mild.jsonl) · [Adaptive frontier refinement](./FOLLOWUP350_BRACKET_PROTOCOL.md) · [Refinement raw records](./results/followup350_bracket.jsonl) · [Machine-readable summary](./results/compaction_followup_summary.json)

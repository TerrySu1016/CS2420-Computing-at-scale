# Zero-shot downstream results

Full zero-shot tasks; one development calibration seed. 10,000 paired example resamples, conditional on the fixed pipelines. No population-seed or multiple-testing coverage.

| Method | Tile retention | Task | Examples | Accuracy | Normalized accuracy |
|---|---:|---|---:|---:|---:|
| dense | 100.0% | piqa | 1838 | 62.84% | 62.02% |
| dense | 100.0% | hellaswag | 10042 | 29.18% | 31.35% |
| dense | 100.0% | arc_easy | 2376 | 43.52% | 39.98% |
| cc_sensitive | 87.5% | piqa | 1838 | 62.84% | 61.86% |
| cc_sensitive | 87.5% | hellaswag | 10042 | 28.91% | 31.00% |
| cc_sensitive | 87.5% | arc_easy | 2376 | 43.27% | 39.77% |
| graph_sensitive | 87.5% | piqa | 1838 | 63.49% | 62.35% |
| graph_sensitive | 87.5% | hellaswag | 10042 | 28.88% | 31.22% |
| graph_sensitive | 87.5% | arc_easy | 2376 | 43.43% | 39.65% |
| cc_sensitive | 75.0% | piqa | 1838 | 62.30% | 61.04% |
| cc_sensitive | 75.0% | hellaswag | 10042 | 28.29% | 30.23% |
| cc_sensitive | 75.0% | arc_easy | 2376 | 42.80% | 38.51% |
| graph_sensitive | 75.0% | piqa | 1838 | 62.40% | 60.34% |
| graph_sensitive | 75.0% | hellaswag | 10042 | 28.41% | 30.25% |
| graph_sensitive | 75.0% | arc_easy | 2376 | 42.63% | 39.10% |

## Paired accuracy differences

Positive differences favor the first pipeline. Intervals below are percentage points; no hypothesis was chosen after seeing these task outcomes.

| First | Second | Task | Metric | Difference [95% CI], percentage points |
|---|---|---|---|---:|
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | piqa | acc | -0.653 [-1.578, 0.218] |
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | piqa | acc_norm | -0.490 [-1.415, 0.382] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | piqa | acc | -0.109 [-1.306, 1.088] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | piqa | acc_norm | 0.707 [-0.544, 1.959] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | piqa | acc | 0.000 [-1.034, 0.979] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | piqa | acc_norm | -0.163 [-1.088, 0.762] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | piqa | acc | 0.653 [-0.272, 1.578] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | piqa | acc_norm | 0.326 [-0.545, 1.251] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | piqa | acc | -0.544 [-1.741, 0.653] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | piqa | acc_norm | -0.979 [-2.176, 0.218] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | piqa | acc | -0.435 [-1.687, 0.871] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | piqa | acc_norm | -1.687 [-3.047, -0.272] |
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | hellaswag | acc | 0.030 [-0.249, 0.319] |
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | hellaswag | acc_norm | -0.219 [-0.588, 0.139] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | hellaswag | acc | -0.119 [-0.518, 0.279] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | hellaswag | acc_norm | -0.020 [-0.538, 0.498] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | hellaswag | acc | -0.269 [-0.558, 0.020] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | hellaswag | acc_norm | -0.349 [-0.747, 0.050] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | hellaswag | acc | -0.299 [-0.588, -0.010] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | hellaswag | acc_norm | -0.129 [-0.518, 0.249] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | hellaswag | acc | -0.886 [-1.275, -0.498] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | hellaswag | acc_norm | -1.115 [-1.633, -0.597] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | hellaswag | acc | -0.767 [-1.215, -0.329] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | hellaswag | acc_norm | -1.095 [-1.673, -0.538] |
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | arc_easy | acc | -0.168 [-1.094, 0.715] |
| ['cc_sensitive', 0.875] | ['graph_sensitive', 0.875] | arc_easy | acc_norm | 0.126 [-0.673, 0.926] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | arc_easy | acc | 0.168 [-1.052, 1.389] |
| ['cc_sensitive', 0.75] | ['graph_sensitive', 0.75] | arc_easy | acc_norm | -0.589 [-1.768, 0.547] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | arc_easy | acc | -0.253 [-1.221, 0.715] |
| ['cc_sensitive', 0.875] | ['dense', 1.0] | arc_easy | acc_norm | -0.210 [-1.052, 0.631] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | arc_easy | acc | -0.084 [-1.094, 0.926] |
| ['graph_sensitive', 0.875] | ['dense', 1.0] | arc_easy | acc_norm | -0.337 [-1.136, 0.421] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | arc_easy | acc | -0.715 [-2.020, 0.547] |
| ['cc_sensitive', 0.75] | ['dense', 1.0] | arc_easy | acc_norm | -1.473 [-2.652, -0.295] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | arc_easy | acc | -0.884 [-2.146, 0.463] |
| ['graph_sensitive', 0.75] | ['dense', 1.0] | arc_easy | acc_norm | -0.884 [-2.062, 0.253] |

![Paired downstream comparisons](./figures/phase4/downstream_paired.png)

Model/data revisions, prompts, per-example scores and correctness are preserved in the raw results. See [the frozen protocol](./LMEVAL_PROTOCOL.md) and [machine-readable summary](./results/lmeval_summary.json).

1 execution failure(s) remain in the separate failure ledger. A failed metadata serialization supplies no model-quality observation and is not another replicate. See [the execution amendment](./LMEVAL_EXECUTION_NOTES.md).

The model was supplied to the harness as a local instantiated model. Its generic internal revision field says main and the workspace Git field is empty; the outer record instead stores the pinned checkpoint revision and source hashes. No model download or inference revision change occurred.

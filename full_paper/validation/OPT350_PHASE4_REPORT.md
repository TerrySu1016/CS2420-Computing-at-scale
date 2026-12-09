# OPT-350M development check

One calibration seed, two prespecified budgets, 122 full 2,048-token WT validation windows (1,193 trailing tokens omitted) and 64 C4 development documents. Intervals resample paired C4 documents 10,000 times, conditional on a fixed model; they do not establish robustness over seeds or model families.

OPT-350M differs from OPT-125M in depth, width, post-layer normalization and embedding projections. This is a second checkpoint check, not a controlled model-size experiment.

Here cc_fixed means fixed integer allocation across layers; its groups still use RIA reallocation. It is distinct from the later fixed-consecutive-group ablation.

| Method | Block tiles | WT PPL | C4 PPL | C4 / dense [95% CI] | Both datasets within +10%? |
|---|---:|---:|---:|---:|---|
| dense (100.0%) | 18432 | 22.7882 | 19.6518 | 1.0000 [1.0000, 1.0000] | True |
| cc_fixed (87.5%) | 16128 | 25.2238 | 21.5387 | 1.0960 [1.0881, 1.1042] | False |
| cc_sensitive (87.5%) | 16128 | 24.7232 | 21.2040 | 1.0790 [1.0712, 1.0872] | True |
| graph_sensitive (87.5%) | 16128 | 25.7698 | 21.8635 | 1.1125 [1.0979, 1.1286] | False |
| cc_fixed (75.0%) | 13824 | 30.2459 | 24.0120 | 1.2219 [1.2026, 1.2430] | False |
| cc_sensitive (75.0%) | 13824 | 29.7286 | 23.9185 | 1.2171 [1.1984, 1.2375] | False |
| graph_sensitive (75.0%) | 13824 | 33.7741 | 26.9959 | 1.3737 [1.3286, 1.4240] | False |

## Matched-work comparison

Ratios below are CC / channel-pruned PPL; below one favors CC. Both methods pay the same block tile work at each budget, before charging CC routing. This is not a same-quality cost frontier.

| Budget | CC / channel C4 PPL [95% CI] |
|---|---:|
| 87.5% | 0.9698 [0.9625, 0.9765] |
| 75.0% | 0.8860 [0.8664, 0.9056] |

The dense model uses 18,432 block tiles plus 1,636 unchanged head/projection tiles. Tile counts omit attention matrix products, nonlinearities, routing and the memory schedule; they are work proxies, not measured end-to-end speedups.

[Protocol](./PHASE4_SECOND_MODEL_PROTOCOL.md) · [Raw attempts](./results/opt350_phase4.jsonl)

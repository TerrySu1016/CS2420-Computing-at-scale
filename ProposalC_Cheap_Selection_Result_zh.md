# Proposal C: Complete results for cheaper compensation-aware selection

The selected method is **Batch from OBS** (`obs_parallel`). We completed full-model evaluations of 7 candidates, then checked the finalist at two budgets, with two fixed calibration seeds and fresh documents. We also ran a single-seed transfer check on OPT-350M.

The main idea is to estimate whether other inputs can compensate for a removed input, rather than relying only on its weight and activation magnitude. A cheap second-order score selects the initial inputs, followed by one LS fit. Potentially beneficial selection changes are then applied together, followed by a second LS fit. Any output row whose error increases reverts to the first fit.

| 125M tile budget | Fresh-document PPL reduction relative to the original score + LS | Processing time: this method / previous expensive search |
|---|---:|---:|
| 87.5% | 1.46% (interval 1.15%-1.83%) | 35.1 seconds / 330.0 seconds |
| 75.0% | 3.11% (interval 2.67%-3.60%) | 71.8 seconds / 772.2 seconds |

Supplementary check at the 350M, 90% budget: fresh-document PPL 21.119 to 20.883. This uses only one calibration seed and provides preliminary transfer evidence.

All development results are retained, including the unsuccessful sum-and-difference input transform, batched selection swaps, and SparseGPT-style selection. The finalist was frozen before the new evaluation. Both budgets passed the statistical criteria and the predefined processing-time and gain-retention targets.

**Novelty has not been established.** Second-order scoring and LS both have substantial prior work; these results do not establish a new pruning algorithm. The progress is a more economical implementation than the previous search and the elimination of unsuccessful candidates. This does not automatically establish that CC pays off against channel pruning or meets the evidence requirements for publication.

At the 75% budget, WikiText PPL remains 34.319, about 19.2% worse than the original model at 28.803. The earlier ceiling of +10% therefore remains unmet. See the [original-model record](validation/COMPACTION_FOLLOWUP_REPORT.md).

All runs used the local RTX 3060 Laptop 6 GB; no GPU was rented. The reported time measures model processing starting from cached calibration statistics and groups, not inference acceleration. Previous experiments, documents, and slides are retained.

[Full report](validation/CHEAP_SELECTION_REPORT.md) | [Results figure](validation/figures/cheap_selection/comparison.pdf) | [Raw statistics](validation/results/cheap_selection_summary.json) | [Novelty review](validation/literature/cheap_selection_novelty.md)

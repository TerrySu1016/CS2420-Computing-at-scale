# LS-aware CC survivor selection: completed experiment

All eight frozen full-model configurations completed. The comparison changes only the within-pair survivor choice; groups, layer budgets, calibration tensors, LS damping and deployment precision are matched. No gradient recovery is performed.

The bounded search tests at most 64 pair exchanges per output row, once. Each candidate is judged by the exact whole-row anchored LS optimum with other group choices fixed. A cheap shortlist makes this a heuristic, not a global support optimizer.

| Decoder tile budget | Seed | Method | WT validation PPL | Existing C4 PPL | New C4 PPL | Offline seconds |
|---|---:|---|---:|---:|---:|---:|
| 87.5% | 0 | score_ls | 29.97823 | 24.48228 | 28.26955 | 18.01 |
| 87.5% | 0 | select_ls | 29.81725 | 24.38843 | 28.16759 | 316.66 |
| 87.5% | 1 | score_ls | 29.98910 | 24.63873 | 28.48537 | 19.13 |
| 87.5% | 1 | select_ls | 29.86780 | 24.51371 | 28.34335 | 343.37 |
| 75.0% | 0 | score_ls | 35.65284 | 27.00228 | 31.13424 | 34.33 |
| 75.0% | 0 | select_ls | 35.05902 | 26.66921 | 30.73113 | 708.44 |
| 75.0% | 1 | score_ls | 35.69482 | 27.10539 | 31.29123 | 36.19 |
| 75.0% | 1 | select_ls | 35.38543 | 26.74668 | 30.88623 | 836.06 |

| Budget | New C4 PPL ratio | Paired 97.5% interval | Seed ratios | Prespecified positive criterion |
|---|---:|---|---|---|
| 87.5% | 0.995704 | [0.994065, 0.996900] | 0.996394, 0.995015 | True |
| 75.0% | 0.987055 | [0.985296, 0.988659] | 0.987052, 0.987057 | True |

Ratios below 1 favor LS-aware selection. Two prespecified budgets use Bonferroni-adjusted intervals; bootstrap samples are paired documents, not repeated seed outcomes treated as independent documents.

![Paired quality and offline cost](figures/ls_selection/comparison.png)

## Numerical and deployment audit

Independent augmented rectangular LS tests verified the swap loss and inverse update. A tiny exhaustive oracle checks a correlated-feature example where the original higher-magnitude survivor is inferior after compensation. Final real-model coefficients use the unchanged exact fixed-support LS solver.

- Budget 87.5%: calibration reconstruction ratios by seed [0.9717476043784254, 0.9708793010857384]; changed pair choices across both seeds 824,589; numerical row rollbacks 0; peak allocation 2409.8 MiB. Both methods use 4536 decoder linear tiles / 6894 including the unchanged head.
- Budget 75.0%: calibration reconstruction ratios by seed [0.9266339662783076, 0.9282478254964298]; changed pair choices across both seeds 2,340,472; numerical row rollbacks 0; peak allocation 2410.3 MiB. Both methods use 3888 decoder linear tiles / 6246 including the unchanged head.

## Interpretation and limits

A positive result supports compensation-aware survivor selection within this CC representation, with additional offline computation and unchanged static representation cost. Compression timings begin from the cached calibration moments and RIA pairs; their common original preparation cost is excluded. No physical runtime or switching-power improvement is measured. It does not establish a new algorithm: constrained LS, inverse-Hessian pruning, and coordinate exchange are established ideas. A dedicated comparison with group-constrained OBS/SparseGPT-style selection is needed before claiming a method contribution.

This experiment compares two CC pipelines; it does not establish superiority over fair channel pruning or SliceGPT, a +10% dense-model quality gate, real hardware acceleration, or applicability to other model families. New documents exclude known calibration, recovery and prior evaluation IDs/full-text hashes, not semantic near duplicates or pretraining data. Both calibration seeds were previously used elsewhere; inference is conditional on these fixed pipelines.

[Protocol](LS_SELECTION_PROTOCOL.md) | [Mathematical note and prior-art boundary](LS_SELECTION_METHOD_NOTE.md) | [Frozen launch](ls_selection_launch.json) | [Raw records](results/ls_selection.jsonl) | [Statistics](results/ls_selection_summary.json) | [Search implementation](../ccpack/ls_selection.py)

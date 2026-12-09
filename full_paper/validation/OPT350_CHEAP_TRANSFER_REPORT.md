# OPT-350M: no-gradient OBS survivor transfer

All three declared development seeds completed and passed provenance/endpoint audit. The allocations, group split decisions, damping and exact LS rule are fixed; the surviving member of each combined pair uses inverse-Hessian saliency. This is a transfer of established methods, not a new pruning algorithm.

| Seed | WT PPL | C4 PPL | WT/original CC | C4/original CC | Both within dense +10% |
|---:|---:|---:|---:|---:|---|
| 0 | 24.17062 | 20.95679 | 0.977648 | 0.988343 | True |
| 1 | 24.14797 | 20.97190 | 0.967505 | 0.984584 | True |
| 2 | 24.48549 | 20.97981 | 0.957845 | 0.984029 | True |

The all-three-seed development quality gate is **True**. This uses the old development seeds and text. A pass requires stronger structural controls, exact updated workload costs and a separately frozen independent confirmation before a main-result claim. The OPT-350M normalization and embedding projections differ from OPT-125M, so a transfer difference is not caused by model size alone.

[Frozen protocol](OPT350_CHEAP_SELECTION_TRANSFER_PROTOCOL.md) | [Launch](opt350_cheap_transfer_launch.json) | [Raw results](results/opt350_cheap_transfer.jsonl) | [Audit](results/opt350_cheap_transfer_summary.json)

# OPT-350M: complete support-selection and stronger structural comparison

All three development seeds were required at every declared point. The fixed batch-OBS finalist is the primary CC recipe; diagonal OBS is an ablation. All endpoint hashes, masks/solver audit fields, evaluation identities, NLL reductions and structural shapes were checked. These are old development seeds and text, not independent confirmation.

| Method | Retention | Seed | WT PPL | C4 PPL | Both within dense +10% |
|---|---:|---:|---:|---:|---|
| diagonal_obs_ls | 0.875 | 0 | 24.17062 | 20.95679 | True |
| diagonal_obs_ls | 0.875 | 1 | 24.14797 | 20.97190 | True |
| diagonal_obs_ls | 0.875 | 2 | 24.48549 | 20.97981 | True |
| obs_parallel | 0.875 | 0 | 24.16633 | 20.92193 | True |
| obs_parallel | 0.875 | 1 | 24.04385 | 20.94255 | True |
| obs_parallel | 0.875 | 2 | 24.42770 | 20.94291 | True |
| heads_ffn | 0.9 | 0 | 23.73028 | 20.32441 | True |
| heads_ffn | 0.9 | 1 | 23.41930 | 20.44671 | True |
| heads_ffn | 0.9 | 2 | 24.08864 | 20.38290 | True |
| heads_ffn | 0.925 | 0 | 23.04393 | 20.06280 | True |
| heads_ffn | 0.925 | 1 | 22.91452 | 20.09089 | True |
| heads_ffn | 0.925 | 2 | 23.44600 | 20.08135 | True |
| heads_ffn | 0.935 | 0 | 22.97092 | 19.97337 | True |
| heads_ffn | 0.935 | 1 | 22.80014 | 19.97537 | True |
| heads_ffn | 0.935 | 2 | 23.34056 | 19.96787 | True |
| heads_ffn | 0.95 | 0 | 23.04557 | 19.85465 | True |
| heads_ffn | 0.95 | 1 | 22.50765 | 19.86752 | True |
| heads_ffn | 0.95 | 2 | 23.03945 | 19.85916 | True |

A method/retention point is eligible only if all three seeds pass both limits. No seed-specific best-method selection is allowed. A structural allocation proxy cannot establish held-out quality. Runtime includes concurrent CPU research work and is not a controlled implementation-speed benchmark.

The primary batch-OBS development quality gate is **True**. Actual execution costs and the strongest eligible structural point are still required; nominal retention alone does not establish a hardware benefit.

[Full audit](results/opt350_extended_quality_summary.json) | [Batch extension and history correction](OPT350_BATCH_SELECTION_EXTENSION.md) | [Stronger baseline protocol](OPT350_HEAD_FFN_PROTOCOL.md)

# Full PIQA screen: existing OPT-1.3B replication endpoints

All 1,838 official validation items, zero-shot lm-eval 0.4.4 task, FP16,
first prespecified replication seed 23. No further fitting or recovery.
Primary metric is raw multiple-choice accuracy; character-normalized accuracy
is secondary. Both metrics and all declared models are retained.

| Method | Correct / 1,838 | Primary accuracy | Secondary normalized accuracy |
|---|---:|---:|---:|
| dense | 1317 | 71.654% | 72.524% |
| nm_ria_lsa_ls | 1317 | 71.654% | 71.980% |
| channel_obs_w8_ls | 1318 | 71.708% | 71.273% |
| channel_obs_w16_ls | 1326 | 72.144% | 71.872% |

## Paired item comparisons

Positive differences favor CC. These 50,000-draw paired item-bootstrap
intervals are descriptive and unadjusted; they do not describe calibration-seed
variation. An interval crossing zero does not establish superiority or equivalence.

| CC versus | Metric | Difference (percentage points) | Descriptive 95% interval | CC-only / reference-only correct |
|---|---|---:|---:|---:|
| dense | acc | +0.000 | [-0.598, +0.598] | 17 / 17 |
| dense | acc_norm | -0.544 | [-1.143, +0.054] | 11 / 21 |
| channel_obs_w8_ls | acc | -0.054 | [-0.979, +0.816] | 35 / 36 |
| channel_obs_w8_ls | acc_norm | +0.707 | [-0.163, +1.632] | 42 / 29 |
| channel_obs_w16_ls | acc | -0.490 | [-1.306, +0.326] | 24 / 33 |
| channel_obs_w16_ls | acc_norm | +0.109 | [-0.707, +0.925] | 31 / 29 |

## Scope and audit

- Every item ID, document, prompt, target and recorded input hash is paired.
  Correctness and aggregates are recomputed from the saved likelihoods.
- Seed 23 was selected before task execution as the first replication seed.
  The public PIQA task was used in earlier project stages; this is a downstream
  screen, not a new held-out task confirmation or a post-hoc pass/fail gate.
- CC retains 75% of FC2. Channel controls retain 87.5% and 93.75% and receive
  coupled producer savings in work accounting. All other parameters are dense.
- A separate virtual environment preserves the running compression environment.
  Recorded exact endpoint file/tensor hashes are checked before loading.
- The harness cannot infer a Hub model ID/revision from an in-memory model
  object and emits metadata warnings. The enclosing record pins the actual
  loaded checkpoint/revision; all declared evaluations completed.
- Shared GPU, dense reference kernels. Wall times are not speed benchmarks.
  Neither a new compression algorithm nor a whole-system win follows here.

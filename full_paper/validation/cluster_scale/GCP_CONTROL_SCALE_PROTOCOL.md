# Established-control size characterization (2026-11-21)

This is a separately declared exploratory study after reviewing the completed
small-model grouping screen. It is not an amendment to that screen's failed
candidate-promotion gate. No OBS-based candidate advances. All eight small
endpoints and their negative candidate comparisons remain reported.

The motivation is the user's requested within-family size trend. The established
Wanda/RIA permutation controls retained quality within 3% PPL on both small
models and both datasets. This is enough to characterize their scaling, not to
claim algorithm novelty or that larger models necessarily improve.

## Frozen matrix and reuse

- Reuse the **completed** OPT-125M and Qwen2.5-0.5B records from
  `cc-grouping-20261121a`; require unchanged scientific source hashes and
  less than 10% PPL increase for both controls on both datasets.
- Run `nm_wanda_lsa_ls` and `nm_ria_lsa_ls` on catalog models **1 and 5**:
  OPT-1.3B and Qwen2.5-1.5B. Four new full endpoints, eight compressed PPL
  measurements, with one shared dense reference per model.
- The two strategies are chosen together, without selecting a per-family
  winner or changing parameters after seeing medium-model outcomes.
- Keep seed 11, 128 x 2048 calibration, complete WikiText validation, the same
  64 disjoint C4 development documents, uniform 3:4 FFN output support, the
  same singleton OBS mask rule and one LS fit. Other weights remain dense.
- No medium smokes: both model-family paths already passed runtime smokes
  and full small-model evaluation; repeating large LS solves would waste the
  budget. Failure, timeout and OOM remain explicit incomplete outcomes.
- No duplicated Harvard endpoints: its methods have different IDs and
  grouping constructors. Join that campaign's channel and packing controls
  when their evidence is available; do not claim a win against missing results.

## Interpretation and stop rule

Report all within-family changes in dense-relative NLL and PPL for each method,
on each dataset. Raw PPL across OPT and Qwen is not a size trend. Lower relative
loss in the larger member is supportive development evidence, not a controlled
causal claim about parameter count (training and architectural details vary).
Two sizes and one seed are insufficient to establish a scaling law.

This finite run ends after the two medium models or a failure/time limit.
There is no automatic extension to 3B/7B, no change to the earlier candidate
gate, and no independent-confirmation or new-method claim. Preserve every
result. Follow-up requires reviewing the complete trend and hardware costs.

## Resource contract

Reuse the stopped `research-a100` VM or its verified disk snapshot, persistent
environment, data and model cache; only one running GPU. The first 80 GB restart
attempt in zone a and an 80 GB snapshot-restored create in zone c both failed
with stockout before executing research. The project also has an existing
on-demand A100 40 GB quota. That variant is an allowed resource fallback for
these medium models (minimum 35 GiB visible memory), with actual GPU identity
recorded in every result. No Spot or additional GPU is authorized by this
protocol. Scientific source files, precision, data and analysis are unchanged.
A fresh immutable source release and run ID keep the
campaigns separate. Limit this restart to **two hours** at the Compute Engine
level, with ten minutes reserved for backup/shutdown and earlier poweroff at
completion/error. The first run used about 18 minutes, so combined maximum
compute time remains below the original four-hour envelope. At the user's
approximate $5/hour, the added compute ceiling is about $10, not a verified bill
or a claim of credit eligibility. Boot disk and GCS are retained.

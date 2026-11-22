# Second-worker size characterization (2026-11-21)

The user increased the available GPU resources to two during the medium-model
run. This separately declared extension is frozen before observing any complete
medium-model compressed evaluation. It adds a third size in each family;
it neither promotes the failed OBS candidates nor selects a favorable medium
model or method after its result. Both established controls passed the original
small-model quality gate on both development datasets (less than 3% PPL loss).

## Independent work allocation

| Worker | Run | Model indices | Models |
|---|---|---|---|
| Existing A100 40 GB | `cc-grouping-20261121c` | 1, 5 | OPT-1.3B, Qwen2.5-1.5B |
| Additional A100 80 GB | `cc-grouping-20261121d` | 2, 6 | OPT-2.7B, Qwen2.5-3B |

The second worker runs only `nm_wanda_lsa_ls` and `nm_ria_lsa_ls`: four new
compressed endpoints and eight PPL measurements. It reuses the completed
small parents from `cc-grouping-20261121a`. Scientific Python files, model
revisions, data, seed 11, 128 x 2048 calibration, one LS fit, uniform 3:4 FFN
output support, full WikiText validation and 64 C4 development documents are
unchanged. Parent source hashes must match exactly. Only the orchestration mode
and documentation change. Neither medium run is repeated. Harvard methods are
also excluded, as in the earlier protocols.

## Analysis fixed before the new outcomes

For each method and dataset, report every size's dense-relative NLL and PPL
change and paired descriptive bootstrap intervals. Compare within OPT and
within Qwen separately. The prespecified trend question is whether compression
loss decreases with model size, including whether it is monotone across all
three sizes. Report nonmonotone or worsening curves without choosing a favorable
subset. Negative dense-relative loss is also retained, without assuming that it
proves a generalization benefit. Absolute PPL across families is not comparable.

This is exploratory evidence with one calibration seed and development data;
architectural and pretraining differences confound a causal parameter-count
claim. A favorable curve alone establishes neither novelty nor a hardware win.
The model runner uses dense kernels. Static saved MACs must include unchanged
producers, attention projections and vocabulary head, and must not be presented
as measured GPU speedup. Failed OBS-based candidates remain negative results.

## Resource and stop rules

At most two GPUs for this research run concurrently. The new worker uses an
on-demand A100 80 GB, first attempting reuse of the stopped original VM and
environment; if needed, restore its verified persistent-disk snapshot in an
eligible zone. No Spot, automatic retry loop, or 7B extension. An allocation
stockout does not mean an experiment ran.

The second worker has a **three-hour Compute Engine hard STOP**, no automatic
restart, final backup plus early guest shutdown on completion/error, and a
ten-minute application reserve. At the user's approximate $5/hour, its compute
ceiling is about $15, excluding retained storage; actual prices and credit
eligibility are unverified. The existing worker retains its separate two-hour
cap. All checkpoints stay on persistent disk and are copied to the dedicated
private GCS bucket. Preserve failures, timeouts and OOMs as incomplete records.

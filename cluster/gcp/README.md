# Bounded GCP A100 experiments

Project: `fcsn-report`. First campaign: `cc-grouping-20261121a`.
See the frozen [scientific protocol](../../validation/cluster_scale/GCP_GROUPING_PROTOCOL.md).
Harvard's submitted four-method scale campaign remains separate.

## November 22 collision-coding study

The [sequential five-method study](../../validation/results/gcp_collision_20261122a/REPORT.md)
completed on OPT-125M (A100 40 GB) and OPT-1.3B (A100 80 GB), with 90-minute
and three-hour hard STOP limits respectively. Actual instance intervals were
about 4 minutes 52 seconds and 51 minutes 27 seconds, including bootstrap and
backup rather than inference-only timing. Both instances are now stopped;
the [final large-worker backup](../../validation/results/gcp_collision_20261122a/backup-status.json)
exited zero. The private GCS bucket retains all 1,080 expected endpoint objects.
Presence and raw-JSON transport checks passed; endpoint payload hashes were
not independently verified by downloading the 29.7 GB endpoint collection.

The original SparseGPT moment normalization is a preserved protocol variant.
Use the [author-add_batch correction](../../validation/cluster_scale/GCP_COLLISION_SPARSEGPT_ERRATUM.md)
and its raw results for headline comparisons. The auxiliary corrected baselines
reused the running 80 GB GPU and finished in 488 seconds; this shared runtime
is not a method-speed comparison. Dense and candidate evaluations were not rerun.
The frozen original runner remains reproducible as that original experiment.

Full coding reaches the +10% PPL target on both development corpora at 1.3B;
the budgeted variant does not. Local conditional and shared-polarity algorithm
screens fail their frozen gates. No larger-model campaign or ongoing cloud
training is implied by these completed results. Hardware frontend work uses
local CPU tools, with its separate completion and scope recorded in the report.

The first campaign completed eight full endpoints and sixteen compressed PPL
evaluations, then stopped automatically after about 18 minutes. See the
[complete evidence report](../../validation/results/gcp_grouping_20261121a/REPORT.md).
Neither new candidate passed its promotion gate. The separately declared
[established-control size study](../../validation/cluster_scale/GCP_CONTROL_SCALE_PROTOCOL.md)
(`cc-grouping-20261121b`, with `cc-grouping-20261121c` for the 40 GB fallback)
reuses those small results and measures only the two
established controls on OPT-1.3B and Qwen2.5-1.5B, with a two-hour restart limit.
Both 80 GB allocation attempts for the follow-up encountered stockout before
executing research. A stopped-disk snapshot preserves the original environment.
An existing on-demand A100 40 GB quota provides a lower-memory fallback;
scientific settings remain unchanged and the actual GPU is recorded.

After the user authorized two GPUs, the separate
[second-worker protocol](../../validation/cluster_scale/GCP_LARGER_SCALE_PROTOCOL.md)
assigns OPT-2.7B and Qwen2.5-3B to `cc-grouping-20261121d` (`controls-larger`),
with a three-hour hard cap. This avoids repeating the existing worker's 1.3B/
1.5B jobs and adds both established controls without selecting a winner. An
allocation request is not evidence that the second worker is running.

Initial second-worker allocations returned `ZONE_RESOURCE_POOL_EXHAUSTED`.
Subsequent bounded requests obtained an A100 80 GB in `us-central1-c` and an
A100 40 GB in `us-central1-f`. CUDA probes verified both physical GPUs; two
approved 80 GB quotas did not imply two available 80 GB devices. There is no
allocation retry scheduler.

## Continuations inspected on 2026-11-21

- Campaign c completed both OPT-1.3B controls. Its Qwen-1.5B FP16 dense
  evaluation was non-finite before compression. The overall campaign is
  incomplete; that numerical failure is not a pruning result.
- The [precision continuation](../../validation/cluster_scale/GCP_PRECISION_CONTINUATION.md)
  found non-finite FP16 output first at the dense Qwen layer-0 attention output
  projection. A short BF16 runtime probe passed. Campaign e uses BF16 for the
  entire Qwen 0.5B/1.5B/3B series; it does not splice the old FP16 small-model
  result into that curve. Its worker is `research-a100-qwen`, A100 40 GB,
  with hard STOP `2026-11-21T21:45:32Z`. All six Qwen endpoints completed;
  the bootstrap exited zero and requested poweroff at `2026-11-21T20:16:38Z`.
  The complete within-Qwen curves decrease in observed compression penalty
  for both controls and both datasets. They remain one-seed descriptive results.
  All 176 expected Qwen endpoint objects are present in GCS; the local inventory
  records expected content hashes but is not a full-payload re-download audit.
- Campaign f uses the original immutable FP16 scientific sources and runs only
  OPT-2.7B. Both controls completed, and `research-a100-opt` powered off at
  approximately `2026-11-21T19:32Z`, before its `20:44:55Z` hard STOP.
  Source/data identities join it to a/c. Neither
  continuation promotes the failed OBS grouping candidates.
- The [matched-work study](../../validation/results/gcp_matched_20261121g/REPORT.md)
  credits coupled FC1 and FC2 compaction to a channel control retaining 87.5%,
  versus CC retaining 75% of FC2. All three channel endpoints completed on the
  already allocated 80 GB worker; no additional VM was created.
- The [discrete quality frontier](../../validation/results/gcp_frontier_20261121h/REPORT.md)
  adds 93.75% and 96.875% channel retention, with all four frozen quality limits.
  Campaign h completed 125M/1.3B and stopped on a backup error. Campaign j
  resumes only its unstarted 2.7B endpoint under the
  [execution continuation](../../validation/cluster_scale/GCP_FRONTIER_EXECUTION_CONTINUATION.md).
  Campaign j completed that endpoint and its final backup successfully.
- The [two-seed replication protocol](../../validation/cluster_scale/GCP_REPLICATION_PROTOCOL.md)
  freezes RIA-style CC versus 7/8 and 15/16 channel controls on OPT-1.3B,
  calibration seeds 23/37, and 64 new official-C4 validation documents. Campaign
  k shares the already running 40 GB worker, with a 75-minute auxiliary cap;
  it does not allocate another machine or extend that worker's hard STOP.
  Both seeds completed and the [replayed replication gate](../../validation/results/gcp_replication_20261121k/REPORT.md)
  passed. Research and final-backup exit codes were zero, finishing around
  `2026-11-21T19:53Z`. The secondary wider channel control is retained even when
  its quality differs between seeds.
- A bit-exact encoding audit of both completed Qwen-1.5B controls passed all
  56 layers. Two-bit selector bytes and packed weights reconstruct the actual
  BF16 endpoints and masks exactly. This validates the static format, not a
  full-array schedule or hardware speedup.
- Campaign m evaluated the first fixed replication seed on all 1,838 PIQA
  validation items, using the pinned zero-shot lm-eval 0.4.4 task. All four
  endpoints and the final backup completed, with the parent Python environment
  unchanged. The [response-level replay](../../validation/results/gcp_downstream_20261121m/REPORT.md)
  reproduces every likelihood-derived score. Dense and CC both answer 1,317
  items correctly; paired intervals do not establish superiority over either
  channel control. The normalized metric remains secondary.
- The separate local [frontend measurements](../../validation/results/chain_frontend_20261121/REPORT.md)
  completed all six RTL, mapped-netlist and physical-netlist checks. Two-bit
  deletion indexing saves 2.0-2.3% frontend cell area versus three stored flags,
  and still costs approximately 27% more than direct broadcast. Its
  [conditional break-even analysis](../../validation/results/chain_frontend_20261121/BREAK_EVEN.md)
  makes whole-array assumptions explicit; it does not measure system speedup.

The reports identify which full endpoints have actually completed. Raw failed
attempts remain available; live work is not reported as a completed result.
After these continuations, Compute Engine reported all four research VM
instances `TERMINATED`; persistent boot disks and GCS evidence are retained.
The [scale report](../../validation/results/gcp_scale_20261121/REPORT.md) keeps
within-family source, token and precision checks and subtracts each checkpoint's
dense loss. The scale curves use one development calibration seed; campaign k
separately checks two fixed seeds on new C4 documents. Reference
kernels are dense; no GPU acceleration or publication-ready novelty is claimed.
Auxiliary jobs share a GPU, so their runtimes are not performance benchmarks.

Use [summarize_scale.py](./summarize_scale.py) with `--records <completed JSONs>
--output <report directory>` to replay the combined size evidence locally.
It verifies source/data identities, paired window losses and stored PPL; it
subtracts each model's dense NLL before comparing sizes. Missing sizes remain
explicit, and a three-size monotonicity result is not declared from a partial
curve. The analyzer does not alter or rerun any experiment.

For exact scientific-source reconstruction, use the
[frozen release index](../../validation/source_snapshots/gcp_releases_20261121.json)
and its content-addressed source archives. The small archives preserve f's
original FP16 source and e's BF16-capable source, including historical metadata;
do not silently substitute the current checkout. Training texts and model
weights are not in these code archives. Their pinned URLs, revisions, sampling
rules and hashes remain in preparation code and data/experiment manifests.

The [matched-work analyzer](./summarize_matched_work.py) pairs `--cc` and
`--channel` records; the [frontier analyzer](./summarize_quality_frontier.py)
also takes the corresponding `--frontier` records. Use h's 125M/1.3B records
and j's completed 2.7B record. They verify raw window losses, moments and
scientific identities before producing reports. The
[replication analyzer](./summarize_replication.py) requires both seed 23 and
seed 37 and recomputes the frozen gate from raw losses; it rejects an incomplete
or substituted seed. These CPU-only replays are not clean-machine GPU repeats.
Use [summarize_downstream.py](./summarize_downstream.py) with `--input
validation/results/gcp_downstream_20261121m/piqa --output
validation/results/gcp_downstream_20261121m` to audit the full PIQA likelihoods,
item identities, accuracy counts and descriptive paired intervals.

The initial VM is one on-demand `a2-ultragpu-1g`, never Spot, with 200 GB
persistent boot disk, `TERMINATE` maintenance policy, no automatic restart,
`--max-run-duration=4h --instance-termination-action=STOP` and
`--discard-local-ssds-at-termination-timestamp=true`. A2 Ultra includes local SSDs;
research data must stay under `/opt/cc-research` on the persistent boot disk.
Completion and failures also request guest poweroff. Restarting the same run
refuses execution; a new campaign ID requires a deliberate new deployment.

Use a dedicated research GCS bucket with uniform access and public access
prevention. A dedicated service account receives `roles/storage.objectUser`
on this bucket only. Never use the unrelated Cloud Build bucket or application
service accounts. Always specify `--project=fcsn-report` because the developer's
default gcloud project can differ.

## Release and startup

Run `package.py --output <new-directory>` before creating the VM. This records
the exact source snapshot and prepared-data hashes. Upload the two archives to
`gs://<research-bucket>/inputs/<run-id>/`. Configure VM metadata:

- `cc-run-id`: immutable run ID;
- `cc-bucket`: `gs://<research-bucket>`;
- `cc-source-sha256` and `cc-data-sha256`: hashes from `release.json`;
- `cc-mode`: `grouping`, `controls-scale`, `controls-larger`,
  `controls-opt-larger`, or `qwen-bf16`;
- `cc-runtime-limit-seconds`: same bound as the independent VM runtime limit;
- `cc-min-gpu-gib`: `75` for the 80 GB VM or `35` for the declared 40 GB fallback;
- `cc-parent-run-id`: `none` for a fresh environment, or the immutable parent
  run ID for environment/cache reuse and small-model evidence verification;
- `install-nvidia-driver=True` for the live-discovered Deep Learning image;
- `startup-script`: contents of [startup.sh](./startup.sh).

Startup validates archives, installs the pinned Python 3.10 environment, checks
for an actual A100 above the declared 75/35 GiB threshold, runs mathematical/protocol tests, then
executes [run_campaign.py](./run_campaign.py). Sources, models and data are pinned.
No credentials are packaged. GPU setup time counts against the four-hour limit.

Logs, paired evaluation records, endpoint weights/masks and gates go to
`/opt/cc-research/<run-id>/output` and are synchronized every minute to
`gs://<research-bucket>/runs/<run-id>/output`. Each output directory is unique;
failed/incomplete results remain visible and never trigger scale-up.

## Checking and stopping

Use `gcloud compute instances describe research-a100 --zone=<actual-zone>
--project=fcsn-report` to inspect status and the automatic termination time.
Use `gcloud compute instances get-serial-port-output` for startup problems,
or read `bootstrap.log`, per-stage logs, `campaign.json` and `promotion.json`
from the research bucket. The actual zone and immutable release hashes should
be saved in the local deployment record; never infer a VM exists from a create
command that failed or timed out.

Stop early with `gcloud compute instances stop research-a100 --zone=<actual-zone>
--project=fcsn-report`. Stopping preserves the boot disk. Do not delete the VM,
disk, bucket or outputs just to clean up a failed research result. Idle stopped
disks and GCS still incur storage charges. The approximate first-run compute
ceiling is $20 at the user's $5/hour estimate, not a verified billing quote or
confirmation that credits cover these SKUs.

Official references: [VM runtime limits](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime)
and [A2 creation/local SSD behavior](https://docs.cloud.google.com/ai-hypercomputer/docs/create/create-vm-a2).

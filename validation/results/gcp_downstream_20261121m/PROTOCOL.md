# Fixed PIQA downstream screen after PPL replication

Declared 2026-11-21 before new downstream outcomes. Evaluate full PIQA validation,
1838 documents, zero demonstrations, using unchanged official lm-eval 0.4.4
task prompts, choice processing and metrics. Primary metric: `acc,none`.
Report `acc_norm,none` as secondary. Preserve per-item responses and correctness.

Checkpoint: the pinned OPT-1.3B, FP16 eager forward. Compare dense and all three
completed seed-23 replication endpoints: RIA-style CC, 7/8 channel and 15/16
channel. Seed 23 is the first/smallest declared replication seed, not a seed
selected for its downstream score. No new compression or recovery is performed.
This is a one-seed downstream screen; do not claim two-seed task confirmation.

Use the already pinned PIQA document snapshot and verify the original evaluation
document hash. Locally exported train/validation/test records replace only the
dataset locator; the upstream YAML must match byte for byte before overriding
that locator. Train/test records support the task loader; only validation is
scored and num_fewshot remains zero. No task subsampling, prompt changes or
post-outcome baseline selection. Report paired correctness-difference intervals.
This public task was used in earlier project phases and is not an unseen test.
No new pass/fail or publication gate is introduced by this exploratory screen.

Use a separate task virtual environment on the already allocated 40 GB worker.
Reuse the existing torch installation read-only; pin the previously used task
framework/Transformer stack separately. Verify that the compression environment's
package inventory is unchanged before/after installation. Record both effective
task versions and source/data hashes. Do not mutate running campaign sources.

Cap the auxiliary job at 35 minutes including setup, retain the VM's existing
hard STOP, and allocate no additional machine. The parent can stop the machine
earlier; preserve any partial attempt. Shared-GPU runtimes are not benchmarks.

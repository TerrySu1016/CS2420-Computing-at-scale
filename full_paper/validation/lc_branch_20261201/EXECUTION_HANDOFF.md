# Execution-only second-GPU handoff

The small-model worker finishes its 25 configurations before the larger
worker's nine OPT-1.3B configurations. Reuse its A100 80GB for the three
seed-2 1.3B jobs once the small queue is complete and backed up. The other
worker completes seed 0 and seed 1 normally. Its seed-2 launchers wait for
the explicitly delegated results and import them only after configuration,
upstream commit and encoded payload SHA256 checks. Per-job source snapshots
and import receipts distinguish this scheduling amendment from the original
execution code. No active scientific fit is interrupted or duplicated.

The second card already holds the byte-verified seed-2 moments from the prior
study. Copy only writable metadata and share those tensors. Keep the same
checkpoint, calibration, pair partition, sensitivity, budget, FP64 solver,
FP16 execution, batch_rows=4 and evaluation windows. The imported fit's
original record is preserved byte-for-byte. Neither held-out performance nor
the order of favorable outcomes determines which jobs are moved.

The reused VM has a bounded follow-up queue and stops after final backup.
This is a finite continuation on the same two authorized GPUs, not a
recurring automation or an increase in concurrent GPU count.

The local collector also reads completed seed-2 records directly after their
payload-first GCS upload. It verifies all archived source hashes and copies
the unchanged records into the aggregate result directory, with collection
receipts. This keeps the report current while the master GPU finishes its
own jobs. Its later import must match those bytes exactly; no fit is repeated.

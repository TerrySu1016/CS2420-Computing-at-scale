# One fixed recovery-composition test

The ten no-gradient follow-ups did not meet their promotion rule. A distinct
remaining question is whether the previously confirmed cheap OBS-parallel
support improves the earlier fixed-recovery result. This is a combination of
existing components, not a new recovery algorithm or another LS parameter scan.

Run exactly the OPT-125M seed-0 `obs_parallel` 75%-decoder-tile parent through
the existing Direction C one-pass recovery protocol: the same 1,048,576 input
tokens / 1,046,528 targets, 256 optimizer updates, data order, dropout seed,
AdamW settings, gradient masks, clipping, mixed precision and FP16 endpoint.
Only retained decoder linear weights are trainable; biases, normalization,
embeddings and head remain frozen. No trajectory refit is applied first.

Preserve the existing parent, the original recovered CC recipe, and both
stronger area-budget channel baselines as explicit historical controls. Reuse
their full WT/C4 development evaluations only after checking data and training
hashes and the identical recovery-loop source. Both channel controls use 6366
static-linear tiles, compared with CC's 6246 times the conditional macro area
ratio 1.02105924, approximately 6377.54. Data/update matching does not match
training FLOPs. No old confirmation set is consulted for this test.

## Gates before the new endpoint

For practical promotion, the new endpoint must improve both datasets over
the original recovered CC recipe, with at least 2% geometric-mean PPL gain;
beat both stronger channel controls on both datasets; and pass the unchanged
+10% dense gate on both datasets. A smaller improvement is retained as a
development finding but does not justify a larger training campaign here.

If it qualifies, require another calibration/training pipeline, second model,
strong equally recovered baselines and new disjoint confirmation before a
paper claim. If it fails, stop this fixed 1M composition; do not silently add
more updates, a repeated corpus, or a selected intermediate checkpoint.

Initial and fixed final states are evaluated. All previous recovery artifacts
remain unchanged. Save the new endpoint separately and verify frozen parameters,
zero masked coefficients, exact successful-update count and source provenance.
The local 6 GB GPU is sufficient based on the earlier approximately four-minute,
2.1 GiB recovery runs. No rental or external spending is authorized or needed.

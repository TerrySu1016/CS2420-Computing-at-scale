# Imported team LC: frozen supplemental protocol

The source is branch `lc-column-combining`, commit
`ab9e53acb92c9a2ee0cc478dafa9692283e51853`. Its 15 added files are archived
byte-for-byte under `upstream/` and imported without changing their mathematics.
This is a separate experiment from the earlier inverse-metric LC reference.

The team implementation selects four directions using diagonal activation
energy. It searches 41 logarithmic k values in [0.1,10], with physical
c = k sqrt(Haa/Hbb), and fits joint anchored constraints in FP64. The previous
reference searches physical c in [0.25,4] with an inverse-metric proxy and FP32
fits. Neither method is to be relabeled as the other.

Keep the previous pinned checkpoints, C4 calibration seeds 0/1/2 (128 x 2048),
RIA partitions, partial-pair subsets, sensitivity allocation, 128-square tile
accounting, WikiText-2 validation and document-disjoint C4 development holdout.
Reuse exact moments; verify hashes. The held-out corpora are reused development
data, not an independent confirmation set. No retraining or gradient updates.

## Matrix

* OPT-125M and OPT-350M: 75% and 87.5% tile retention, three calibration seeds.
* Both small models: additional seed-0 curve points 95%,90%,85%,80%.
* OPT-125M seed 0 at 75%: grids 11/21/41/81; golden-section refinement and
  alternating slope fitting, using the original branch code (default grid41
  is reused). Refinement is a local reference, not a certified global optimum.
* OPT-1.3B: 75%,87.5%,90%, all three seeds, with the same generalized allocation
  and the exact previous dense moments and pair partitions.

Total: 34 newly fitted configurations, each with two complete quality readouts.
All outcomes are retained. Reuse prior CC and inverse-metric LC quality only
where token hashes, checkpoint, moments, partitions and allocation agree.

## Execution and arithmetic

First run the imported `lc_shapes` and `lc_ls` unchanged. Evaluate the resulting
independently rounded FP16 dense effective weights, as the original runner
does. Then encode one FP16 coefficient, two-bit selector and one FP16 scale per
pair and execute `LCLinear` with separate FP16 scale/pre-add rounding. Evaluate
again; this second readout is the deployable-format quality reference. It uses
the exact same fit, not an extra tuning opportunity. No calibration fallback
or new post-quantization refit is introduced. All scales and coefficients must
be finite; a failed representability check is a recorded failure.

Record raw per-window losses, input/source/payload hashes, allocation, actual
search and fit time, solve residual, mixed-direction fraction, and scale range.
Report means across calibration seeds and paired bootstrap differences for
matched evaluations. The quality gate remains <=10% PPL increase on both
corpora. There is no guarantee that more search points improve held-out PPL.

The existing variable-scale LC hardware supports this representation. Reuse
its architecture-level cost only after format compatibility and actual
imported-model payload checks. Do not substitute a new hardware speed number
from GPU timing, or transfer fixed-c=1 hardware savings to learned-c results.

Two already-authorized A100 workers have disjoint queues, finite four-hour
stop limits, periodic backups and shutdown on completion. Preserve the
previous completed paper and dataset; issue an explicitly named supplement.

# Wider structural controls for quality-matched comparison

Declared after the 125M and 1.3B width-8 channel outcomes, before running these
new budgets. Both initial coupled controls exceeded +5% C4 PPL. This motivates
a development frontier, not a post-hoc confirmation threshold.

Keep 15/16 and 31/32 channels in each OPT FFN, with the same global OBS ranking
and anchored LS objective. Reuse existing width-8 results instead of repeating
them. Run both new budgets on 125M,1.3B,2.7B, using seed 11 and unchanged data,
checkpoint, FP16 forward and FP32 algebra. One covariance/inverse is shared by
the two new budgets; dense activations are propagated before exposing weights.

The auxiliary runner imports tokenization, moments and evaluation from the
immutable campaign-f source, records those original hashes plus its own hash,
and leaves f/e/g sources untouched. Its width-8 compatibility is checked against
the old constructor, and all new fits against independent constrained LS.

Report all observed quality/work points. Show +1%,+3%,+5%,+10% dense PPL limits
on BOTH datasets, without selecting one threshold after this sweep. Distinguish
the discrete observed frontier from interpolation, which is not an evaluated
model. Include 128-wide tile rounding: width-32 removal in a small model need
not save a whole execution tile. Credit producer compaction to every channel
control. Static work is not physical latency/area; CC's selector and input
service costs must be added before any net-hardware claim.

Run after campaign g on the same already allocated A100 80 GB. At most 45
minutes including any wait, under the unchanged VM hard STOP. No new machine,
longer allocation, gradient training or repeated completed endpoint. Co-resident
runtimes are not benchmark timings. Save failures and back up every minute.

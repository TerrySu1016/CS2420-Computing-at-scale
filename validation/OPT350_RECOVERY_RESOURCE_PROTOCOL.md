# OPT-350M teacher-recovery resource probe

Declared before the probe. This is a memory/time check, not a quality run.
No evaluation corpus, PPL or downstream task is read.

Test eight updates with a dense OPT-350M teacher and a synthetic 25%-masked
student, using eight 512-token sequences per update, microbatch 1, FP32 decoder
linear parameters, FP16 autocast, forward KL, no dropout and gradient
checkpointing. Preserve masks and frozen non-linear parameters. AdamW uses
the standard PyTorch CPU implementation with optimizer states and master
parameters on CPU; unscaled/clipped gradients and updated weights are copied
between CPU and GPU. This resource adaptation is not an algorithmic novelty.

Dense GPU Adam states alone would require three FP32 optimizer/master copies
plus gradients for the retained decoder linears. The CPU adapter is tested
against standard AdamW, including a missing gradient, changing learning rate
and state restoration. This does not establish identical GPU/CPU roundoff.

The fake mask supplies nonzero recovery gradients while retaining full tensor
shapes and state-allocation cost. It is not a candidate CC model. Use the first
64 windows of the frozen recovery stream; no training output is deployed.
Record objective finiteness, skipped updates, peak CUDA memory and wall time
including host transfer/optimizer work. A later model-quality protocol must
freeze real initializers, calibration, baselines and endpoints separately.

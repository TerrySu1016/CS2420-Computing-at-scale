# All-block-linear OPT-125M stress test

Adaptive development stage, frozen before measuring these all-layer compressed
models. Earlier FC2-only and local results motivated a more demanding scope.

Compress all 72 Transformer block linear maps in OPT-125M to half as many
conceptual packed coefficients/MACs. Embeddings, output vocabulary projection,
normalizations, biases and attention matrix products are unchanged. Use the
same cached seed-0 dense-input calibration moments (128 x 2048), eta .01 and
evaluation tokens as the whole-model FC2 pilot. These are historical development
data, not confirmation. One gradient-free offline compression pass per model.

Fixed methods:

1. Exhaustive best within-eight 2:4 partition plus one exact anchored LS.
2. Pinned SparseGPT 2:4 kernel, blocksize 128 and percdamp .01, supplied the same
   dense-input moments. This is a common-moment protocol adaptation, NOT the
   complete recommended sequential SparseGPT pipeline.
3. The preceding SparseGPT mask followed by exact anchored LS against the
   ORIGINAL dense weights. This stronger control receives extra preparation
   work; reuse its masks rather than rerun the pruning search.
4. Full four-direction pair coding and exact constrained LS, evaluated through
   the explicit rounded-preadd module. Its extra routing/pre-add costs remain.

Reuse dense evaluation and already-created FC2 endpoints only after verifying
their frozen identities. Fit other layers once per method; preserve every
weight/mask/code endpoint and all per-window losses. No recovery training.

For another-model all-linear pilot, the coded candidate must beat the STRONGEST
of these controls on BOTH datasets: at least 30% lower excess NLL over dense,
at least .05 nats absolute mean NLL improvement, and at most +20% PPL above
dense. Report +10% PPL separately. Paired bootstrap is descriptive (16 windows,
10,000 resamples, seed 421); this adaptively selected development study does
not provide independent confirmatory significance.

No equal-area or algorithmic novelty claim follows. The identity dictionary,
shape/gain representation, LUT pre-adds, matching and LS are known components.
The experiment asks whether collision coding is a materially more promising
CC research direction than further tweaking ordinary grouping.

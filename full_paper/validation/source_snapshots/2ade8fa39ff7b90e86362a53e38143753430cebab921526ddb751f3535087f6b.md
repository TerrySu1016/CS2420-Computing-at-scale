# Diverse-data fixed-mask recovery

Declared before any model evaluation in this study, 2026-11-10.

## Question and limits

Does increasing unique recovery documents, rather than repeating the original
one-million-token corpus, make 75% column combining practically usable?
This tests a recovery recipe, not a novel optimizer or a zero-training claim.
The previous four-pass study reused its documents and is not evidence about
four million unique tokens. The current development winner is cheap OBS-parallel
packing followed by one million tokens of masked language-model training.

## Frozen experiment

- OPT-125M, compression calibration seed 0, original RIA groups and cheap
  OBS-parallel initialization; no mask or group changes during training.
- CC uses 3,888 decoder tiles plus 2,358 vocabulary-head tiles. Two graph
  controls use the previous fine-sensitivity and KL-sensitivity allocations,
  each with 4,008 decoder tiles plus the same vocabulary head. Both graph
  controls receive the same initial LS compensation as their previous runs.
- Conditional macro area proxy: CC `(3888 + 2358) * 1.02105924`, graph `6366`.
  This is an area-times-static-linear-work proxy, not measured latency, energy,
  or an implemented complete systolic array. Baselines are within 0.2% on this
  proxy. The old hardware assumptions remain explicit.
- Data prefix: the original 2,048 distinct 512-token C4 recovery windows.
  Append 18,432 windows, one per additional unique document, using RNG seed
  242111. Exclude every known project calibration, development, confirmation,
  and recovery document ID and exact-text hash. No validation/test text is
  used for training. Exact-text disjointness is not a near-duplicate guarantee.
- Reserve 256 new 2,048-token C4 confirmation documents first, seed 242112.
  They cannot be evaluated until a recipe is frozen after development.
- Fixed nested endpoints: 1,048,576, 4,194,304, and 10,485,760 input tokens;
  respectively 256, 1,024, and 2,560 optimizer updates. There are no repeated
  training documents inside the ten-million-token trajectory.
- All retained decoder linear weights are trainable; biases, normalization,
  embeddings, and vocabulary head are frozen. Graph channel shapes and CC
  selection masks stay fixed. AdamW, LR 1e-5, 16-update warmup, weight decay 0,
  clip norm 1, FP32 trainable parameters, FP16 autocast and deployment.
- Microbatch 4, accumulation 2, sequence length 512, training RNG seed 242065.
  This batching differs from historical microbatch-1 runs. Therefore all fair
  comparisons in this study are rerun; the old outcomes are contextual only.
  No automatic microbatch fallback is allowed after quality is observed.
- Evaluate the same existing WikiText-2 validation and C4 development windows
  at the three fixed endpoints. Preserve every result. Evaluation must restore
  FP32 weights and training RNG exactly before continuing the trajectory.
- Store compact decoder-weight endpoints. Sources, data, initializers, masks,
  frozen parameters and endpoint bytes are hashed. Zero skipped optimizer
  updates is required. Runtime failures are retained, not silently excluded.

## Execution and decisions

Run CC through 10M and both graph controls through the same 10M, regardless of
intermediate quality. Pick the earliest fixed budget at which CC is within
+10% of dense on both development datasets and beats BOTH controls on both
datasets. Require at least 2% geometric-mean PPL improvement over the stronger
control (the smaller geometric-mean PPL of the two), at that identical budget.
This is a development gate; it cannot establish statistical confirmation.
If none passes, report this specific recipe as unsuccessful and do not extend
the same learning-rate/data trajectory indefinitely.

## Standard for a paper main result

A development gate alone is insufficient. Promotion additionally requires:

1. A frozen recipe independently replicated with at least three compression /
   training seeds. Report seeds separately; document bootstrap uncertainty is
   not a substitute for independent pipeline replication.
2. The selected comparison on the reserved documents, with paired document
   NLL differences, PPL ratios and multiplicity-aware confidence intervals.
   Reserve test data for confirmation; do not tune on it after opening it.
3. At least a second model and a budget curve; verify the practical-quality
   threshold and area-adjusted comparison, including unchanged operators.
4. Recommended-protocol SliceGPT and strong graph controls, plus downstream
   zero-shot task evaluation. Distinguish zero-shot evaluation from training.
5. A checked mapping/execution schedule and credible selection/broadcast cost
   boundary. Do not promote the existing small macro to whole-array speedup.
6. An honest literature comparison and a defensible contribution. Recovery,
   least squares, OBS, and permutation alone are existing methods. A robust
   conditional finding can support a workshop paper; publication is not assured.

Run locally first. Obtain user agreement on a concrete resource/budget proposal
before renting GPUs. Preserve historical evidence and negative outcomes.

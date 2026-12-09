# Scale pilot: one-shot column combining for Transformers

Prepared 2026-11-21. Development protocol; no FASRC results exist at preparation.
This adds a portable scale experiment and preserves all earlier failed gates.
Neither increased model size nor existing LS is itself a new method.

## Questions and metrics

1. At fixed intervention and retained fraction, does CC's quality penalty
   decrease with model size? Measure `delta_nll = NLL(compressed)-NLL(dense)`
   and `exp(delta_nll)-1`, the relative increase in PPL.
2. Does CC improve **relative to comparators** as size increases? Measure
   `NLL(CC)-NLL(control)` at every size; a decreasing dense penalty alone can
   reflect general redundancy shared by every pruning method.
3. Which mechanism predicts that trend: activation correlation, conflict
   loss, layer sensitivity or compensation gain? These are follow-up analyses;
   do not introduce a post-hoc explanation as an established result.

Never compare raw PPL across tokenizers as a scale law. Analyze each family
separately, record token hashes, and inspect architecture differences. Even
within a family, size changes also change width, depth and sometimes attention
geometry; a size association is not causal evidence from an isolated variable.

## Model order and controls

- OPT: 125M, 1.3B, 2.7B, 6.7B, with pinned revisions in the catalog. The older
  350M model is an auxiliary point because its normalization architecture
  differs from the pre-norm OPT models used in this main trend.
- Qwen2.5 base: 0.5B, 1.5B, 3B, 7B. Do not mix instruction-tuned checkpoints.
  The 7B model also changes KV-head count and embedding tying; report these
  confounders explicitly instead of calling the series a controlled scaling law.
- Develop recipes only on OPT-125M/1.3B and Qwen-0.5B/1.5B. Freeze them before
  opening the larger points. All current pilot data remain development data.

Uniformly compress every FFN output projection (OPT FC2; Qwen down_proj).
Retention is 75% and 87.5% of those projection columns, not whole-model work.
Keep input/up/gate projections, attention, normalization, biases and vocabulary
output unchanged. Report total static linear MAC fraction including the head.
Dense GEMMs evaluate the sparse reference: wall time is not a CC deployment
speedup. Sparse hardware cost and coupled producer savings require a later gate.

Four matched-scope recipes, each with one anchored LS solve, eta=0.01:

1. Channel OBS+LS: globally remove the least total inverse-diagonal OBS-cost
   input columns. Reuse one constrained factorization across output rows.
2. Pair RIA-style+LS: RIA-style pair permutation, Wanda-cost partial-pair
   selection, then per-row inverse-diagonal OBS choice.
3. Chain RIA-style+LS: extend those chosen pairs with former singletons into
   one-deletion components of size 4 or 8; same OBS score and LS objective.
4. Fixed contiguous N:M+LS: one deletion per contiguous size-4/8 block.

The one-fit recipes differ from previous two-fit experiments. Re-run all sizes
under this protocol instead of attaching old results to the new curve.
This screen does not establish superiority to optimized same-format permutations,
SparseGPT, SliceGPT or coupled head/FFN pruning. Those stronger controls remain
required for a paper. Same retained projection weights are not equal hardware
cost: channel deletion can also compact producer layers.

## Data and fidelity

Use 128 calibration sequences of length 2048. Seeds 11, 12, 13 select distinct
pipelines from a fixed 512-document C4 training pool. The 64-document C4
development sample is in a disjoint text-hash partition of the same pinned
training shard. It is not official C4 validation or independent confirmation.
WikiText-2 validation uses all full nonoverlapping 2048-token windows. No test
set or recovery training is used. No previous main-confirmation artifacts are
loaded. This training-shard sample may overlap earlier development material;
it does not establish new independent confirmation.
FP16 weights/forwards, FP32 moments and LS; TF32 is disabled. Every compressed
endpoint has its own paired dense result and window-level NLL.

The runner propagates dense activations through one block at a time before
modifying that block. Earlier modifications cannot change later calibration
moments. A smoke test uses shortened contexts and is always labeled non-scientific.

## Ordered resource gates

1. Confirm account activation, OpenAuth, Slurm association and accessible GPU
   partitions. An account-creation email is insufficient.
2. One GPU setup/probe, followed by tiny OPT and Qwen runtime checks. Use one
   20 GB MIG slice, 4 CPUs, 32 GB host RAM, at most one hour per initial job.
3. At most one or two concurrent production jobs. Initially run the four
   recipes at 75% on the two smallest models, seed 11. The finite campaign
   batches one model's smoke checks and four endpoints in one allocation,
   with a four-hour cap per model; this is not a runtime forecast. CPU jobs
   prepare all assets first. No GPU stage starts until its prerequisites pass.
4. Probe 1.3B/1.5B on an A100, preferably 80 GB. Benchmark global RIA pairing
   and exact LS: more memory does not remove their computational cost. Stop
   and profile if solver time dominates; do not silently weaken only a control.
   The campaign prequeues an eight-hour batch for each medium model behind a
   technical small-model validation gate. Each model must pass all four smoke
   recipes before its full endpoints begin. Negative quality differences do
   not fail this technical gate. The wave is capped at 24 worker GPU-hours
   plus one setup GPU-hour, with at most two workers running concurrently.
5. Only after stable runs, extend the predeclared same recipes to 2.7B/6.7B and
   3B/7B, both budgets and all three seeds. No 14B/70B sweep is queued initially.
   7B-class jobs initially request A100 80 GB or H200 and 64--128 GB host RAM.
   These are conservative resource requests; actual usage must be measured.

No paid GPU rental is currently needed or launched. Slurm fairshare and queued
capacity are finite. Retain failures, timing, GPU type, software versions,
source/model/data hashes and all operating points; never retry into the same
output directory. Back up results before scratch expiry.

## Interpretation and stop rules

At a fixed budget, fit a descriptive within-family slope against log parameter
count for both dense-relative CC penalty and CC-minus-control penalty. With only
four sizes this is a limited association. In a confirmation stage, use paired
document resampling jointly across methods/sizes plus independent calibration
pipelines; report seed spread and all declared contrasts. Adjacent WikiText
windows are not independent documents. Do not pool unlike tokenizers into a
single NLL regression. The analysis and significance plan must be frozen before
confirmation; the current script only produces raw data, not a significance claim.

A useful scale story needs CC to retain useful quality **and** improve against
strong matched-cost controls. If every method improves similarly, report a general
compressibility trend. If chain gains disappear against optimized N:M grouping,
report a format/grouping control, not a new algorithm. If routing erases the
quality-matched cost advantage, keep the negative hardware conclusion.

Only then invest in a new candidate-graph objective or a size-aware allocator.
Any new method must survive same-format controls, fresh held-out data, downstream
tasks and physical cost accounting. One-shot means zero gradient recovery;
calibration data and multiple offline algebraic operations must still be disclosed.

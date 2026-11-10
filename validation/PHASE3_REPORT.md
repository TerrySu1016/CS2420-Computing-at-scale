# Proposal C: compensated packing under moderate, tile-aware budgets

**Execution date:** 9 November 2026, America/New_York.  
**Status:** completed and verified: 34 original model evaluations, six graph-sliced controls, and 25 passing foundational tests.  
**Protocol:** [original matrix](./phase3_protocol.json), [graph-control addendum](./phase3_graph_addendum.json), [reproduction instructions](./README.md).

<!-- BEGIN_VERIFIED_RESULTS -->
## Overview

**This round completed 40 full-model validations: the original 34 plus 6 strong channel-pruning controls that physically reduce FFN width.** The experiments use three calibration seeds, the full WikiText validation set, and fresh held-out C4 documents. Lower PPL is better.

- **The fine-grained retention comparison is complete.** Uniform CC + LS beats matched-column per-matrix channel pruning + LS in 6/6 validation pairs and 6/6 fresh-C4 pairs. This comparison isolates support-structure restrictions, while still including the respective selection algorithms; it does not represent every structured-pruning method.
- **Tile-aligned budgets reduce actual model tile counts.** The 87.5% budget decreases from 4,968 to 4,536 tiles, and 75% from 4,176 to 3,888. Per-layer sensitivity allocation further beats fixed allocation in 6/6 validation pairs and 6/6 fresh-C4 pairs. Quality remains subject to the per-seed gates below.
- **Strong-baseline comparison at the 87.5% budget:** per-layer allocated CC gives validation PPL 29.98-30.71, versus 31.34-32.71 for the physically narrowed FFN baseline. Paired fresh-C4 PPL improvement is 2.77-3.27% (positive means CC is better). CC passes the 10% gate for **3/3 and 3/3** seeds on validation and C4, respectively.
- **Strong-baseline comparison at the 75.0% budget:** per-layer allocated CC gives validation PPL 35.65-35.75, versus 39.87-43.12 for the physically narrowed FFN baseline. Paired fresh-C4 PPL improvement is 11.31-11.64% (positive means CC is better). CC passes the 10% gate for **0/3 and 0/3** seeds on validation and C4, respectively.
- **Hardware acceleration has not been measured.** Including the vocabulary output layer gives ideal decoding work ratios of only 1.094 and 1.207 at the two budgets, before input selection, routing, and other operators. The alpha=4/8 results are selector analyses under explicit assumptions only.
- **The combined quality-and-speed target remains unmet.** **0 configurations** pass the 10% quality gate on both datasets for all three seeds while attaining at least a 1.2x ideal decoding work ratio. Quality progress at 87.5% does not replace hardware validation; the larger ideal savings at 75% still fail the quality requirement.
- **Novelty boundaries are narrower.** RIA grouping, LS, per-layer allocation, and tiling all have precedents. Further hardware-literature review identified directly relevant HSP, PATCH, and SASP work. Candidate contributions need validated quality/resource benefits under an actual input network.
- **No GPU rental was needed.** All tasks ran on the local RTX 3060 Laptop 6 GB; the highest recorded allocation during full-model runs was **1696.5 MiB**. All 25 foundational tests and full-result consistency checks passed.

This round does not prove that Transformers are easier than CNNs. The gradient-free recovery mechanism and vision limitations continue to rely on phase-two evidence. The research now has auditable comparisons, but a full paper still needs hardware measurements, more models, and appropriate strong prior-work baselines.

Complete values appear in the [full result tables](./PHASE3_RESULT_TABLES.md); raw records and figures are in this directory.

## 0. Recorded outcomes

Dense PPL: **28.802830** on WikiText-2 validation and **23.269589** on the new C4 document sample. The following means summarize three calibration/pipeline seeds; the accompanying pass counts preserve the per-seed quality gate.

| Global value retention | Recipe | Block tiles | Mean WT PPL | WT passes / 3 | Mean C4 PPL | C4 passes / 3 |
|---:|---|---:|---:|---:|---:|---:|
| 87.5% | Shared-input-channel + LS | 4,968 | 43.6956 | 0 | 30.9786 | 0 |
| 87.5% | Uniform CC + LS | 4,968 | 31.9829 | 0 | 25.1751 | 3 |
| 87.5% | Tile-family CC + LS | 4,536 | 30.5162 | 3 | 24.7956 | 3 |
| 87.5% | Tile-sensitive CC + LS | 4,536 | 30.2255 | 3 | 24.5811 | 3 |
| 87.5% | Graph-sliced FFN + LS | 4,608 | 31.9161 | 1 | 25.3631 | 3 |
| 75.0% | Shared-input-channel + LS | 4,176 | 116.2482 | 0 | 64.6503 | 0 |
| 75.0% | Uniform CC + LS | 4,176 | 37.5949 | 0 | 28.3304 | 0 |
| 75.0% | Tile-family CC + LS | 3,888 | 36.2302 | 0 | 27.2479 | 0 |
| 75.0% | Tile-sensitive CC + LS | 3,888 | 35.7001 | 0 | 27.0034 | 0 |
| 75.0% | Graph-sliced FFN + LS | 3,888 | 41.2029 | 0 | 30.5131 | 0 |

At 75%, graph-sliced FFN and aligned CC have identical value budgets and 3,888 block tiles. At 87.5%, graph-sliced FFN matches value slots but uses 4,608 tiles versus 4,536 for aligned CC. It removes runtime gathers and narrows activations, whereas CC needs selectors and original inputs. Neither comparison establishes equal physical area or latency.

| SliceGPT width | Actual block tiles | Mean WT PPL | Mean C4 PPL | Stored parameters |
|---:|---:|---:|---:|---:|
| 672 | 6,048 | 36.7425 | 27.1168 | 159,415,552 |
| 576 | 4,949 | 61.7443 | 37.7819 | 141,239,200 |
| 512 | 3,896 | 100.4901 | 54.1546 | 129,357,152 |

These SliceGPT costs include its shortcut matrices and final width restoration; the head is unsliced. They characterize the recorded common-data settings, not an optimized SliceGPT frontier.

**Joint target check:** 0 recorded recipe/budget settings pass the 10% quality gate on both datasets in all three seeds while also reaching an ideal decode-with-head work ratio of at least 1.2. This is only an optimistic screening condition; no setting has a validated physical 1.2x end-to-end speed result.

![Allocation and graph-consistent baseline quality](./figures/phase3/aligned_budget_quality.png)

![Quality against actual tile work](./figures/phase3/quality_vs_tile_work.png)

![Sensitivity-derived integer allocations](./figures/phase3/sensitivity_allocations.png)

Secondary Spearman correlations, one per calibration seed, are **0.8286, 0.8286, 0.8286**, each from six CC recipe/budget points. Their small-sample and scope confounding limits are described below.

All **40** model evaluations and the **25** foundational tests passed execution/integrity checks; 0 failed model attempts are retained. Passing execution checks is distinct from passing the quality gate. Per-window losses, paired conditional intervals and preparation/solve costs are in the [tables](./PHASE3_RESULT_TABLES.md) and [machine-readable summary](./results/phase3_summary.json).
<!-- END_VERIFIED_RESULTS -->

## 1. Question and scope

This study asks whether row-dependent column combining (CC), with analytical compensation, offers a useful quality–work trade-off at moderate retained-weight budgets. It separates three questions: the value of fine-grained supports compared with shared-column removal; the effect of spending the same weight-value budget at whole-tile boundaries; and the additional value of calibration-based allocation across layers.

The grouping component is reused from RIA. The work does not claim a new channel-permutation algorithm. It also does not assume that Transformers tolerate pruning better than CNNs. The present language-model study uses one OPT-125M checkpoint, and three calibration/pipeline seeds. The earlier ConvNeXt/DeiT study remains an appendix-level pilot, with its unequal parameter reductions and single calibration split disclosed.

## 2. Representation and compensation

For a weight matrix W with m output rows and n input columns, partition the input columns into G groups. At most one weight survives per output row and group. A stored value and selector identify the corresponding original input. The effective map still consumes the original input coordinates; the m-by-G stored value array is not an ordinary multiplication by a G-dimensional input vector.

At these budgets, groups have one or two members. First obtain full RIA pair partitions using Wanda scores s_ij = |w_ij| sqrt(H_jj), where H is the uncentered input second moment. To obtain G groups, keep n-G pairs combined and split the others into singletons. Among this fixed partition, choose the pairs with the smallest sum, over output rows, of the smaller squared score. Within each pair retain the larger score. This is a **RIA-derived partial-pair adaptation**, not an official RIA result at these densities or a novel search method. Global groups are shared across output rows; survivors can differ between rows.

Moderate budgets start from the full pretrained weights. Only the conflicts needed for the requested group count are removed; an initial blanket 50% weight mask is not imposed. Thus the retained-value budget is checked directly, addressing the density mismatch in the earliest toy experiment.

For one row w and its retained support K, the compensated coefficients solve

\[
\min_a (aP_K-w)H(aP_K-w)^T+\lambda\|a-w_K\|_2^2,
\qquad \lambda=0.01\,\mathrm{mean}(\mathrm{diag}(H)).
\]

Here P_K inserts retained coefficients into their original coordinates. The normal equation is

\[
(H_{KK}+\lambda I)a^T=H_{K,:}w^T+\lambda w_K^T.
\]

This is an anchored ridge objective, not a penalty toward zero. Biases are unchanged. CC solves different supports by output row; the channel control shares one support across rows. Both use the same absolute damping convention and frozen dense calibration moments. Weights are FP16; moments and solves are FP32 with TF32 disabled. There are no gradient updates, optimizer steps or LoRA training. Calibration data and surviving-weight changes are still required, so “data-free” would be incorrect.

There is a narrow mathematical reason to test finer supports. An identity matrix with two inputs can be stored as one combined group: each output row selects its own input. Removing one shared input channel cannot preserve that identity map for arbitrary inputs, even with LS. More generally, when n <= 2G, any shared-column support can be represented by a suitable singleton/pair partition; the unrestricted CC representation contains these shared-support maps. This does **not** guarantee superiority of a fixed RIA partition, a heuristic support choice, held-out PPL, or hardware efficiency. It is also not specific to Transformers.

## 3. Data and selection boundaries

Calibration uses 128 unlabeled C4 sequences of 2,048 tokens for each seed 0, 1 and 2. All 72 block-linear second moments are collected on pristine-dense trajectories and cached. CC and channel recipes share those caches. This convention differs from phase 2's compressed-prefix calibration; changes across phases cannot be attributed solely to a new budget or allocation policy.

Evaluation uses full WikiText-2 **validation**, with 122 windows and 249,734 scored tokens, and a newly frozen C4 sample with 64 windows and 131,008 scored tokens. The first whole candidate set disjoint by document index and content hash from all three calibration sets and the old mechanism sample was seed 38. The [holdout manifest](./phase3_holdout.json) records selection and tensor hashes. Candidate rejection used document identity, never model quality. This sample comes from the pinned C4 training shard; it is not the official C4 validation benchmark.

The previous WikiText-2 test split is not revisited in this phase. The original 34-run protocol was declared before these new outcomes. The six-run graph-sliced baseline addendum was declared after the five initial dense/uniform seed-0 evaluations, before SliceGPT and allocation outcomes. It strengthens a comparator and does not alter any CC recipe, budget, calibration rule or holdout. This is an explicitly adaptive baseline addition, not a wholly preregistered experiment.

Every declared configuration is retained. The quality gate remains **at most 10% relative PPL increase over dense**, separately on each evaluation set and each seed. A mean or best seed cannot substitute for passing all seeds.

## 4. Comparators and exact budgets

Dense OPT block-linear weights contain 84,934,656 values. Uniform controls retain 87.5% or 75% of every matrix's input columns. Nonuniform controls retain exactly the same total value slots, weighted by output rows. These constraints match global weight work, not every local support size. Embeddings and the language head are outside this pruning budget.

| Recipe | Retained structure and recovery | Main limitation of the comparison |
|---|---|---|
| Uniform CC + LS | RIA-derived pairs/singletons with row-dependent survivors in every block matrix | Requires selector and original-input delivery |
| Shared-input-channel + LS | Column norm times activation RMS; compact weight with explicit input gather, unchanged output width | Clean shared-support control, not globally optimized graph-width pruning |
| Graph-sliced FFN + LS | Corresponding FC1 rows/bias and FC2 columns are physically removed; attention stays dense | Fixed FFN allocation, not an official globally optimized FLAP/ZipLM reproduction |
| Tile-family CC + LS | Fixed operator-family policy chosen from earlier validation evidence | Prior operator-screen selection; no universal optimality claim |
| Tile-sensitive CC + LS | Calibration-only KL proxy allocates integer column-removal units | Quadratic approximation ignores intervention interactions |
| SliceGPT | Pinned official rotation/slicing on common calibration data; widths 672, 576 and 512 | Nominal residual width is not a CC budget; sampled common-data settings are not its best tuned frontier |

The graph-sliced FFN widths are 2,496 and 1,920. They exactly match global retained-weight ratios 87.5% and 75%. They need neither per-cell selectors nor runtime activation gathers. Upstream/downstream graph equivalence is checked independently in FP32 for each block. Real matrix shapes and biases are counted. The earlier phase-2 FFN-width-2,304 control remains a separate historical result, not a point on this new calibration/holdout curve.

These controls strengthen the comparison but do not exhaust structured pruning: channel selection uses a fixed importance ranking, not an optimal subset search, while CC uses RIA-derived groups. Differences therefore characterize the implemented pipelines under their stated constraints, not an isolated proof that every fine-grained algorithm beats every coarse-grained one. Nominal retained ratios also refer only to block-linear values, not the entire model's parameters or peak runtime memory.

The graph-sliced control uses a fixed FFN width across layers. Adaptive allocation for graph-channel pruning was not tested here. Consequently, comparing tile-sensitive CC directly with this control combines representation and allocation differences. The fixed tile-family comparison and the within-CC sensitivity ablation are reported separately to keep those questions visible; a paper-level frontier should add an appropriately optimized coarse allocation baseline.

At 87.5%, the fixed tile-family policy retains 1,920 of 3,072 FC2 input columns and leaves other matrices dense. At 75%, it retains 1,536 FC2 columns and 512 of 768 columns in Q, K and attention output, while V and FC1 remain dense. These local half-density matrices do not contradict the moderate **overall** budget: the rejected earlier setting compressed all matrices uniformly to half density.

Uniform versus tile-family comparisons change both operator allocation and integer alignment. Their tile reduction is directly accountable, but any quality gain cannot be attributed to alignment alone. Tile-sensitive versus tile-family comparisons keep the global values, tile count, grouping component and compensation rule fixed, and test the declared redistribution policy.

Sensitivity is measured through 48 separate half-column interventions: FC2, Q, K and attention output in all 12 blocks. Each intervention uses exact LS and is compared with the pristine model on the first four calibration sequences. The score is mean KL(dense predictive distribution || perturbed distribution), over 8,188 next-token positions. No held-out quality enters allocation.

For removed fraction r, predicted cost is KL_half × (r/0.5)^2. At 87.5%, the exact finite solver distributes 108 units of 128 removed columns among FC2 matrices, up to 12 units each. At 75%, FC2 remains half-dense and the solver distributes 72 units among Q/K/output matrices, up to three each. The algorithm is exact for this finite proxy problem; the proxy does not certify minimum full-model loss. Both aligned policies have identical total values and tile counts.

## 5. Hardware accounting and failure margins

The tile model counts ceil(m/128) × ceil(G/128) per packed matrix. It assumes equal time per padded tile and ignores non-linear operators, input routing, weight reload schedules, clock changes and physical area. It is a conditional work model, not a custom accelerator benchmark. Masked dense GEMMs on this laptop verify quality; their runtime is not a packed-hardware speed result.

| Global value retention | Uniform CC/channel tiles | Aligned CC tiles | Graph-sliced FFN tiles | Uniform ideal block ratio | Aligned ideal block ratio |
|---:|---:|---:|---:|---:|---:|
| 87.5% | 4,968 | 4,536 | 4,608 | 1.043478 | 1.142857 |
| 75% | 4,176 | 3,888 | 3,888 | 1.241379 | 1.333333 |

The dense reference has 5,184 block tiles. The vocabulary projection adds 2,358 tiles for one-token decode under this model. Including that head reduces the aligned ratios to **1.093995** and **1.207493**. At 75%, the model leaves very little room for a 1.2× end-to-end target.

More precisely, let D=7,542 and C=6,246 be dense and 75%-aligned linear tile-time units including the head, A unchanged other work, and R incremental routing time. Then speed is (D+A)/(C+A+R). A 1.2× target requires

\[
R\le D/1.2-C-A(1-1/1.2)=39-A/6.
\]

Even with A=0, the allowance is only 39 tile-time units, or about 0.624% of compressed linear work. With R=0, unchanged other work above 234 units prevents that target in this model. These are consequences of the stated assumptions, not measured device predictions or a universal impossibility result. Prefill, memory-bound execution and another precision/dataflow require different models.

The [hardware accounting](./results/phase3_hardware_bounds.json) also includes tightly packed value, selector and map bits. Such encoding sizes are not the size of a fabricated selector network. Hardware designed for fan-in two still provisions selection resources when runtime groups happen to be singletons.

| Maximum input fan-in α | Parallel input bits at one FP16 cell | Selector bits per full-group cell | One-bit 2:1 mux equivalents for a 16-bit output | Balanced selection levels |
|---:|---:|---:|---:|---:|
| 2 | 32 | 1 | 16 | 1 |
| 4 | 64 | 2 | 48 | 2 |
| 8 | 128 | 3 | 112 | 3 |

This table describes a selection tree, excluding MACs, registers, buffers and wires. It does not imply α times DRAM traffic: broadcast, forwarding and serialization change the schedule. α=4/8 quality and routing have not been validated in this phase. The original 2019 MX design uses bit-serial input forwarding; applying its area or bandwidth claims directly to our FP16 quality experiment would be unjustified.

## 6. Statistics, mechanism and verification

All per-window token losses are retained, and PPL is independently recomputed from them. Paired C4 comparisons subtract mean token NLL on the same documents and same seed. Conditional 95% intervals use 5,000 document resamples of the seed-averaged paired difference. They are conditional on these three calibration pipelines and this checkpoint; they do not provide population-level coverage over seeds or architectures. Report every seed and refrain from treating 192 seed-document pairs as independent.

The secondary mechanism statistic is Spearman correlation between mean calibration local NMSE and C4 excess mean token NLL across six CC recipe/budget points, separately per seed. Local NMSE averages all 72 matrices, including zero error in untouched matrices. This small, confounded set of budgets and scopes supports a descriptive association only, not a validated predictor of unseen-model quality. It is not the headline contribution.

The verifier checks the full configuration matrix, distinct calibration hashes, document separation, tile/value counts, actual SliceGPT and graph-sliced shapes, support invariants, reference arithmetic and the 25-test report. Each CC model additionally checks packed execution against the effective dense map on one compressed matrix; shared-channel models check all 72 compact maps, and graph-sliced controls check all 12 FFN pairs. Source snapshots and per-matrix effective-weight hashes support auditability. Unlike selected phase-2 experiments, this phase does not save every full compressed checkpoint; reproducing one requires its pinned assets, caches and recorded recipe.

## 7. Novelty and remaining publication gates

The [new primary-source notes](./literature/phase3_hardware_prior_notes.md) identify direct hardware-allocation priors. HSP already uses resource-constrained global pruning choices and a dynamic-programming solver; PATCH allocates dense versus sparse tiles; SASP aligns Transformer pruning with systolic arrays; older tile-wise sparsity also uses global allocation. RIA, Pool & Yu, SparseGPT and SliceGPT remain central prior work. Neither a new application of LS nor the words “tile-aware” and “nonuniform” establish a contribution.

A candidate paper must demonstrate a useful **quality–resource frontier for compensated row-dependent packing under a concrete input network**, against graph-consistent coarse pruning and applicable existing sparse/tile alternatives. Equal ideal tiles are one control, not equal hardware. The present experiments can establish feasibility and reject weak design choices; they do not certify publishability.

Before a hardware claim, settle the arithmetic precision, parallel versus bit-serial dataflow, maximum fan-in, input forwarding/gather behavior, array dimensions, memory bandwidth, and equal-area versus equal-array comparison. The next implementation must validate its schedule and synthesize or measure selector/routing costs. The professor's existing RTL and timing/area assumptions would be more directly useful for this step than a larger GPU.

Before a broad LLM claim, validate the selected recipe on additional model sizes and a modern model family, with task evaluations and stronger relevant baselines. A larger model also needs a scalable compensation implementation; exact independent row-wise factorization should not be extrapolated from OPT-125M. Request a concrete GPU allocation only after estimating the model, solver workspace and workload. No rental is needed for the completed pilot matrix.

As a separate resource-planning check, the [removed-support quadratic identity](./check_dual_ls_identity.py) matched independent augmented least squares in 90 small CPU float64 cases, including rank-deficient inputs, with maximum coefficient error approximately 1.37e-13. Solving over deleted rather than retained coordinates may reduce factor sizes at moderate deletion rates. This standard identity was not substituted into the frozen model runs, and no GPU speed or FP32-stability claim follows from this algebra check. It is a concrete candidate to benchmark before scaling exact compensation.

Light LoRA remains an optional, separately budgeted recovery reference. If added, it needs a frozen training/evaluation split and explicit token, step, rank and compute budgets. It would show a recovery point, not a certified upper bound. ConvNeXt/DeiT results remain in the [phase 2 appendix-level evidence](./PHASE2_REPORT.md) until compensation, seeds and matched resource/task controls support stronger comparisons.

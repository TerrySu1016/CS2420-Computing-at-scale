# Proposal C: Research and Execution Plan

**Status:** proposed research, not an established result or an approved hardware design.  
**Prepared:** 2026-11-08. **Planning start:** 2026-11-09. The four-slide discussion PDF is due on Canvas at 11 am on 11/9, as supplied in the course instructions; final showcase/report deadlines remain unconfirmed.  
**Companion:** [Literature and evidence audit](./ProposalC_Literature_and_Evidence_Audit.md).  
**Historical material:** [original dossier](./ProposalC_Research_Dossier.md), [preliminary code](./cc_prelim.py), [training code](./train_char_transformer.py), [31 recorded results](./cc_results.jsonl).

This plan supersedes the original dossier's proposed experiments, novelty claims, budget search and resource estimates. The historical results remain useful exploratory observations. Subsequent execution is documented in the [phase 1 report](./validation/VALIDATION_REPORT.md), [phase 1 tables](./validation/RESULT_TABLES.md), [phase 2 report](./validation/PHASE2_REPORT.md) and [phase 2 tables](./validation/PHASE2_RESULT_TABLES.md); use those documents for measured outcomes and current resource needs. The planning text below is a protocol, not evidence that every gate has passed. Current execution prioritizes the experiments directly; the historical role-allocation section is not a prerequisite for progress.

**Latest verified outcomes (9 November):** the [phase 3 report](./validation/PHASE3_REPORT.md) and [complete tables](./validation/PHASE3_RESULT_TABLES.md) record 40 full-model evaluations and 25 passing foundational tests. Tile-aligned CC at 87.5% global value retention passes the unchanged 10% PPL gate in all three seeds on both datasets and outperforms graph-sliced FFN with LS; the 75% settings still fail quality. Alignment and sensitivity allocation improve the measured quality–modeled-work tradeoff, but no setting meets the joint quality and ideal 1.2× decode-work target, and actual hardware acceleration remains untested. All runs used the local GPU. These results supersede earlier phases for the current moderate-budget recipes, without changing their historical records.

**Current user-directed priority (phase 3):** the [moderate-budget protocol](./validation/phase3_protocol.json) supersedes the order of work below. The main comparison is CC with LS versus shared-input-channel pruning with LS, with SliceGPT reported at its actual transformed shapes and hardware work. Test 87.5% and 75% uniform budgets, then equal-value-budget allocations aligned to 128-column tiles and calibration-sensitivity allocations. Reuse RIA as a component; do not spend this stage competing on new grouping search. Keep reconstruction/quality association as secondary analysis and the existing ConvNeXt/DeiT pilot in the appendix. Light LoRA recovery is an optional later reference, not a certified upper bound. A win at matched ideal tiles alone does not establish equal-area, equal-clock or end-to-end hardware superiority.

**Phase 3 additions:** [six graph-consistent FFN controls](./validation/phase3_graph_addendum.json) strengthen the channel baseline without changing CC recipes. The [hardware-allocation literature check](./validation/literature/phase3_hardware_prior_notes.md) identifies direct overlap with HSP, PATCH, SASP and tile-wise sparsity. Tile alignment and nonuniform allocation are components to credit and compare, not established contributions of this project.

## 0. Overview: the research question

**The central question should be: under what conditions can pretrained models be compressed into a column-combining-compatible structure without gradient-based retraining; are these conditions more common in Transformers; and can the computational savings cover input routing and selector costs?**

We cannot assume Transformers outperform CNNs and then search for an explanation. The 2019 CNN work used retraining, but that does not prove retraining is necessary. The Wanda appendix already reports pruning without retraining on ConvNeXt and DeiT. First compare CNNs and Transformers on the same vision task, then use language models to study scale, activation statistics, and compensation. Differences in architecture, training scale, and task must not be conflated.

In this plan, zero-shot compression is replaced by **calibration-based post-training compression without gradient-based weight retraining**: a small amount of unlabeled calibration data is allowed, and analytical compensation may change retained weights. This does not mean data-free compression or unchanged weights. Zero-shot downstream evaluation is a separate concept.

**Novelty needs to be established again.** Pool & Yu 2021 studies channel permutation for N:M sparsity; RIA 2024 uses activation-related scoring and gradient-free channel reallocation; PermLLM 2025 optimizes LLM permutations. Combining Wanda, grouping, and LS is insufficient to establish novelty. Candidate contributions are a testable mechanism, grouping that beats strong baselines under real routing and capacity constraints, and validated execution and cost models.

**Two further corrections to the preliminary data:** utilization on the actual CC Pareto frontier is **50.15%-86.60%**. The 3.95 versus 4.10 comparison does not independently demonstrate better grouping because scoring, column count, density, and maximum group size differ. Column count in the current greedy algorithm is not monotone in gamma, so bisection cannot guarantee a column budget.

**Start with two weeks of validation with explicit stopping criteria.** Week 1 reproduces official OPT-125M baselines, implements exact column constraints and a genuine packed reference executor, and confirms the hardware target with the professor. Week 2 adds RIA, compensated channel pruning, and SliceGPT, and checks whether input bandwidth already erases the potential savings. Expand model sizes and seed counts only after these gates pass.

**Resource update:** a separate CUDA environment has been set up for the local RTX 3060 Laptop 6 GB, and official OPT-125M reproduction, grouping, and compensation experiments have run. No additional GPU rental is needed at this stage. The original global CPU environment is preserved. A 24-48 GB GPU remains a candidate for later, larger-model studies; request it after the current scientific findings and measured costs are clear. Earlier hour estimates are not measured requirements. See the [execution report](./validation/VALIDATION_REPORT.md).

Publication is a goal, not a guarantee. If strong baselines account for the apparent method advantage, or hardware overhead erases acceleration, narrow or revise the paper claims honestly rather than expanding experiments solely to obtain favorable results.

## 1. Research questions and the intended paper

Working title: **When Does Post-Training Column Combining Pay Off? Accuracy, Grouping and Execution Costs Across Pretrained Networks.** Rename it after the results establish the actual contribution.

| Question | What would answer it? | What would not answer it? |
| --- | --- | --- |
| RQ1: Can useful column combining be obtained without gradient retraining? | Quality–cost curves with unlabeled calibration, strong post-training baselines and an explicit quality tolerance | A toy example or high packed occupancy alone |
| RQ2: Are Transformers more tolerant than CNNs, and under what conditions? | A common-task vision comparison, matched compression procedures, and conditional analyses of scale/statistics | Comparing language-model perplexity with CNN accuracy, or comparing post-training LLMs with historically retrained CNNs |
| RQ3: What explains tolerance and compensation? | Held-out reconstruction measurements, conditional covariance analysis and controlled interventions | An outlier plot or a correlation presented as a causal explanation |
| RQ4: Does grouping add value beyond existing channel permutation? | Matched comparisons against fixed/random groups, RIA channel reallocation and appropriate Pool/PermLLM references | Beating fixed groups with different scores or more preprocessing |
| RQ5: Does the packed representation improve deployment? | A correct executor and bandwidth/area/clock-aware evaluation at matched quality and hardware resources | Fewer abstract columns, masked dense PyTorch timing, or a cycle formula without input traffic |

A strong paper should connect an explanatory result to a useful algorithm or system consequence. Three possible contributions are hypotheses, not current claims:

1. A measured account of when conflict removal is inexpensive and when retained channels can reconstruct deleted contributions.
2. A grouping/allocation method that improves a specified quality–cost frontier beyond RIA and other applicable baselines under the same capacity and preprocessing constraints.
3. An execution design with validated selector/input costs, demonstrating a region of net benefit and a region where combining should not be used.

The 2019 MX cell is prior art. Reimplementing it or applying known permutation pruning to another model is not, by itself, a new architecture or algorithm.

## 2. Evidence boundary and terminology

The audit independently recalculates the 31 JSON records and checks relevant code and primary sources. These are **recorded exploratory results**, not an independently reproduced experiment: the original checkpoint and required datasets are absent from this workspace.

| Term | Meaning in this project |
| --- | --- |
| Data-free compression | No calibration examples; only a separate magnitude baseline qualifies |
| Calibration-based post-training compression | Uses pretrained weights and unlabeled examples; may modify weights analytically |
| No gradient-based weight retraining | No optimizer training of pretrained model weights; record separately whether permutation parameters are optimized |
| Strict no-gradient method | Neither weights nor grouping/permutation parameters are optimized by backpropagation; intended primary method class |
| Zero-shot downstream evaluation | Evaluation without task demonstrations or task-specific fitting; independent of how compression used calibration |
| Packed slot ratio, ρ | An unrounded representation-size proxy, defined below; not chip area or measured latency |
| Packing utilization, U | Fraction of allocated packed slots holding nonzero weights; not total accelerator utilization |

PermLLM keeps pretrained weights fixed while learning permutation parameters with gradients. It belongs in the broader post-training comparison; “no weight fine-tuning” does not distinguish our work from it. Report its additional optimization cost explicitly.

## 3. Mathematical problem and testable explanation

### 3.1 Representation and constraints

For a linear operator, let `W ∈ R^(m×n)`, calibration inputs `X ∈ R^(n×T)`, and `Y = WX`. Partition input channels into groups `P = {g_1,...,g_G}`. Every input channel belongs to exactly one group, `1 ≤ |g| ≤ α`, and every output row retains at most one weight from each group:

```
sum_{c in g} M[r,c] <= 1.
```

Groups are shared across all output rows of a layer in the first implementation. Output-tile-specific groups are an optional extension with additional mapping storage and input scheduling; they must not be silently introduced to improve accuracy.

The packed representation stores a value and a channel selector per row/group. It computes the **compressed** operator exactly, including compensation; it does not reconstruct the original unpruned operator exactly.

```
rho_layer = G / n
rho_global = sum_l(m_l G_l) / sum_l(m_l n_l)
U = nnz(M * W') / sum_l(m_l G_l)
ceil(n / alpha) <= G <= n
```

Report biases, embeddings, heads and untouched operators separately. Empty slots still consume space unless the format explicitly skips them. Tile rounding and alignment belong in deployment cost.

If all groups have size α, this is **at-most-one-of-α sparsity after a channel permutation**. Empty rows/groups are already allowed by an at-most-N sparsity constraint; they are not an independent novelty. Variable group sizes generalize a fixed grouping pattern, but their benefit and routing cost must be established.

### 3.2 Why no retraining could work

For a fixed mask/support, choose retained weights to minimize local reconstruction error:

```
min_V ||WX - VX||_F^2 / T, subject to supp(V) ⊆ M.
H = XX^T / T.
```

For one output row, let K be retained channels and D deleted channels. If `H_KK` is nonsingular, the minimum unregularized error is

```
E* = w_D^T (H_DD - H_DK H_KK^{-1} H_KD) w_D.
```

This is the energy of the deleted contribution that cannot be linearly predicted from retained channels. Singular cases require the corresponding least-squares/pseudoinverse treatment. The equation is an explanation of **local linear reconstruction on the calibration distribution**, not a theorem about full-network task accuracy.

It suggests two distinct mechanisms:

- **Selection:** removed contributions already carry little relevant energy; no weight update is needed.
- **Reconstruction:** removed contributions are predictable from retained channels; analytic updates reduce local error without gradient training.

Neither mechanism is specific to Transformers. Their prevalence can depend on model scale, training, layer type and input distribution. Full-network success also depends on propagation through later nonlinearities and on generalization beyond calibration samples.

### 3.3 Scoring and compensation choices

Use magnitude as a reference and Wanda scores `s_rc = |W_rc| sqrt(H_cc)` as the first activation-aware method. Under a diagonal covariance approximation, deleted energy is `sum_deleted W_rc^2 H_cc = sum_deleted s_rc^2`.

Selecting the largest `s` or `s²` gives the same survivor within one row/group. **Summing lost `s` and summing lost `s²` can choose different groups.** Use squared scores when claiming a diagonal reconstruction objective. Preserve the prototype's unsquared criterion as a labeled historical ablation.

Define damping explicitly. The primary exact small-problem solver uses a penalty anchored to the original retained weights:

```
min_v ||w^T X - v^T X_K||_2^2 / T + lambda ||v - w_K||_2^2
(H_KK + lambda I) v = H_K,: w + lambda w_K
lambda = eta * mean(diag(H))
```

Solve the system; do not form an explicit inverse. A ridge-to-zero solver omits `lambda w_K` and is a different estimator. Select η on development data and log it. Keep zero/bias handling identical across the compared methods; either freeze biases or explicitly fit an intercept/center inputs for every applicable baseline.

Independent exact solves for every output row can be prohibitive (`O(m k³)` without exploitable reuse). Exact LS is initially an oracle on small layers/submatrices. For full models, benchmark a fixed-mask SparseGPT/OBS-style approximation, including memory and time, and report its gap to the oracle. Do not label the approximation exact LS, or allow compensation to regrow forbidden weights.

### 3.4 Direct budget control

The prototype does not provide a monotone map from conflict threshold γ to group count. A verified small counterexample is in the audit. Replace binary search with direct constraints:

1. Choose integer `G_l` and a feasible group-size vector summing to `n_l` with each size at most α.
2. Initialize consecutive, random and prior-method groups using the **same size vector**.
3. Optimize retained energy with capacity-preserving swaps or a constrained assignment update; group count stays fixed by construction.
4. Choose one survivor per row/group; apply the chosen fixed-support compensation.
5. Evaluate held-out quality and complete execution cost.

Start from **d0 = 1**, selecting directly under the grouping constraint. A mandatory 50% preprune needlessly damages light-compression points. Retain prepruning at d0 in `{0.25, 0.5, 0.75, 0.9}` only as a limited development ablation, not a full factorial sweep.

At fixed G, varying group sizes or maximum fan-in is a separate experiment. Compare against fixed groups with the same size vector first. If varying sizes improves quality, charge the correct maximum fan-in and traffic to the hardware model.

Only after uniform per-layer budgets work, allocate groups using validation-derived marginal reconstruction/quality benefit per additional scheduled cost. Integer tile boundaries matter. A global ρ constraint alone is insufficient when layers have different shapes or token counts.

### 3.5 Small-instance optimization reference

Use set partitioning over candidate subsets on `n = 16, 24` input columns with α in `{2,4}`; try 32 only if tractable. Each subset has a retained-score value under the diagonal proxy. Enforce one covering group per input channel and exactly G groups.

Record incumbent, certified bound, solve time and timeout. Report an optimality gap only with a certificate or a valid bound. This establishes performance relative to a **surrogate objective on small instances**, not optimal full-model perplexity. The original 64–256-column unrestricted ILP proposal is not a safe first-week commitment.

## 4. Experiments that answer the professor's questions

### 4.1 Establish whether the architecture difference exists

The primary cross-architecture comparison is **ConvNeXt-B versus DeiT-B on ImageNet**, following the common operator scope in Wanda Appendix A: linear layers and equivalent 1×1 convolutions. Their approximate parameter counts are comparable, but pretraining recipes remain a confound.

Use the same calibration images, preprocessing, mask allocation, retained-per-group convention, scoring, compensation procedure and group-size distributions. Start with 4,096 unlabeled training images for calibration, separate training images for method development, and the official validation set for locked final evaluation. Check image duplication and dataset permissions. Pilot on a fixed development subset; do not tune on the final validation accuracy.

Report dense accuracy, accuracy drop, local normalized MSE and maximum achievable compression at a stated accuracy tolerance. Also report the fraction of each network's parameters/MACs actually pruned. This compares shared operator families, not every possible CNN convolution.

Add a standard ResNet or the historical shift/pointwise CNN only if needed to separate historical hardware choices from architecture effects. The 2019 paper replaced spatial convolutions with a particular shift/pointwise construction and used iterative retraining; it is not a controlled reference for standard pretrained CNNs versus LLMs.

An observed ConvNeXt/DeiT difference supports a conditional empirical statement. A causal claim about architecture requires a separate controlled-training study with matched data, optimization budget and several training seeds. That extension is conditional on resources and whether the paper needs the stronger claim.

### 4.2 Separate size from architecture in language models

Use OPT-125M and OPT-1.3B as the core same-family pair. Add OPT-350M only if the scale trend needs another point. Use Qwen2.5-0.5B or 1.5B as a modern-architecture check after adapter correctness; a paper aiming to generalize to contemporary LLMs needs a practical 7B/8B-class model as well.

OPT-125M is a fast reproduction target, not evidence that a method scales to modern LLMs. More parameters, different training corpora, normalization and FFN designs change together across families; report those limits.

### 4.3 Measurements and interventions

Collect by layer: weighted conflict loss, fraction of group energy in the largest member, activation-channel concentration, covariance effective rank, conditional reconstruction residual, held-out local NMSE, downstream logit divergence and token-weighted NLL. Measure statistics on development/calibration data and test their predictions on held-out layers/models/examples.

| Proposed mechanism | Controlled experiment | Interpretation boundary |
| --- | --- | --- |
| Small discarded energy allows no-update compression | Same groups/support construction with magnitude versus diagonal-energy scores; measure discarded energy and held-out errors | Outlier concentration can also increase conflicts; do not assume it always helps |
| Conditional redundancy allows compensation | Fixed support: no update, diagonal approximation, full-covariance small LS oracle, scalable approximate update | Improvement must generalize to held-out inputs, not only calibration |
| Channel scale distorts magnitude rankings | Function-preserving local reparameterization `X' = D X`, `W' = W D^{-1}`; test invariance of scores and mask behavior | Useful for scoring mechanics; not evidence of an architectural cause |
| Complementary channel supports help grouping | Same size vector, scores and compensation: fixed/random/RIA/ours; optional null permutations preserving selected marginals | Artificial input shuffles used only for local diagnostics must not be called functional model interventions |
| Larger models tolerate deletion better | Same-family scale series with matched protocol and both quality/cost and local-error metrics | Association with scale, not proof of overparameterization as the sole cause |
| Error propagation changes the local-to-global relation | One-layer interventions versus sequential full-network compression; dense versus compressed-prefix diagnostics | Both CNNs and Transformers have residual paths; no unsupported “because residuals/LayerNorm” conclusion |

### 4.4 Falsifiable hypotheses and decision rules

These are **proposed preregistration defaults**. Freeze the selected models, budgets, comparators, thresholds and analysis before confirmatory evaluation. Pilot data select feasible operating points; they do not count as confirmatory evidence.

| ID | Hypothesis | Evidence required | Failure / inconclusive result |
| --- | --- | --- | --- |
| H1 | At matched deployment cost, combining improves quality over the strongest applicable baseline | On two locked LM models, improvement of at least 0.02 nats/token (about 2% perplexity) at a preregistered operating point, with paired uncertainty excluding zero | Upper uncertainty bound below the practical threshold rejects the practical claim; a wide interval is inconclusive |
| H2 | Optimized grouping adds value beyond existing channel reallocation | Same G, size vector, scores, support count and compensation; compare directly with RIA and fixed/random controls | No practically meaningful gain over RIA at the locked preprocessing budget; fixed-only wins do not establish novelty |
| H3 | Conditional reconstruction predicts and explains part of the no-retraining tolerance | Held-out predictive evaluation and fixed-support compensation interventions, with an a priori minimum useful prediction/recovery threshold fixed after pilot | Calibration-only improvement, no held-out prediction, or unstable ill-conditioned updates |
| H4 | Transformers are more tolerant in the chosen matched-task comparison | Smaller degradation across locked cost points in DeiT than ConvNeXt, supported across calibration seeds and consistent diagnostic evidence | Equal or reversed result rejects the directional claim for this setting; a wide interval is inconclusive; no universal architecture claim either way |
| H5 | Packing has a useful hardware operating region | At the selected quality tolerance, at least 1.2× modeled end-to-end speedup under a validated schedule and matched area, with clock/traffic overhead included | Benefits vanish within plausible overhead ranges; report the break-even boundary and avoid an acceleration claim |

Use a separate practical-quality view: e.g., maximum compression within **10% relative perplexity increase** or **1 percentage-point image accuracy loss**. These are explicit application tolerances, not universal scientific standards. Small OPT models may have no feasible aggressive-compression point under them; report that outcome. Do not relax the tolerance after seeing test results.

## 5. Baselines and fair comparisons

| Baseline family | Required role | Matching requirement |
| --- | --- | --- |
| Dense pretrained model | Quality, shape and runtime reference | Same model revision, tokenizer, evaluation and precision |
| Magnitude, Wanda, SparseGPT unstructured | Established post-training quality references | Same density and calibration policy; zeros do not imply speedup on an ordinary dense array |
| Fixed contiguous and random 1:α groups | Isolate the grouping decision | Same group sizes, G, scores, survivor rule, support count and compensation |
| Kung-inspired one-shot grouping | Historical method reference | Label deviation from the original γ definition and absence of retraining; do not call it a faithful 2019 reproduction |
| Pool-style permutation search | Established N:M grouping idea | State retained-vs-removed convention, search budget and adapted saliency; any adaptation is explicit |
| **RIA channel reallocation** | Mandatory closest no-gradient LLM baseline | Use both the shared score and its own published RIA score; validate actual mask counts; use the same packed executor for the common execution comparison |
| **PermLLM** | Stronger optimized-permutation reference for the paper | Report gradient optimization, data, time, device count and block sizes; shared-budget and published-budget results are separate |
| Input-channel deletion + compensation | Stronger version of the preliminary structured baseline | Same fixed-support compensation and calibration budget where applicable; exploit genuinely dense reduced matrices |
| **SliceGPT without recovery fine-tuning** | Graph-consistent dense shape reduction | Account for both row and column changes, all changed operators and real tensor shapes; slicing percentage is not our ρ |
| FLAP and current structured methods | Guard against a weak structured comparison | Read final papers and screen official implementations; add a competitive method such as FASP if applicable, or justify exclusion |
| Native 2:4 sparse hardware | Alternative deployment design | Separate hardware support, format and cost; 1:4 does not imply native 4× NVIDIA sparse acceleration |

RIA's inspected code interprets the first number in its pruning format as **weights removed**. Our “keep one of four” therefore requires a verified adapter rather than passing `1:4` blindly. Pool & Yu also uses a zero-count convention. Assert mask cardinalities in every implementation.

The inspected RIA implementation contains a hard-coded permutation device; make it configurable and verify unchanged numerical behavior. This is a portability edit, not evidence that the algorithm intrinsically requires eight GPUs. SliceGPT officially supports OPT; a Qwen adapter must pass separate graph/function checks before being called a supported baseline.

Run two complementary comparisons:

1. **Algorithm isolation:** identical per-layer G, size vector, precision, calibration and compensation; measure what grouping itself buys.
2. **Deployment frontier:** allow each method its appropriate graph/format, then match total memory or end-to-end latency/area at a fixed quality tolerance. Use measured discrete points or bracketed budgets; do not describe unmatched points as exact matches.

Also report compression cost. A method that marginally improves quality after much longer optimization is a different tradeoff, not an unconditional winner.

## 6. Reproduction and evaluation protocol

### 6.1 First reproduce each paper's protocol

Pin repository commits, checkpoint revisions, tokenizer, dataset revision, context length, calibration sampling, sparse-layer list, sparsity allocation and perplexity denominator. Save an environment lock and hardware manifest. No particular ranking is a pass condition.

Published OPT-125M anchors, **from different protocols**, are:

| Source | Dense WikiText-2 PPL | Wanda | SparseGPT | Notes |
| --- | --- | --- | --- | --- |
| SparseGPT Table 1 | 27.66 | — | 36.85 | 50% unstructured sparsity; magnitude 193 in that table |
| Wanda Appendix B, Table 10 | 27.66 | 38.96 | 37.07 | 50% unstructured sparsity; magnitude approximately 7,000 in that table |

Do not combine the magnitude result from one table with another paper's sparsity allocation/harness. Small evaluation differences can matter. If exact artifacts are available, initially target dense PPL within 1% relative and compressed PPL within 3% relative of the appropriate reported protocol. Diagnose larger discrepancies and report irreducible differences; never tune on the published number until the ranking looks right.

After reproduction, run all main comparisons in a common harness. Preserve official settings as a separate reproduction track. A result in which magnitude beats Wanda is a diagnostic observation, not automatically an implementation bug or a failed project.

### 6.2 Data separation and layer processing

- **Calibration:** unlabeled training data; initial LM default 128 × 2,048 C4 tokens where the model supports that context. Log document IDs, offsets and hashes.
- **Development:** a disjoint training/development subset for scores, damping, budgets and search hyperparameters.
- **Final evaluation:** fixed WikiText-2 test and a held-out C4 subset. Respect document boundaries or explicitly document concatenation. Record exactly which tokens contribute to loss and weight losses by token count.
- **Tasks:** a locked small set such as PIQA, HellaSwag, WinoGrande and ARC-e for core runs; expand only for the paper. Pin harness/task versions, prompt templates, shot count, batch policy and any normalization.
- **Vision:** unlabeled ImageNet train for calibration/development; locked validation evaluation as specified above.

In the main sequential local reconstruction implementation, use inputs from the already compressed prefix and target `W_original X_current` at each linear layer. Log which sublayers share cached inputs and when statistics are refreshed. A dense-teacher-target variant is a separate ablation. Preserve each official baseline's processing protocol for its reproduction track and document harmonization for the common comparison.

Never reuse hooks/statistics from another model state accidentally. Assert tensor orientation, dimensions, layer coverage, mask counts, dtype and finite outputs before expensive runs.

### 6.3 Staged experiment matrix

| Stage | Scope | Purpose |
| --- | --- | --- |
| Debug | Synthetic matrices and OPT-125M, one seed, short inputs | Correctness, memory, throughput and data plumbing; not publishable quality estimates |
| Development | OPT-125M; ρ about `{0.75, 0.5, 0.25}`; feasible α 2/4, α 8 only as a targeted sensitivity | Select one scoring/grouping/compensation pipeline; screen strong baselines |
| Confirmatory core | OPT-125M and OPT-1.3B, three locked operating budgets, five calibration seeds for the primary comparisons | Quality–cost and uncertainty; avoid running every ablation on every model |
| Professor question | ConvNeXt-B/DeiT-B matched protocol, three budgets; pilot one calibration seed, confirm with at least three | Test the architecture premise and its limitations |
| Modern-model check | One Qwen-family model after adapter validation | Detect OPT-specific results; three seeds for key comparisons if resources permit |
| Paper extension | At least one modern 7B/8B model, PermLLM, expanded tasks and validated hardware costs | Establish practical scale and current-baseline relevance |

Increase repetitions based on a preregistered precision/power target and measured pilot variance, not whether significance has appeared. Three or five calibration seeds are a starting allocation, not a guarantee of statistical power.

### 6.4 Statistical reporting

Use paired calibration seeds and identical final examples across methods. Compute LM differences in token-weighted NLL first, then convert to perplexity. For fixed-checkpoint evaluation uncertainty, bootstrap documents or predefined contiguous blocks rather than individual correlated tokens. For vision/tasks, use paired examples; clustering may be needed for related examples.

Calibration-seed variation and evaluation-sample uncertainty are different. Report both; a hierarchical bootstrap is acceptable if the resampling unit and assumptions are documented. Do not treat windows from one checkpoint as independent compression runs. Report effect sizes, intervals, all locked budgets and failures. Control multiple comparisons for confirmatory families; label other analyses exploratory.

Save all results, including dominated configurations, numerical failures and timeouts. A Pareto frontier is a selected subset, not evidence that every configuration wins. Validation selects final configurations before test evaluation.

## 7. Hardware: what must be built and what can be claimed

### 7.1 What the original design already answers

Kung et al. §4.2 and Figures 7–11 describe modified **MX cells** that select one of multiple input streams and forward the streams through the array. For α = 8, their bit-serial design supplies eight input bits per cycle to a cell; a parallel 8-bit representation of all eight streams would supply 64 bits. Bit-serial arithmetic, accumulation and interleaving affect throughput.

Thus, a cell does not receive α inputs for free. The original paper answers the basic mechanism; the open question for the professor is **which version and constraints should our Transformer design inherit?** The target is a modified systolic array. The same packed matrix cannot simply be handed to an unmodified TPU or ANE with guaranteed speedup.

### 7.2 Freeze an execution contract early

Record array rows/columns, arithmetic and accumulation widths, maximum fan-in, channel grouping granularity, selector encoding, SRAM capacity/banks/ports, DRAM and SRAM bandwidth, routing topology, weight-load schedule, partial-sum storage, buffering and clock target.

Choose one defensible precision/design first. An FP16 analytical study is acceptable as an explicitly modeled course result. If using the original INT8/bit-serial design or INT8 RTL for paper-level area/performance, evaluate all relevant compressed models at that precision, including activation quantization and calibration. Do not combine FP16 quality with INT8 hardware costs without this bridge.

Use three models of increasing fidelity:

1. A packed reference executor that verifies selectors and accumulation against the masked/compensated dense operator.
2. A trace-driven tile/cycle scheduler that accounts for real input availability, memory service, dependencies and bubbles.
3. A small RTL cell/array or equivalent independently validated implementation for mux timing, routing feasibility and traffic behavior. Synthesize using an identified technology library, or report a bounded parametric estimate if no library is available.

SCALE-Sim can validate a compatible **dense** mapping. Agreement with it does not validate the new MX input network. Agreement between our own closed-form formula and simulator is a consistency check, not independent hardware evidence.

### 7.3 Cost accounting

For fixed-width α-capable slots, a first storage estimate is

```
packed_bits ≈ m G [weight_bits + ceil(log2(alpha)) + optional_valid_bit]
              + group_channel_map_bits + padding/alignment.
```

Charge the channel map at each required storage/tiling scope. If a different variable-width or compressed format is used, describe its decoder and actual layout. Bias, head, embedding and KV-cache costs do not disappear. Higher U by itself does not shrink allocated bytes.

All original input channels may still be needed after combining. G falls, but total unique activation bytes need not fall; SRAM ports, bank conflicts, local fan-out and wiring can dominate. Distinguish reuse that reduces DRAM traffic from delivery bandwidth inside the array.

Compute, weight delivery and activation delivery provide separate latency lower bounds. Their maximum is a roofline-style bound only when overlap is feasible. Use the schedule for actual modeled latency; include fill/drain, partial sums, load stalls and dependencies. Double buffering does not justify zero loading overhead unless bandwidth and capacity support it.

Report both a fixed-MAC-count design and a fixed-total-area comparison. Muxes/storage/routing can reduce the feasible PE count or clock at fixed area. Cycle savings are not time savings when clock changes. Avoid treating fewer weight tiles as fewer fabricated PEs on a fixed chip.

### 7.4 End-to-end scope

Evaluate prefill lengths 128, 512 and 2,048, and decode batch sizes 1, 8 and 32 at fixed, stated KV-cache lengths. Include attention QK/AV, softmax, normalization, residuals, embeddings/LM head, KV traffic and any permutation/gather overhead. Methods changing the graph, such as SliceGPT, need their own actual shapes and affected costs.

Show the compressible fraction of baseline time and the resulting Amdahl bound. Present sensitivity to α, bandwidth, SRAM size, clock degradation and selector overhead. Include break-even plots, even when no beneficial region is found.

Energy is optional until technology-specific operation/memory costs are justified. Label modeled energy and distinguish it from measured board or silicon energy. GPU dense-masked timings are neither measurements of the MX accelerator nor proof that the format is slow on its intended hardware.

## 8. Gates, stop conditions and deliverables

| Gate | Required evidence | Action if unmet |
| --- | --- | --- |
| G0: provenance and correctness | Environment/data/checkpoint manifest; support/count assertions; packed executor equals compressed dense reference; tests for non-divisible tiles, zero columns and extreme budgets | Fix before model sweeps; old scripts alone are not a reproducible artifact |
| G1: baseline reproduction | Dense/Wanda/SparseGPT OPT-125M under pinned official protocols; discrepancies explained | Diagnose tokenizer, data, hooks, orientation and allocation; do not require a preferred ranking |
| G2: novelty and feasibility | RIA + compensated channel deletion + SliceGPT comparison; explicit grouping budget; early activation-bandwidth/area bound; critical primary papers read | Stop claiming a new grouping method if RIA accounts for the gain; pivot before expensive scaling |
| G3: professor's mechanism question | Matched-task CNN/Transformer comparison and held-out selection/reconstruction diagnostics | Report the premise as unsupported if necessary; a universal explanation remains unavailable |
| G4: reproducible quality–cost result | Locked comparisons, seeds, intervals, practical quality tolerance and compression-time reporting | Treat uncertain effects as inconclusive; narrow models/claims instead of cherry-picking |
| G5: deployment and paper readiness | Validated input scheduling, precision match, area/clock sensitivity, modern-model evidence and independent artifact reproduction | Course simulation result may still be valid; withhold deployment/generalization claims and postpone paper submission |

G0–G2 precede scaling. Begin the bandwidth lower bound during G1, so an infeasible input-delivery design is discovered immediately. G3 and hardware development can proceed concurrently as team work once correctness is established.

## 9. Resources and how to request them

### 9.1 What is available and what is missing

Observed locally: RTX 3060 Laptop GPU with 6,144 MiB VRAM and approximately 32 GB system RAM. The original global environment has PyTorch `2.3.1+cpu`; a separate validation environment now has working PyTorch `2.3.1+cu121` and the required datasets stack. Official OPT-125M reproduction and common-harness development runs execute on this GPU. Public ImageNet-V2 assets are available for a qualified exploration. No remote GPU allocation, cloud budget, original toy checkpoint, standard ImageNet access or professor-provided RTL has been confirmed.

Use a separate environment when installing a CUDA-enabled stack; preserve the current environment. Do not rerun the historical training script unchanged: it hardcodes paths, loads unrelated datasets and includes another proposal's stages.

| Resource tier | Suggested resources | Work enabled |
| --- | --- | --- |
| Local validation | Existing 6 GB GPU with the working separate CUDA environment | Synthetic correctness, packed executor, complete OPT-125M evaluations, grouped compensation and vision exploration; measured results are in the execution report |
| Core study, preferred request | One NVIDIA 24–48 GB GPU, 64 GB host RAM, 100–200 GB working SSD, persistent Linux environment | OPT-125M/1.3B, small modern LM, sequential calibration/compensation and vision pilots |
| Paper scaling | Prefer one 48/80 GB GPU; optional additional allocation for published PermLLM settings | Modern 7B/8B comparison, longer evaluations and heavier compensation |
| Vision data | Authorized ImageNet train/validation access and separate storage allocation | The controlled CNN/Transformer comparison; full dataset storage can exceed 200 GB |
| Hardware | Prior RTL/design notes, tool/library access or open synthesis flow | Cell/array validation, mux/routing area and timing; an FPGA is optional unless the target venue requires it |

A 7B model may fit a carefully streamed/offloaded 24 GB workflow, but this must be demonstrated for the selected method. Do not commit to it from weight size alone. No 70B model, multi-node training or new pretraining is needed for the initial research question.

### 9.2 Memory and time estimates must be measured

FP16 weights alone cost approximately `2P` bytes: 0.25 GB for 125M, 2.6 GB for 1.3B and 14 GB for 7B parameters. Activations, original/compressed copies, factors and solver workspaces add to this.

Examples of extra storage:

- An FP16 activation buffer for 128 × 2,048 tokens × width 4,096 is about 2.15 GB; streaming reduces residency.
- A single FP32 covariance matrix costs `4 n²` bytes: about 36 MiB at n=3,072; 256 MiB at n=8,192; 462 MiB at n=11,008. Factorization and temporary copies can multiply that cost.
- Exact row-wise compensation and several models resident at once require additional memory; benchmark these separately.

For moderate deletion, benchmark an equivalent removed-support formulation before requesting larger hardware. With A = H + lambda I, C = A^-1 and deleted indices R, the constrained quadratic update is delta = -C[:,R] solve(C[R,R], w_R), followed by w + delta. The ridge penalty on deleted coefficients is constant, so this matches the anchored retained-support objective. It replaces many large retained-support factorizations with smaller deleted-support solves after a shared inverse/factor preparation. The [independent CPU check](./validation/check_dual_ls_identity.py) matches augmented rectangular least squares in 90 small float64 cases, including rank-deficient inputs; [the result](./validation/results/dual_ls_identity.json) records maximum coefficient error about 1.37e-13. This is a standard quadratic identity, not a new algorithm, an implemented GPU speedup or a proof of FP32 stability. The frozen phase-3 model runs continue to use the original solver. Validate conditioning and full-model parity before adopting this formulation for scaling.

Historical initial **allocation envelopes, not measured requirements**. The local pilot now supplies actual per-run timings in the execution report; do not request this old pilot envelope automatically:

| Allocation | Proposed GPU-hours | Release condition |
| --- | --- | --- |
| Pilot | 8–16 | Measure one reproduction, one compression/evaluation and peak memory |
| Core after G2 | Additional 60–120 | Replace this envelope with measured per-run costs and actual team schedule |
| Paper extension | Additional 150–300 initially | Rebudget after 7B/vision/PermLLM pilot; published PermLLM reports a four-A100 configuration, which is a separate resource tier |

Forecast using `sum_runs(calibration + grouping + compensation + evaluation time) × 1.3`, recording device type, device count, CPU time and storage. GPU-hours are device-hours, not elapsed hours on a multi-GPU job. Cloud cost equals those hours times an explicitly approved rate plus storage/transfer. No paid job should be launched before the user approves that concrete budget.

## 10. Calendar and suggested four-person responsibilities

The user subsequently prioritized direct validation and deferred assignments. This calendar and the roles below remain historical planning material; they are not active assignments.

The following calendar starts on **9 November 2026** as a planning assumption. It is not a statement of Canvas deadlines. Confirm presentation/report dates and weekly hours before assigning people.

| Dates | Work and review output |
| --- | --- |
| Nov 9–11 | Environment/provenance; critical-source reading; professor brief; OPT-125M baseline pilot; first input-bandwidth lower bound |
| Nov 12–15 | Exact-budget grouping, packed executor, G0/G1 evidence, resource/time measurements and adapted RIA smoke test |
| Nov 16–22 | Strong baselines, matched grouping controls, G2 decision, ImageNet/vision pilot and hardware execution contract |
| Nov 23–29 | Lock confirmatory protocol; main selected runs, vision comparison and trace validation; reduce capacity around Thanksgiving |
| Nov 30–Dec 6 | Seeded results, uncertainty analysis, complete demonstration, draft report and internal reproduction |
| Dec 7 onward | Only if Canvas permits: finish course deliverables and begin the separately scoped paper extension |

For actual deadline D: freeze method choices around D−10 days, stop new expensive experiments around D−7, and freeze figures/rehearse around D−3. If the course ends earlier, cut optional α sweeps, extra models and fine-tuning extensions before cutting the strong-baseline comparison or the professor's central question. A smaller honest study is preferable to unsupported breadth.

Suggested roles, to be assigned by availability rather than inferred from the original name order:

| Role | Primary ownership | Required cross-review |
| --- | --- | --- |
| R1: reproduction and compression | Environment, official baselines, calibration and fixed-mask compensation | R4 checks evaluation leakage and metric definitions |
| R2: grouping and prior algorithms | Exact budgets, RIA/Pool adapters, optimization oracle and search-time measurements | R1 checks support and orientation; R3 checks feasible routing constraints |
| R3: execution and hardware | Packed format/executor, traffic scheduler, RTL or synthesis study and cost frontier | R2 checks groups/selectors; another member reproduces reference traces |
| R4: evaluation and explanation | CNN/Transformer protocol, statistics, claims-to-evidence table and integration of writing | R1/R2 review interventions and baseline parity |

All four contribute to writing and review a result outside their own implementation. Keep a weekly run ledger and contribution record. Work in week-sized deliverables; do not postpone all writing or hardware validation until the end.

After the course, reserve a conditional 8–12-week paper phase for modern 7B/8B models, full nearest-prior comparisons, stronger mechanism tests, independent hardware validation and artifact reproduction. Select a venue after seeing which contribution survives. A systems/ML workshop or characterization paper has a different evidence bar from an ASPLOS/MICRO/HPCA architecture paper; no submission deadline or acceptance is assumed here.

## 11. Professor discussion brief

The following is a prepared agenda, **not a sent message**:

> We have exploratory toy-model results, but have not yet established that Transformers tolerate column combining better than CNNs. We propose a common-task ConvNeXt/DeiT comparison and a same-family OPT scale study. Our working explanation separates low-energy conflict removal from conditional reconstruction of deleted contributions. We will test both on held-out inputs and include RIA/PermLLM as prior channel-permutation work.
>
> We read the 2019 MX-cell design: multiple input streams are forwarded, with bit-serial arithmetic reducing per-cycle bus width. We would like to align a Transformer execution contract with the intended precision, input-delivery network and resource constraints before claiming speedup.

Concrete questions for the meeting:

1. What observation motivated “Transformer better than CNN”: our toy result, a separate experiment, or a hypothesis? Which metric and compression budget should be compared?
2. Are there published or unpublished Transformer/LLM extensions in the group, and which prior code/results can be shared?
3. Should we inherit the bit-serial INT8 MX design, or study a different parallel arithmetic/input network? Which SRAM ports, array dimensions and area/clock target are realistic?
4. Can we access design RTL, synthesis libraries, FPGA resources and a 24–48 GB GPU allocation? Is an explicitly modeled demonstration sufficient for the course?
5. Which part is most scientifically valuable if the initial premise fails: the mechanism study, a hardware break-even result, or a new constrained grouping method?

Canvas deadlines and team availability should be confirmed separately; they should not consume the technical meeting.

## 12. Paper, demonstration and evidence map

### 12.1 Report/paper structure

1. Problem and deployment constraints; state the actual supported claim.
2. Closest prior work: column combining, post-training pruning, channel permutation and structured deployment.
3. Formal representation and local selection/reconstruction analysis.
4. Grouping/compensation method and complexity, if it adds a demonstrated contribution.
5. Execution design and independently checked cost assumptions.
6. Reproduction, quality–cost frontiers and compression overhead.
7. Controlled mechanism and CNN/Transformer experiments.
8. Limitations, break-even conditions and reproducibility.

### 12.2 Claims-to-evidence contract

| Possible paper statement | Minimum evidence before writing it as a result |
| --- | --- |
| “Useful compression without gradient retraining” | Calibration definition, optimizer/update disclosure, quality tolerance and untouched final evaluation |
| “Transformer more tolerant in our setting” | Matched vision comparison with uncertainty and stated training/operator confounds |
| “Conditional redundancy explains compensation” | Fixed-support intervention plus held-out prediction; not training-error reduction alone |
| “Grouping improves on prior methods” | RIA and relevant permutation comparisons under matched constraints and preprocessing budgets |
| “Smaller/faster deployment” | Packed bytes, actual schedule, selector/input costs and clock/area normalization |
| “Practical for current LLMs” | Modern 7B/8B evidence and method runtime/memory on disclosed hardware |
| “First” or “novel” | A current, documented literature and citation-chain audit plus professor consultation; keyword absence is insufficient |

### 12.3 Demonstration and reproducibility package

Build a command-line pipeline that reads a frozen configuration and emits compressed values, selectors, group maps, a manifest, quality results and a hardware trace. A small viewer should show original versus packed masks and measured/modelled operating points with source run IDs. Precomputed results must be labeled; a slider is not a new online experiment.

The live correctness demo compares the packed executor with the corresponding masked/compensated dense matrix product. Display precision/tolerance and include a nontrivial selector case. Keep quality loss relative to the original dense model as a separate metric.

Each run records model/data/code revisions, all seeds, calibration IDs, G and size vector per layer, alpha, scores, damping/compensation, precision, hardware configuration, compression time, peak memory, evaluation settings and failures. Produce figures from the complete run ledger. Have another teammate reproduce one result from a clean environment before calling the artifact reproducible.

### 12.4 Pivots and completion criteria

- If RIA matches the method, retain it as the baseline and seek a justified routing/latency constraint or explanatory contribution; do not rename known permutation search.
- If Transformers are not more tolerant, report that result and characterize conditions across networks. Do not force an architecture narrative.
- If covariance compensation overfits, reduce solver complexity or strengthen calibration; report held-out harm and compression cost.
- If input delivery removes speedup, report the break-even design requirements and avoid accelerator-efficiency claims. A different sparse/dense deployment may be the appropriate direction.
- If no contribution survives strong baselines and current literature, finish an honest course report and reassess the paper rather than treating publication as inevitable.

The research is complete only after evidence supports a bounded claim and a reproducible artifact. The local pilot now includes completed G0/G1 checks and 34 successful model runs; its gate decisions and limitations are documented in the [validation report](./validation/VALIDATION_REPORT.md). Course dates, later resource allocation and the hardware contract remain open inputs. Do not infer paper readiness from completion of this plan or a successful baseline reproduction.

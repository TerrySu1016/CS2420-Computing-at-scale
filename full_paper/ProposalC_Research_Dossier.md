# One-Shot Column Combining: Packing Pruned Transformers onto Systolic Arrays

**Research dossier and project plan** · CS 2420 (Computing at Scale), Group 5 · Terry Su, Simon Kang, Kyle Wang, Mark Hu
Compiled 2026-11-08. Proposal C remains a research idea: its scientific premise, novelty, execution design and publication path are not yet confirmed.

> **Subsequent execution:** New pretrained-model experiments, strong baselines, mathematical checks and measured GPU requirements are documented in the [validation report](./validation/VALIDATION_REPORT.md). The original 31 records below remain historical exploratory data; they are not merged with the new validation results.

> **2026-11-08 audit update: read the latest plan first.** The [research plan](./ProposalC_Research_Plan.md) and [literature/evidence audit](./ProposalC_Literature_and_Evidence_Audit.md) supersede this document's provisional execution plan, novelty claims, gates and resource estimates. The historical experiments below are exploratory; the original code and 31 raw records are preserved. In particular, CNNs can also support post-training pruning; RIA and PermLLM are critical prior work; the CC frontier utilization is 50.15%-86.60%; and gamma bisection does not guarantee a column budget. Detailed corrections and remaining source-verification gaps are documented in the audit.

---

## 0. Overview

- **Problem:** Under the weight-stationary systolic-array model used here, with dense mapping and no zero skipping, zero weights still occupy weight slots. Unstructured pruning alone does not reduce mapped weight tiles. Sparse support on an actual chip requires separate verification.
- **Existing method:** The 2019 column-combining work from Professor Kung and colleagues packs sparse columns together, retaining only one weight at a collision. That paper uses repeated retraining for a particular CNN design. It does not prove that CNNs require retraining or that Transformers are better suited to the method.
- **Proposed work:** Apply column combining to Transformer linear layers in one pass without retraining. Resolve collisions using weight magnitude times input activation magnitude, as in Wanda-style scoring; then use least-squares compensation for removed contributions. Compare against structured pruning and N:M methods at matched hardware costs, including array columns and cycles.
- **Preliminary results on a 0.8M character model:** Some configurations outperform uncompensated channel pruning at similar aggregate column counts: CC reaches 3.95 bits/char at about 26.3% columns, versus 7.17 for channel pruning at about 27.4% (original model: 2.70). These are not strong-baseline experiments with exact per-layer matching. Four limitations remain:
  - The channel-pruning baseline lacks compensation and is weak;
  - Activation-based scoring gives mixed results;
  - Only one seed was tested;
  - At approximately 93% columns, channel pruning performs better.
- **Next steps:** Reproduce results on pretrained models such as OPT-125M, add compensation and strong baselines (SliceGPT and compensated structured pruning), implement cycle and area models, and run statistically controlled comparisons.
- **Key connection (Section 3.3):** Equal-sized column-combining groups correspond to permuted at-most-1:alpha sparsity, executed on a modified array with input selection and multiple-input delivery. Pool & Yu, RIA, and PermLLM already study channel permutation. Fixed-group comparisons must also match scoring, group size, budget, and compensation.

---

## 1. Project definition

### 1.1 One-sentence pitch

Study when calibration-based post-training column combining preserves Transformer quality, whether its tolerance differs from CNNs under controlled comparisons, and whether fewer packed weight slots yield net benefit after input-delivery and selector costs.

### 1.2 Course fit

The course requires a novel problem or approach, close ties to course material, a demonstrable system, and per-member contribution statements in the final report. The project is 35% of the grade, covering formulation, presentation, results and report.

| Course material | How the project uses it |
| --- | --- |
| Lec 2–3: weight-stationary systolic arrays, TPU, roofline | Hardware target and cost model (§8) |
| Lec 7: pruning, structured pruning, column combining, N:M | Core method and baselines |
| Lec 9: transformers | Target layers (QKV, O, FFN) |
| Lec 6: quantization | Extension: packing combined with INT8 weights |
| Lec 14: Apple Neural Engine, on-device LLMs | Motivation: edge accelerators without sparse tensor cores |

Lecture 7 presents the course's own conventions, which this document follows:
- A weight-stationary array stores one filter per row.
- Data rows enter from the bottom, skewed; dot products exit on the right.
- Column combining combines columns during training, and a conflict is resolved by keeping one weight.
- Each cell selects its input channel at runtime with a multiplexer.

### 1.3 Research questions

- **RQ1.** Without any retraining, how many systolic-array columns can column combining remove from transformer linear layers at a given quality loss?
- **RQ2.** Which weight should survive a conflict, and which columns should be grouped together? Compare magnitude, activation-aware (Wanda) and second-order (OBS/SparseGPT) criteria.
- **RQ3.** How much of the loss does one-shot least-squares compensation recover? It is applied after the mask and grouping are fixed, so it costs nothing in hardware.
- **RQ4.** After multiplexer, selector-storage and input-bandwidth overheads, what is the net cycle, energy and area benefit compared with what a hardware designer would actually deploy: structured pruning, N:M on sparse hardware, or the dense model?

---

## 2. Background

### 2.1 Why zeros waste a weight-stationary array

A linear layer computes `Y = W X`, where `W ∈ R^{d_out × d_in}` and `X ∈ R^{d_in × N}` holds N tokens.

In the course's weight-stationary array of size R × C:
- array row r holds output neuron (filter) r;
- array column c corresponds to input channel c;
- every cell holds one weight, zero or not.

A layer therefore needs `⌈d_out/R⌉ · ⌈d_in/C⌉` weight tiles regardless of sparsity. Unstructured pruning lowers the number of non-zeros but not the number of tiles, so array utilization equals weight density. We measured this on our toy model: at 25% density, 100% of array columns are still occupied.

### 2.2 Column combining (Kung, McDanel & Zhang, ASPLOS 2019)

How it works:
- Partition the input columns into groups of at most α (they used α = 8).
- Within each group, keep at most one non-zero per row. A row where two columns both have a non-zero is a conflict, resolved by pruning all but one weight.
- Each group becomes one physical column. Each cell stores its weight plus a small selector, and a multiplexer picks which of the group's input channels it multiplies.

They report about 4× higher array utilization on CNNs. They interleave pruning, combining and retraining, and also study a joint optimization during training (per the lecture slide, columns are combined during training).

### 2.3 One-shot LLM pruning

- **Wanda (Sun et al., ICLR 2024)** scores weight `W_rc` by `|W_rc| · ‖X_c‖₂`, comparing scores within each output row, with no retraining and no weight update. It supports unstructured and N:M sparsity.
- **SparseGPT (Frantar & Alistarh, ICML 2023)** prunes with second-order (OBS-style) saliency and updates the remaining weights to compensate.
- Neither changes how many systolic-array cells are occupied.

---

## 3. Formal problem

### 3.1 Notation

- `W ∈ R^{d_out×d_in}`: one linear layer (rows = outputs = array rows).
- `X ∈ R^{d_in×N}`: calibration activations entering the layer.
- `H = X Xᵀ ∈ R^{d_in×d_in}`: the layer Hessian proxy used by OBS and SparseGPT.
- `M ∈ {0,1}^{d_out×d_in}`: keep-mask.
- `𝒢 = {g_1, …, g_G}`: a partition of the input channels `{1, …, d_in}` into groups.
- `ρ = G / d_in`: **column ratio**, the fraction of array columns used. This is the primary hardware-cost axis.

### 3.2 Constraints and objective

Feasibility (packability):
- `|g| ≤ α` for every group;
- for every row r and group g: `Σ_{c ∈ g} M_rc ≤ 1`.

Layer-wise objective (the same reconstruction objective as SparseGPT, plus the packing constraint):

```
min_{M, 𝒢, W'}  ‖ W X − (M ⊙ W') X ‖_F²
s.t.  (M, 𝒢) feasible,  G ≤ G_target
```

Given a fixed `(M, 𝒢)`, the optimal unregularized `W'` decomposes by row into independent least-squares problems; §7.4 specifies a regularized estimator. Choosing `(M, 𝒢)` is a constrained partitioning problem. Use heuristics and certified small-instance references; the historical FlexTPU complexity claim requires checking the exact problem/reduction before transferring it to our formulation.

### 3.3 Key reframing: column combining is 1:α sparsity under a learned grouping

If every group has exactly α columns, the feasibility constraint says: within each group, each row keeps at most 1 of α weights. That is **at-most-1:α structured sparsity along a permuted (grouped) set of columns**, executed on a modified systolic array with per-cell input selection. This requires an input-delivery network and is not supported by an ordinary dense array without modification.

Consequences:

1. **The cleanest ablation.** "1:α with consecutive, fixed groups" (plain N:M-style grouping) versus "our optimized grouping" isolates the value of grouping.
2. **Related literature.** This connects us to Pool & Yu (2021), RIA (2024) and PermLLM (2025). Their relevance and verification status are detailed in the [audit](./ProposalC_Literature_and_Evidence_Audit.md).
3. **Variable group sizes.** Groups may contain fewer than α columns; their accuracy and routing costs need evaluation. Empty row/group slots are already allowed by an at-most-N constraint and are not a distinct novelty.

Exploratory comparison (toy model, one seed): fixed-group 1:4 Wanda reaches 4.10 bits/char at 25% density; CC-magnitude reaches 3.95 at 26.3% of the columns and 18.4% density. These configurations differ in score, group capacity, density and column count, and the N:M run was not executed in a packed format. This does not isolate a grouping benefit; use the matched controls in the new plan.

---

## 4. What we have done so far

### 4.1 Preliminary experiment: setup

| Item | Value |
| --- | --- |
| Model | Character-level transformer, 4 layers, width 128, 4 heads, context 64, RMSNorm, GELU MLP (4×), 820,864 parameters |
| Data | NLTK Gutenberg prose: Austen *Emma* and *Sense*, Chesterton *Brown*, Melville *Moby Dick*, Edgeworth *Parents*. 4.1M characters, 90/10 train/held-out split, 98-symbol vocabulary |
| Training | AdamW, lr 3e-3 cosine, batch 32, 1,500 steps, gradient clip 1.0, 1 seed |
| Dense quality | 2.697 bits/char on held-out text (uniform guessing = log₂98 ≈ 6.61) |
| Calibration | 32 held-out sequences × 64 chars (2,048 positions) for activation norms |
| Evaluation | 256 held-out sequences × 64 chars |
| Layers packed | qkv, o, fc1, fc2 in all 4 blocks. Embeddings and LM head untouched |
| Code | `prelim_code/train_char_transformer.py` (stage `base`), `prelim_code/cc_prelim.py`, JAX on CPU |

### 4.2 Algorithm as implemented

For each matrix, in input-column orientation:

1. **Score.** `S = |W|` (magnitude) or `S = |W| · ‖X_c‖₂` (activation-aware).
2. **Prune.** Per output row, keep the top fraction d0 ∈ {0.5, 0.25} of weights by S.
3. **Group greedily, densest column first.** A column may join a group with fewer than α = 8 members if its conflicts are at most γ × (its non-zero count), with γ ∈ {0.1, 0.25, 0.5, 1.0}.
   - Magnitude variant: pick the feasible group with the fewest conflicts.
   - Activation-aware variant: pick the group that loses the least importance, `Σ_conflicts min(S_owner, S_new)`.
   - Ties go to the denser result. If no group is feasible, open a new one.
4. **Resolve conflicts.** On every conflicting row, keep the weight with the highest S.
5. **Measure.** `ρ` = Σ groups·d_out / Σ d_in·d_out over all packed matrices; `utilization` = non-zeros / (groups·d_out); quality in bits/char.

**Baseline "structured"**: keep the top-k input channels by `‖W_{:,c}‖ · ‖X_c‖`, with k matched to the column-combining run's ρ. No compensation.

### 4.3 Results (all 31 runs in Appendix A)

**Unpacked methods** (all occupy 100% of the columns):

| Method | Density | Bits/char |
| --- | --- | --- |
| Dense | 100% | 2.697 |
| Unstructured, magnitude | 50% / 25% | 2.865 / 3.410 |
| Unstructured, Wanda score | 50% / 25% | 2.853 / 3.918 |
| N:M (Wanda score) | 2:4 / 1:4 | 3.032 / 4.100 |

**Pareto frontiers vs. column ratio ρ** (lower bits/char is better):

| ρ (columns used) | Best column combining | Variant (d0, γ) | Utilization | Structured at matched ρ |
| --- | --- | --- | --- | --- |
| 0.928 | 2.853 | act-aware (0.5, 0.1) | 54% | **2.759** |
| 0.858 | **2.865** | act-aware (0.5, 0.25) | 58% | 2.881 |
| 0.609 | **3.130** | act-aware (0.5, 0.5) | 73% | 4.061 |
| 0.528 | **3.176** | magnitude (0.5, 0.5) | 75% | — |
| 0.449 | **3.662** | magnitude (0.25, 0.25) | 50% | 5.101 (ρ = 0.460) |
| 0.263 | **3.950** | magnitude (0.25, 0.5) | 70% | 7.172 (ρ = 0.274) |
| 0.125 | **4.523** | magnitude (0.25, 1.0) | 87% | 7.044 |

### 4.4 What the preliminary data does and does not support (corrections included)

1. **Supported as exploratory comparisons.** Several selected CC configurations beat the recorded uncompensated channel-pruning baseline at approximately similar aggregate column ratios. The comparisons do not match every layer's budget and do not establish superiority over strong structured baselines.
2. **Correction to the slide.** At ρ ≈ 0.93, channel pruning is *better* (2.759 vs 2.853). Every column-combining run first prunes to at least 50% density, which costs quality at light budgets. A density sweep (d0 up to 0.9) is needed to trace the frontier near ρ = 1.
3. **Further correction after raw-data audit.** CC frontier utilization is **50.15%–86.60%**, not 50–99%. All CC configurations span 30.69%–99.16%; the 99.16% configuration is dominated. See the exact frontier in the [audit](./ProposalC_Literature_and_Evidence_Audit.md).
4. **"At every budget" is unsupported, including for the frontier near ρ ≈ 0.93.** Nor does every configuration win: activation-aware with d0 = 0.25, γ = 0.1 (ρ = 0.635, 3.954) is worse than channel pruning at ρ = 0.633 (3.905).
5. **Weak baseline.** One-shot channel pruning without compensation collapses below uniform guessing (> 6.61 bits/char) at ρ ≤ 0.27. A strong baseline must include least-squares compensation and SliceGPT (§9.4).
6. **Activation-aware scoring is mixed.** It helps at d0 = 0.5 and hurts at d0 = 0.25 in these recorded configurations. Unstructured Wanda at 25% is also worse than magnitude (3.918 vs 3.410). The cause has not been measured. Reproduce each official protocol, including allocation and evaluation; G1 must not require a preferred method ranking.
7. **Single seed, no error bars, toy scale.** These results show the direction, not evidence.
8. **The cost metric is a proxy.** ρ ignores tile rounding, multiplexer area, selector storage and input bandwidth. The simulator (§8) replaces it.

### 4.5 Literature search log for novelty

Several rounds of searches on 2026-10-27 combined "column combining", transformer, BERT, LLM, systolic, packing and one-shot pruning.
- **Found:** Kung'19 (CNN), Sparse-TPU (sparse matrix–vector multiply), FlexTPU and Mentha (systolic sparse packing), Lin et al. CANDAR 2023 (simulated-annealing column combining for CNNs on CPU), and structured or N:M systolic work.
- **Not found:** column combining applied one-shot to transformer or LLM weights with perplexity evaluation.

Searches are not exhaustive, so the claim must be phrased as "we are not aware of", and we should ask the teaching staff whether the group has unpublished follow-ups.

---

## 5. Related work and positioning

Status: ✓ = found and checked in our searches; ☐ = known background work, verify details before citing.

### 5.1 Closest works (the three on the proposal slide)

| Work | What it does | What it leaves open | Status |
| --- | --- | --- | --- |
| Kung, McDanel & Zhang, *Packing Sparse CNNs for Efficient Systolic Array Implementations: Column Combining Under Joint Optimization*, ASPLOS 2019 (arXiv 1811.04770) | Column combining with multiplexed cells; ~4× array utilization in its CNN study; pruning interleaved with retraining | Does not establish post-training Transformer behavior or prove retraining is necessary for CNNs | Relevant accessed text checked; see audit |
| He et al., *Sparse-TPU: Adapting Systolic Arrays for Sparse Matrices*, ICS 2020 | Offline column packing plus collision handling for sparse matrix–vector multiply | Packs a given matrix exactly; never chooses which weights to drop or trades accuracy | ✓ |
| Sun et al., *Wanda: A Simple and Effective Pruning Approach for LLMs*, ICLR 2024 | One-shot pruning with score \|w\|·‖x‖; unstructured and N:M | Its sparsity frees no systolic-array cells | ✓ |

### 5.2 Must-read and must-cite (expected reviewer questions)

| Work | Why it matters to us | Status |
| --- | --- | --- |
| Pool & Yu, *Channel Permutations for N:M Sparsity*, NeurIPS 2021 | Our method is 1:α under a learned grouping (§3.3); closest algorithmic idea | ☐ |
| Frantar & Alistarh, *SparseGPT*, ICML 2023; *Optimal Brain Compression*, NeurIPS 2022 | Second-order saliency and weight-update compensation; source of our compensation step | ☐ |
| Ashkboos et al., *SliceGPT*, ICLR 2024 | Strongest one-shot *structured* baseline: deletes rows and columns after a rotation, so it truly shrinks matrices | ☐ |
| An et al., *FLAP*, AAAI 2024; Ma et al., *LLM-Pruner*, NeurIPS 2023 | Structured LLM pruning baselines (FLAP is retraining-free with bias compensation) | ☐ |
| Yin et al., *OWL: Outlier Weighed Layerwise Sparsity*, ICML 2024 | Non-uniform per-layer budgets for one-shot pruning | ☐ |
| Mishra et al., *Accelerating Sparse Deep Neural Networks*, 2021 (NVIDIA 2:4) | The hardware alternative we compare against | ☐ |
| Dettmers et al., *LLM.int8()*, NeurIPS 2022 | Emergent activation outliers; explains why activation-aware scoring should matter more at scale | ☐ |
| FlexTPU (2022), Mentha (2022) | Systolic sparse packing; FlexTPU characterizes column merging as NP-complete | ✓ |
| Lin et al., CANDAR 2023 | Simulated-annealing column combining for CNNs on CPU; grouping heuristic to compare | ✓ |
| Guo et al., *Tile-Wise Sparsity*, SC 2020 | Sparsity patterns that accelerate on dense hardware without sparse support | ✓ |
| arXiv 2411.10285 (systolic-array-aware structured pruning) | Hardware-aware structured pruning for systolic arrays; confirm title and scope | ✓ found, ☐ read |
| Samajdar et al., *SCALE-Sim* | Open-source systolic-array simulator to validate our cycle model | ☐ |

### 5.3 Historical novelty proposals — superseded by the audit

1. **Setting.** A possible study of post-training column combining for Transformer linear layers; no firstness claim is established.
2. **Method.** Calibration-driven grouping and compensation are candidates to evaluate against RIA, Pool-style permutation and PermLLM, not established new contributions.
3. **Framing and evaluation.** The contribution must be demonstrated through controlled explanation and/or an improved quality–deployment-cost frontier, including input routing, selector and area/clock costs.

**Novelty risks.**
- Pool & Yu, RIA and PermLLM substantially overlap the grouping idea. Variable groups and hardware constraints need a demonstrated consequence; empty slots and a new name for permutation pruning do not establish novelty.
- An unpublished follow-up from Kung's group. Ask the staff early.

---

## 6. Hypotheses and success criteria

Each hypothesis has a test and a pre-stated outcome that counts as failure. The thresholds are our choices; fix them before running the big experiments.

**Historical table below:** use the revised hypotheses and gates in the [research plan](./ProposalC_Research_Plan.md), which add the CNN/Transformer comparison, RIA controls, practical effect sizes and inconclusive outcomes.

| ID | Hypothesis | Test | Counts as failure if |
| --- | --- | --- | --- |
| H1 | At equal ρ ∈ {0.75, 0.5, 0.375}, column combining + compensation has lower WikiText-2 perplexity than the strongest structured baseline (channel pruning + LS, SliceGPT) | OPT-125M/350M/1.3B, Qwen2.5-0.5B; 5 calibration seeds; paired comparison | No significant win at ρ ≤ 0.5 on at least 3 of 4 models |
| H2 | Activation-aware or OBS scoring beats magnitude at equal ρ, and the gap grows with model size and activation-outlier ratio | Same grid; correlate gap with max/median channel-norm ratio | Gap ≤ noise on all models |
| H3 | LS compensation recovers ≥ 50% of the gap between column combining and unstructured pruning at the same density | With vs. without compensation | Recovers < 25% |
| H4 | Optimized grouping beats fixed consecutive grouping (1:α N:M-style) at equal ρ; greedy is within 5% of ILP-optimal lost importance on small instances | Grouping ablation; ILP on 64–256-column sub-matrices | No gain over consecutive grouping |
| H5 | After overheads, simulated prefill cycles scale ≈ ρ and multiplexer area overhead per cell is modest, so net cycle × area improves at ρ ≤ 0.5 | Simulator + synthesis or gate-count estimate | Overheads erase the benefit at ρ = 0.5 |

Negative results may support a carefully scoped contribution, but do not guarantee a publishable paper. Reassess the contribution and evidence using the new plan's pivot criteria.

---

## 7. Method to build (full pipeline)

### 7.1 Pipeline per layer, processed sequentially through the network

```
for each transformer block l = 1..L:
    collect X_l on calibration data, using the already-compressed blocks 1..l-1  (sequential, as in SparseGPT)
    for each linear layer W in block l (q, k, v, o, fc1/gate/up, fc2/down):
        S      = score(W, X)                 # |W|, |W|·‖X_c‖, or W²/[H⁻¹]_cc
        M0     = prune(S, d0)                # per-row top-d0 (d0 chosen by budget search)
        𝒢, M   = group_and_resolve(M0, S, α, budget=G_target)
        W'     = compensate(W, M, H, λ)      # row-wise LS; mask unchanged
        replace W by M ⊙ W'
```

Ablate: sequential inputs (compressed) vs. inputs from the dense model.

### 7.2 Scores

- **Magnitude:** `|W_rc|`.
- **Activation-aware (Wanda):** `|W_rc| · ‖X_c‖₂`. Worked example: a weight of 0.3 on an input with norm 3.74 outranks a weight of 0.8 on an input with norm 0.245. Removing the first changes outputs by 0.6, −0.9, 0.3; removing the second by only 0.08, −0.16, 0.08.
- **Second-order (OBS / SparseGPT):** `W_rc² / [H⁻¹]_cc`, with damped `H = X Xᵀ + λI`.

### 7.3 Grouping algorithms (RQ2 and H4)

| Variant | Description | Role |
| --- | --- | --- |
| Consecutive | Groups {1..α}, {α+1..2α}, …; within each row keep the top-1 by score | Baseline: 1:α N:M-style |
| Random | Random partition into α-groups | Sanity lower bound |
| Greedy count (Kung'19-style) | Densest first; join the group with fewest conflicts | Prior-work baseline |
| Greedy importance (ours) | Densest first; join the group minimizing lost score | Main method |
| Local search | Start from greedy; pairwise column swaps between groups while lost score decreases | Cheap improvement |
| Simulated annealing | As in Lin et al. 2023 | Stronger heuristic |
| ILP (small instances) | Start with 16/24 input columns and α = 2/4; record solver bounds and timeouts | Measures a certified surrogate-objective gap when tractable |

**Budget mode (corrected).** Specify `G_target` and a feasible group-size vector directly; optimize with capacity-preserving assignments/swaps. The current greedy algorithm is not monotone in γ, so bisection cannot guarantee `G_target`. The [audit](./ProposalC_Literature_and_Evidence_Audit.md) gives a reproducible counterexample. Start from d0 = 1; treat prepruning as an ablation.

**Per-layer budgets.** Compare uniform ρ against sensitivity-weighted allocation: measure each layer's loss increase at a few ρ values, then allocate columns greedily under a global budget (OWL-like).

**Engineering.** The prototype loops in Python over groups and is O(d_in · G · d_out). Vectorize the conflict computation as a matrix product of masks (`conflicts = M_colᵀ · occupancy`), or use Numba, before scaling to 3,072–4,864-wide matrices.

### 7.4 Mask-preserving compensation (RQ3)

For output row r with kept set `K_r = {c : M_rc = 1}`:

```
(H_{K_r K_r} + λ I) w'_{K_r} = H_{K_r, :} w_r + λ w_{K_r}, where H = X Xᵀ / T
```

This solves reconstruction with a penalty anchored to the original retained weights: `‖w_r X − w'_{K_r} X_{K_r}‖²/T + λ‖w'_{K_r} − w_{K_r}‖²`. Use a linear solve, not an explicit inverse. Omitting the RHS anchor term gives ridge toward zero, a different estimator. Only kept weights change, so the support/selectors remain feasible; precision and numerical range still require validation.

- **Damping:** use λ = 1% of mean(diag H), as in SparseGPT, and ablate it.
- **Cost:** OPT-125M fc2 has 768 rows with |K_r| ≈ 768 at 25% density, so independent exact compensation entails 768 solves of size 768 per layer. Runtime has not been measured. Use exact LS initially as a small-instance oracle and benchmark a fixed-mask scalable approximation separately.
- **Optional refinement:** alternate grouping and compensation, or use SparseGPT-style sequential OBS updates while resolving conflicts.

### 7.5 Optional extensions for the paper version

1. Column combining with INT8 or INT4 weight quantization (Lec 6): selector bits add `log₂α` bits per stored weight.
2. A short LoRA recovery fine-tune (a few hundred steps) as an upper reference, to show how much one-shot leaves on the table.
3. Combining output rows instead of input columns (the transposed mapping), or both.

---

## 8. Hardware cost model and simulator (RQ4 and H5)

**Historical analytical sketch:** the expression below is not a validated MX-array timing model. The [new plan](./ProposalC_Research_Plan.md) replaces it with an execution contract, trace validation and explicit input bandwidth, arithmetic, area and clock accounting. Double buffering hides loads only when memory bandwidth/capacity allow it.

### 8.1 Cycle model (weight-stationary, R × C array)

For a layer with `d_out` outputs, `G` physical columns and `N` tokens (one token per data row):

```
tiles  = ⌈d_out / R⌉ · ⌈G / C⌉
cycles ≈ tiles · (N + R + C − 2 + L_w)        L_w = weight-load cycles per tile (0 if double-buffered)
```

- **Dense:** G = d_in.
- **Prefill (large N):** cycles ∝ tiles, so speedup ≈ d_in / G = 1/ρ, up to tile rounding.
- **Decode (N = batch size, small):** weight loading dominates. Packing also cuts weight traffic, to `ρ · (b + ⌈log₂α⌉) / b` of dense for b-bit weights.

Report both regimes.

### 8.2 Overheads that must be modeled

| Overhead | Model | How to quantify |
| --- | --- | --- |
| Per-cell α:1 multiplexer (b-bit) | ≈ (α−1) 2:1 mux cells of width b | Gate-count estimate; optional Yosys synthesis with an open PDK |
| Selector storage | ⌈log₂α⌉ bits per stored weight | Memory footprint and weight-load traffic |
| Input bandwidth | A combined column must see the group's original channels | Kung'19 §4.2 uses MX selection/forwarding and bit-serial streams. Freeze the target precision and delivery network; include local ports, fan-out and serialization |
| Accumulator / output path | Unchanged: rows still accumulate one output each | — |

### 8.3 Simulator plan

- Python, tile-level and analytic, with an optional cycle-level mode for a small array (e.g., 8 × 8) that executes a packed tile and checks numerical equality with the dense product (correctness test).
- Validate the dense mode against SCALE-Sim, or against the analytic formula on the same GEMM shapes. Target ≤ 5% cycle difference.
- Energy (optional): per-operation energies from the literature (e.g., Horowitz, ISSCC 2014, 45 nm; verify numbers before use) for MACs, SRAM reads and data movement, plus multiplexer energy.
- Report per layer and end to end for prefill (N = 2,048) and decode (batch 1, 8, 32).
- State clearly that attention's activation-by-activation products (QKᵀ, AV) are unaffected, and report what fraction of total MACs they are.

---

## 9. Experimental protocol

### 9.1 Models

| Model | Purpose |
| --- | --- |
| OPT-125M | Development and all ablations |
| OPT-350M, OPT-1.3B | Scale trend (H2) |
| Qwen2.5-0.5B | Modern architecture (RMSNorm, SwiGLU, GQA) |
| Stretch: OPT-2.7B or Qwen2.5-1.5B | Paper version |

Pack every linear layer in every block; exclude embeddings and the LM head (state this).

### 9.2 Data and metrics (follow SparseGPT and Wanda conventions)

- **Calibration:** 128 segments × 2,048 tokens from the C4 training split, sampled by seed.
- **Primary metric:** WikiText-2 test perplexity, sequence length 2,048, non-overlapping windows.
- **Secondary metrics:**
  - C4 validation perplexity on a fixed subset;
  - zero-shot accuracy with lm-evaluation-harness (BoolQ, PIQA, HellaSwag, WinoGrande, ARC-e, ARC-c, OBQA);
  - bits/char only for the toy model.
- **Hardware metrics:** ρ, utilization, tiles, simulated cycles (prefill and decode), weight bytes including selector bits, multiplexer area estimate.
- **Cost of the method:** wall-clock time to compress each model on one GPU.

### 9.3 Budgets and grid

- ρ ∈ {0.875, 0.75, 0.625, 0.5, 0.375, 0.25} in budget mode, uniform per layer, plus non-uniform allocation for the best method.
- α ∈ {2, 4, 8, 16} (α = 8 is the default).
- Scores: magnitude, Wanda, OBS. Grouping: per §7.3. Compensation: on or off.

### 9.4 Baselines at matched cost

| Group | Baseline | Cost axis |
| --- | --- | --- |
| Reference | Dense | ρ = 1 |
| Unpacked sparse | Magnitude, Wanda, SparseGPT unstructured at density d | ρ = 1 on a dense array (quality reference only) |
| Sparse hardware | 2:4 and 1:4 (Wanda, SparseGPT) | ρ = 1 on a dense array; N/M on sparse-tensor-core hardware (flag it) |
| Structured (must be strong) | (a) activation-ranked input channels, no compensation (our prelim); (b) same + LS compensation; (c) SliceGPT; (d) FLAP | Same ρ |
| Column combining, prior style | Kung'19-style one-shot (magnitude, count grouping), consecutive 1:α grouping | Same ρ |
| Ours | Importance grouping + activation-aware or OBS conflicts + compensation (± per-layer allocation) | Same ρ |

For SliceGPT, match actual changed tensor shapes, total bytes and scheduled costs, including row and column changes. A slicing percentage is not equivalent to our input-column ratio. The baseline table above is historical; the new plan also requires RIA and an appropriate PermLLM comparison.

### 9.5 Statistics

- **Seeds:** 5 calibration seeds for OPT-125M and Qwen2.5-0.5B; 3 for larger models. Report mean ± 95% CI (t-distribution).
- **Paired comparisons:** compare methods at the same ρ using the same calibration seed. Test the difference with a paired t-test, or a paired bootstrap over evaluation windows for perplexity and over examples for zero-shot accuracy.
- **Multiple comparisons:** pre-declare the primary comparison (ours vs. the best structured baseline at ρ = 0.5) and treat the rest as secondary.
- **Pareto plots:** show every configuration, not only winners, and plot the frontier with confidence bands.
- **Reporting:** keep a results log with every run, including failed ones; no silent re-runs.

### 9.6 Compute estimate — pending pilot measurements

- Compression, evaluation and peak memory have not been benchmarked on the available hardware. Previous minute/day estimates are withdrawn.
- Request an initial 8–16 GPU-hour pilot allocation, then estimate the selected experiment matrix from measured times. See the [resource plan](./ProposalC_Research_Plan.md).
- Use a staged matrix, not the full Cartesian product of budgets, algorithms and seeds.

---

## 10. Validation gates (do these before trusting any result)

The table below is retained as planning history. Execute the revised G0–G5 in the [research plan](./ProposalC_Research_Plan.md); they require the professor's architecture comparison, strong prior algorithms and independent hardware evidence.

| Gate | When | Check | Pass criterion |
| --- | --- | --- | --- |
| G0 | Week 1 | Unit tests: packed matrix × X equals masked dense matrix × X (≤ 1e-5); every group satisfies at most one non-zero per row; ρ counted correctly; cycle-level simulator output matches dense GEMM | All pass |
| G1 | Week 1 | Reproduce dense, magnitude, Wanda and SparseGPT WikiText-2 perplexity for OPT-125M at 50% unstructured | Within ~3–5% of the papers' reported numbers (dense OPT-125M is ≈ 27.7; confirm against SparseGPT Table 1) |
| G2 | Week 2 | Column combining + compensation vs. structured + LS and SliceGPT at ρ = 0.5 on OPT-125M | Ours better beyond seed noise → continue. Otherwise pivot (§11) |
| G3 | Week 3 | Simulator dense mode vs. SCALE-Sim or analytic | ≤ 5% cycle difference |
| G4 | Week 3 | ILP vs. greedy on small instances | Optimality gap measured and reported (any value) |

---

## 11. Risks and pivots

| Risk | Signal | Pivot |
| --- | --- | --- |
| Column combining loses to strong structured baselines | G2 fails | (a) Add per-layer allocation and OBS scoring; (b) add a short LoRA recovery and compare at equal fine-tuning budget; (c) reframe as an analysis paper: when does one-shot packing beat slicing, as a function of model size and outliers |
| Grouping does not matter (H4 fails) | Consecutive grouping ≈ optimized | Focus on compensation and hardware; report that 1:α with multiplexers is the useful design point |
| Overheads erase gains (H5 fails) | Multiplexer or bandwidth cost too high at α = 8 | Sweep α; smaller α (2–4) may be the sweet spot; report the trade-off curve |
| Wanda anomaly persists on real models | G1 shows Wanda ≤ magnitude | Debug the scoring orientation (per-output comparison) before anything else |
| Compute shortage | Large models too slow | Restrict to ≤ 1.3B; prioritize seeds over model count |
| Unpublished overlap from Kung's group | Staff says so | Differentiate on one-shot LLM regime and evaluation, or adopt their framework and extend it |

---

## 12. Timeline

Dates assume weekly work from 2026-11-09. The course slides we have do not state the final presentation or report dates, so align these weeks with the dates on Canvas.

| Week | Dates | Deliverables | Gate |
| --- | --- | --- | --- |
| 1 | Nov 9–15 | PyTorch + Hugging Face pipeline on OPT-125M; reproduce dense, magnitude, Wanda, SparseGPT; port and vectorize column combining; unit tests; simulator skeleton | G0, G1 |
| 2 | Nov 16–22 | Budget-mode column combining; LS compensation; strong structured baselines (LS channel pruning, SliceGPT); first Pareto plot with 5 seeds | G2 |
| 3 | Nov 23–29 (Thanksgiving) | Grouping variants and ILP gap; OBS scoring; scale to OPT-350M, OPT-1.3B, Qwen2.5-0.5B; simulator overheads and decode mode | G3, G4 |
| 4 | Nov 30–Dec 6 | Full seeded runs; zero-shot evaluations; hardware tables; demo; report draft with every figure | — |
| 5 | Dec 7 onward | Final presentation and report; contribution statements; freeze code and results log | — |
| Paper extension | +4–8 weeks | Larger models, multiplexer synthesis, INT8 + packing, LoRA-recovery reference, related-work deep dive, submission | — |

---

## 13. Team roles (fill in names)

The course requires a contribution statement per member, so log ownership from day one.

| Role | Owns | Also reviews |
| --- | --- | --- |
| R1: Pruning and compensation | Scoring, pruning, LS compensation, SparseGPT and Wanda reproduction (G1) | R2's grouping correctness |
| R2: Grouping algorithms | Greedy, local search, annealing, ILP, budget mode, vectorization | R1's compensation math |
| R3: Hardware model | Cycle and energy model, multiplexer and bandwidth overheads, SCALE-Sim validation (G3), optional synthesis | Evaluation of hardware claims |
| R4: Evaluation, demo and writing | Eval harness, seeds and statistics, results log, structured baselines (SliceGPT, FLAP), demo, paper drafting | Every figure's numbers against the log |

---

## 14. From project to paper

### 14.1 Working titles

- *One-Shot Column Combining: Packing Pruned Transformers onto Systolic Arrays* (current)
- *Pruning That Shrinks the Array: Retraining-Free Column Combining for LLMs*

### 14.2 Abstract template (fill the brackets after experiments)

> Weight-stationary systolic arrays, used in TPUs and on-device neural engines, allocate a cell to every weight, so unstructured pruning saves no array time. Column combining packs sparse columns into shared array columns but has required iterative retraining and was shown only on CNNs. We present a one-shot column-combining method for transformer linear layers that groups columns and resolves conflicts using calibration statistics, then compensates removed weights with a mask-preserving least-squares update. On [models], at [ρ] of the original array columns, our method reaches [perplexity] versus [baseline perplexity] for the strongest structured alternative, and a simulated [×] reduction in prefill cycles after multiplexer overheads. We further show that column combining is equivalent to 1:α sparsity under a learned grouping and quantify the value of grouping over fixed N:M patterns.

### 14.3 Paper outline

1. Introduction: the zero-weight waste, the contributions (§5.3), a headline figure.
2. Background: weight-stationary arrays; column combining; one-shot LLM pruning.
3. Problem formulation: §3, including the 1:α equivalence.
4. Method: scores, grouping, budget mode, compensation, per-layer allocation.
5. Hardware model: cycles, overheads, simulator validation.
6. Experiments: setup, main Pareto results, zero-shot, scale trend, hardware results.
7. Ablations and analysis.
8. Limitations: attention products untouched, simulator not silicon, one-shot ceiling.
9. Related work.
10. Conclusion.

### 14.4 Claims-to-evidence map

| Claim | Evidence | Figure or table |
| --- | --- | --- |
| Unstructured pruning saves no array cells | ρ = 1 for every unpacked method | Fig. 1 (concept) + Table 1 |
| One-shot column combining beats strong structured pruning at equal columns | Pareto curves, 4 models, 95% CIs | Fig. 3 (main) |
| Calibration-driven scoring helps more at scale | Gap vs. model size and outlier ratio | Fig. 5 |
| Compensation recovers most of the gap | With vs. without | Table 3 |
| Grouping matters beyond fixed 1:α | Consecutive vs. optimized; ILP gap | Fig. 6, Table 4 |
| Net hardware benefit after overheads | Simulated cycles, bytes, multiplexer area | Fig. 4, Table 5 |
| Quality holds on downstream tasks | Zero-shot accuracy | Table 2 |

### 14.5 Figure and table list

- **Fig. 1:** concept: wasted cells, then packing (reuse the 4-to-2 column diagram).
- **Fig. 2:** pipeline.
- **Fig. 3:** perplexity vs. ρ, all methods, OPT-125M and Qwen2.5-0.5B.
- **Fig. 4:** perplexity vs. simulated cycles, with overheads.
- **Fig. 5:** scoring gain vs. model size.
- **Fig. 6:** grouping ablation and ILP gap.
- **Table 1:** main results at ρ ∈ {0.75, 0.5, 0.375}.
- **Table 2:** zero-shot accuracy.
- **Table 3:** compensation ablation.
- **Table 4:** α sweep.
- **Table 5:** hardware overheads.
- **Table 6:** compression wall-clock time.

---

## 15. Demonstrable system (course requirement)

1. **`ccpack` command-line tool.**
   - Input: `ccpack --model facebook/opt-125m --target-rho 0.5 --alpha 8 --score wanda --compensate`.
   - Output: a packed checkpoint (weights + selectors), a perplexity report and a simulator report.
2. **Interactive viewer.**
   - Pick a layer and see its packing grid (as in the 4-to-2 column diagram).
   - Sliders for ρ and α read from the precomputed sweep and show perplexity, utilization and simulated cycles live.
3. **Correctness demo.** A small cycle-level array executes a packed tile, and its output matches the corresponding masked/compensated dense operator. Quality loss relative to the original unpruned model is a separate measurement.

---

## 16. Reproducibility checklist

- [ ] Fixed seeds for calibration sampling, grouping tie-breaks and evaluation windows.
- [ ] Every run logged (config hash, git commit, metrics) in one results file; figures generated only from that file.
- [ ] Exact model revisions (Hugging Face commit IDs), dataset versions and library versions recorded.
- [ ] Unit tests (G0) run in CI on every commit.
- [ ] All baselines run in our own harness with the same calibration data, not copied from papers (copied numbers only as reproduction checks).
- [ ] Hardware model parameters (R, C, b, α, L_w, energy constants) listed in one config with sources.
- [ ] Limitations section written before results are in.

---

## 17. Questions to bring to the teaching staff

1. Has Professor Kung's group already applied column combining to transformers or LLMs, published or not?
2. For the hardware model, which array size and data width best represent the edge accelerators the course has in mind (e.g., ANE-like)?
3. We have checked the ASPLOS'19 MX/bit-serial input mechanism. Which arithmetic, input-delivery constraints and design artifacts should this Transformer study inherit?
4. Is a simulated cycle and area model sufficient as the "demonstrable system", or is a hardware prototype (e.g., FPGA or RTL) expected?
5. What are the final presentation and report dates and format?

---

## Appendix A. All 31 preliminary runs (toy model, 1 seed)

`ρ` = fraction of array columns used; `util` = non-zeros / occupied cells; quality in bits/char (dense 2.697, uniform guessing 6.61).

| Method | d0 | γ | Density | ρ | Util | Bits/char |
| --- | --- | --- | --- | --- | --- | --- |
| Dense | — | — | 1.000 | 1.000 | 1.000 | 2.697 |
| Unstructured, magnitude | 0.5 | — | 0.500 | 1.000 | 0.500 | 2.865 |
| Unstructured, Wanda | 0.5 | — | 0.500 | 1.000 | 0.500 | 2.853 |
| N:M 2:4 (Wanda) | — | — | 0.500 | 1.000 | 0.500 | 3.032 |
| Unstructured, magnitude | 0.25 | — | 0.250 | 1.000 | 0.250 | 3.410 |
| Unstructured, Wanda | 0.25 | — | 0.250 | 1.000 | 0.250 | 3.918 |
| N:M 1:4 (Wanda) | — | — | 0.250 | 1.000 | 0.250 | 4.100 |
| CC magnitude | 0.5 | 0.1 | 0.500 | 0.995 | 0.503 | 2.865 |
| CC activation-aware | 0.5 | 0.1 | 0.500 | 0.928 | 0.538 | 2.853 |
| Structured (matched) | — | — | 0.929 | 0.929 | 1.000 | 2.759 |
| CC magnitude | 0.5 | 0.25 | 0.497 | 0.954 | 0.521 | 2.866 |
| CC activation-aware | 0.5 | 0.25 | 0.496 | 0.858 | 0.577 | 2.865 |
| Structured (matched) | — | — | 0.859 | 0.859 | 1.000 | 2.881 |
| CC magnitude | 0.5 | 0.5 | 0.397 | 0.528 | 0.753 | 3.176 |
| CC activation-aware | 0.5 | 0.5 | 0.443 | 0.609 | 0.727 | 3.130 |
| Structured (matched) | — | — | 0.609 | 0.609 | 1.000 | 4.061 |
| CC magnitude | 0.5 | 1.0 | 0.124 | 0.125 | 0.992 | 5.106 |
| CC activation-aware | 0.5 | 1.0 | 0.117 | 0.125 | 0.937 | 5.379 |
| Structured (matched) | — | — | 0.125 | 0.125 | 1.000 | 7.044 |
| CC magnitude | 0.25 | 0.1 | 0.248 | 0.809 | 0.307 | 3.416 |
| CC activation-aware | 0.25 | 0.1 | 0.249 | 0.635 | 0.391 | 3.954 |
| Structured (matched) | — | — | 0.633 | 0.633 | 1.000 | 3.905 |
| CC magnitude | 0.25 | 0.25 | 0.225 | 0.449 | 0.502 | 3.662 |
| CC activation-aware | 0.25 | 0.25 | 0.237 | 0.459 | 0.517 | 4.168 |
| Structured (matched) | — | — | 0.460 | 0.460 | 1.000 | 5.101 |
| CC magnitude | 0.25 | 0.5 | 0.184 | 0.263 | 0.701 | 3.950 |
| CC activation-aware | 0.25 | 0.5 | 0.199 | 0.276 | 0.721 | 4.247 |
| Structured (matched) | — | — | 0.274 | 0.274 | 1.000 | 7.172 |
| CC magnitude | 0.25 | 1.0 | 0.108 | 0.125 | 0.866 | 4.523 |
| CC activation-aware | 0.25 | 1.0 | 0.090 | 0.125 | 0.717 | 4.776 |
| Structured (matched) | — | — | 0.125 | 0.125 | 1.000 | 7.044 |

Raw JSON: `prelim_code/cc_results.jsonl`. The prototype hard-codes sandbox paths (`/home/claude/...`); edit them before running. Train the model with `python train_char_transformer.py base`; ignore that file's other stages, which belong to a different proposal.

---

## Appendix B. Pseudocode

### B.1 Budget-mode importance-aware grouping

```
input: mask M (d_out × d_in), scores S, α, target groups G*
output: groups 𝒢, packed mask M'

function pack(M, S, α, γ):
    cols ← sort input columns by non-zero count, descending
    groups ← []                                   # each: members, occupancy (d_out bools), owner score (d_out)
    for c in cols:
        best ← argmin over groups g with |g| < α and conflicts(g, c) ≤ γ·nnz(c)
               of ( Σ_{rows r in conflict} min(owner_g[r], S[r,c]),  −|occupancy_g ∪ nz_c| )
        if best exists: add c to best; update occupancy and owner = max score per row
        else: open a new group {c}
    for each group g and row r: keep only the column in g with the highest S[r,·]
    return groups, M'

function budget_pack(M0, S, α, G*):
    choose a feasible group-size vector with exactly G* groups and maximum size α
    initialize a partition; improve it with capacity-preserving assignments/swaps
    select at most one survivor per row/group; return the partition and mask
    # Do not binary-search γ: the greedy pack() above is not monotone in γ.
```

### B.2 Mask-preserving least-squares compensation

```
H_raw ← X Xᵀ / T
λ ← η·mean(diag(H_raw))
for each output row r:
    K ← {c : M'[r,c] = 1}
    w'_K ← solve(H_raw[K,K] + λI, H_raw[K,:] · W[r,:]ᵀ + λW[r,K]ᵀ)
    W'[r,:] ← 0;  W'[r,K] ← w'_K
```

---

## Appendix C. Decision record

| Candidate | Why not chosen |
| --- | --- |
| A: stochastic rounding vs. quantizer-aware gradient inversion | Clear data, but the direction is crowded (Yue et al., USENIX Security 2023; Ovi et al., CVPRW 2023; an EPFL 2024 course project) |
| B: LoRA-swapped speculative-decoding drafters | Core idea already published (TaskSpec 2025; arXiv 2603.09527, 2026); our adapter-inheritance twist did not help on toy models |
| Delta-CFG | Core insight preempted by several 2026 papers, including GCBT (2×2 branch transform) |
| GroundedKV | Open gap, but no data, the standard citation metric cannot see the effect, and the 10% budget is infeasible for tiering |
| **C (chosen)** | Has data, an open gap as far as we searched, direct ties to Lec 2/3/7, and it is Professor Kung's own method |

---

## Appendix D. Glossary

- **Weight-stationary systolic array:** a grid of multiply-accumulate cells. Each cell holds one weight while data streams past (Lec 2–3).
- **ρ (packed slot ratio):** groups ÷ input channels per layer, aggregated by output rows. It is an unrounded representation proxy; lower ρ alone does not establish lower physical area or latency.
- **Utilization:** fraction of occupied cells that hold a non-zero weight.
- **Conflict:** two non-zeros in the same row within one group; only one can stay.
- **γ (conflict budget):** how many conflicts a column may cause when joining a group.
- **α:** maximum columns per group, which is also the multiplexer width.
- **Bits/char, perplexity:** language-model loss. Bits/char = mean −log₂ p(true next character); perplexity = 2^(bits per token).
- **One-shot:** compress once using a small calibration set, with no gradient training.

# When Does Post-Training Column Combining Pay Off on Systolic Arrays?

**Working manuscript, 9 November 2026. Not submission-ready.** Authorship and venue formatting remain to be agreed. The declared Phase 4 matrices and fresh-data check are complete; remaining publication limitations are stated in Section 7. The manuscript distinguishes measured standard-cell macros from unimplemented system costs.

## Abstract

Column combining packs row-dependent sparse supports onto fewer systolic columns, but its quality benefit must pay for input selection and delivery. We evaluate calibration-only combining with least-squares recovery against graph-consistent channel pruning, giving each method its own layer sensitivity and a common integer work budget. On two OPT checkpoints, we separate three-seed development frontiers from a frozen OPT-125M check using two new calibration seeds and 128 new documents. At a +10% PPL limit on both development datasets, the cheapest measured channel/CC choices require 4,404/4,404 block tiles on OPT-125M and 18,432/16,576 on OPT-350M. Fifteen full zero-shot task evaluations do not establish a CC-versus-channel accuracy winner. Under fixed operator allocations, larger maximum groups worsen quality. Open-tool synthesis and global-route timing of a 16-receiver FP16/FP32 broadcast macro show 4.34%, 5.86% and 10.16% added cell area for alpha 2, 4 and 8. The macro passes a separately declared 10 ns target; the original single-PE 5 ns failures remain reported. These measurements yield conditional break-even bounds, not achieved chip acceleration: memory supply and a complete array schedule remain unimplemented. The results identify a deployment boundary and a baseline-allocation confound rather than a universal advantage of Transformer column combining.

## 1. Introduction

Reducing the number of nonzero weights does not by itself reduce the cost of executing a language model. A systolic array schedules rectangular work, and irregular sparsity can leave idle processing elements or require additional input delivery. Column combining addresses this mismatch by packing several sparse input columns into one physical column. A packed cell stores one weight and selects the corresponding original activation. The representation offers row-dependent support, while conventional channel deletion removes the same input dimension from every output row.

This flexibility has a cost. Different cells in a packed column may request different original inputs, increasing the width or duration of input delivery. A comparison based only on retained weights omits this cost. A comparison against uniformly narrowed layers can also attribute the benefit of better layer allocation to the packing representation itself. Finally, a quality advantage at an unusable compression level does not establish a useful deployment point.

We therefore ask: **at a common language-quality requirement, how much execution work does compensated column combining save over a compensated, graph-consistent channel baseline, and how much hardware overhead can those savings support?** We study this question on OPT-125M and OPT-350M, with calibration-only pruning and recovery. We separate matched-work comparisons from measured same-quality frontiers, preserve failed budgets, and inspect a new document sample only after freezing the primary OPT-125M choices.

The intended contribution is an auditable quality/cost study. Channel permutation, analytical reconstruction, nonuniform sparsity allocation and mixed pruning are established ideas. Our mixed prototype is explicitly an adaptation of prior allocation frameworks. Its usefulness, and any stronger method claim, must be determined by comparison with both pure-method restrictions of the same candidate set. We do not assume that Transformers are inherently more compressible than CNNs, or that an ideal tile ratio is an end-to-end speedup.

## 2. Representation and recovery

### 2.1 Row-dependent column packing

Let a linear map have weights \(W\in\mathbb{R}^{m\times n}\) and inputs \(X\in\mathbb{R}^{n\times N}\). Partition the original input dimensions into \(g\) groups \(G_1,\ldots,G_g\), with \(|G_j|\leq\alpha\). Each output row retains at most one weight per group. Its output is

\[
\hat y_i=\sum_{j=1}^{g}v_{ij}\,x_{\pi_{ij}},\qquad \pi_{ij}\in G_j.
\]

The selector \(\pi_{ij}\) can differ between rows. A common retained-channel set is a special, more constrained support pattern. For a single projection and \(n\leq\alpha g\), some feasible partition can represent any shared support of \(g\) inputs: put one retained input in each group and distribute removed inputs among the remaining slots. This is a representation inclusion, not a guarantee that a heuristic finds the appropriate partition. It also does not establish whole-network dominance: narrowing an FFN removes rows of its first projection and columns of its second projection together, saving work in two matrices.

Moderate budgets use a mixture of groups and singletons rather than first forcing every matrix to 50% density. With \(\alpha=2\), the implementation forms RIA-derived pairs, ranks the cost of retaining only one member per output row, merges the selected pairs and splits the remaining pairs. The alpha-4/8 ablation extends a fixed full partition greedily to the exact requested group count. These are implementations of established grouping ideas, not globally optimal searches.

When alpha is only a maximum group size, a larger alpha also permits every smaller-alpha partition. At fixed group count, the representable function classes are therefore nested. A larger-alpha heuristic producing worse PPL does not demonstrate an intrinsic loss of representational capacity; it exposes the behavior of the tested partition/selection procedure. The physical macro can still cost more when provisioned for the wider input interface.

Group count, retained-value count, selector storage and scheduled tile count are different quantities. A group of size one needs no selector in an ideal compact encoding, while a physical implementation may reserve a fixed-width selector for every cell. We report compact encoding estimates separately from synthesized logic and from the dense-shaped tensors used for numerical model evaluation.

### 2.2 Anchored least-squares compensation

Write a row as a column vector \(w\), let \(S\) denote retained input dimensions and \(D\) the removed dimensions, and define the uncentered calibration second moment \(H=XX^T/N\). We minimize

\[
\min_{w':w'_D=0}(w'-w)^T H(w'-w)
 +\lambda\lVert w'_S-w_S\rVert_2^2,
\]

where \(\lambda=0.01\,\mathrm{mean}(\mathrm{diag}(H))\). The retained solution is

\[
w'_S=w_S+(H_{SS}+\lambda I)^{-1}H_{SD}w_D.
\]

This objective anchors the retained weights to their original values; it is not ridge regression toward zero. The correction reconstructs the component of removed contributions predictable from surviving activations. It uses unlabeled calibration data and changes surviving weights without backpropagation. Thus no-gradient compression is distinct from data-free compression, unchanged weights, and zero-shot task prompting.

OPT-125M uses the primal retained-system implementation. OPT-350M uses an algebraically equivalent constrained inverse-Hessian form to bound the row-wise solve cost. Numerical checks compare the formulations on real calibration matrices; every compressed OPT-350M operator checks the retained-coordinate optimality residual in FP32 before casting the result to FP16. This check does not imply exact optimality after the FP16 cast or guarantee end-to-end language quality.

### 2.3 Fair channel deletion and allocation

The coarse baseline physically removes corresponding FC1 rows and bias entries and FC2 columns. It applies shared-support LS to FC2. This preserves the dependency between the two FFN projections and avoids a per-cell selector. It also narrows intermediate activations, a potential memory benefit that equal retained-weight counts do not capture.

Each primary method measures its own sensitivity on the same four calibration sequences, using teacher KL divergence after a half-strength intervention. The integer allocator minimizes the same declared quadratic proxy subject to a shared block-tile cap. Giving both methods the same solver does not make their candidate spaces identical: the primary CC recipe reduces FC2 first, then selected attention projections, while the coarse recipe narrows FFNs. We report this distinction rather than claiming a controlled single-operator comparison at whole-model scale.

The hybrid prototype adds both types of candidate to a common multiple-choice allocation problem. Its decision unit is a Transformer block: it selects an FFN-narrowing option or a CC option for that block, rather than every possible within-block combination. Pure graph and pure CC restrictions share its candidate set and solver. Expanded CC candidates can act on attention before FC2 is exhausted, so an improvement over the staged primary recipe must not automatically be attributed to mixing. The implemented prototype optimizes tile work, not a validated routing cost. Selector hardware provisioned in a chip remains present when a particular layer chooses channel pruning.

## 3. Experimental protocol

We use pinned local checkpoints of OPT-125M and OPT-350M, FP16 model weights and inference, and FP32 calibration/compensation calculations. All runs fit the local RTX 3060 Laptop GPU with 6 GB memory. Calibration caches are reused across budgets with recorded hashes. This is an implementation resource observation, not a claim that a modern multi-billion-parameter study requires only 6 GB.

The primary development set contains calibration seeds 0, 1 and 2. These identify calibration and pipeline randomness, not independently trained model checkpoints. The OPT-125M grid first covers six budgets from 95% to 75%; an explicitly adaptive extension samples seven additional budgets near observed quality thresholds. OPT-350M first checks 87.5% and 75%, then adds three-seed development measurements at 90%, 87.5% and 85%. Viewed results are never relabeled as confirmation.

WikiText-2 validation uses all 122 complete 2,048-token windows, scoring 249,734 next-token targets and dropping the final 1,193 tokens. The C4 development sample has 64 document-disjoint 2,048-token windows, with 2,047 scored targets per window. It is sampled from a pinned C4 training shard and is not the official C4 validation benchmark. Sample exclusion prevents overlap with the calibration documents used here; it does not establish absence from model pretraining.

For each method, the same-quality frontier selects the cheapest **measured** point whose PPL increase is at most 5% or 10% on both development datasets for every specified seed. Dense fallback is allowed; no unmeasured crossing is inferred by interpolation. Before evaluating a separate 128-document C4 sample, we freeze the cheapest +10% choices for the two primary alpha-2 pipelines. Fresh calibration seeds 3 and 4 each must pass the new C4 point gate. We separately report whether each paired confidence interval lies below the gate. A failed frozen choice is not retuned on these documents and called confirmed.

C4 intervals use 10,000 paired document resamples. For a three-pipeline mean comparison, document-level NLL differences are averaged over the fixed pipelines before resampling documents. The resulting intervals condition on those pipelines and do not describe uncertainty over future calibration seeds or model families. We do not treat contiguous WikiText windows as independently sampled documents. No family-wise or multiple-testing coverage is claimed.

Downstream evaluation uses lm-eval-harness 0.4.4 with zero few-shot examples and all 1,838 PIQA, 10,042 HellaSwag and 2,376 ARC-Easy examples. We retain prompts, document/target hashes, per-example scores, accuracy and normalized accuracy. Paired correctness differences are bootstrapped over examples. Five OPT-125M pipelines cover dense and both primary methods at 87.5% and 75%. They use one development calibration seed and are not a second-model task evaluation.

The SliceGPT comparison uses its pinned official implementation under our common calibration-data protocol. Actual shortcut transformations, final width restoration and the unsliced vocabulary head are counted. This is not a reproduction of the full recommended paper protocol or an optimized SliceGPT frontier; all conclusions involving it are limited to the evaluated settings.

## 4. Quality results

### 4.1 Fair allocation changes the matched-work comparison

Table 1 compares three-development-seed mean PPL at 87.5% block work. Each method uses LS and its own sensitivity measurements. Dense WT/C4 PPL is 28.8028/23.2696 for OPT-125M and 22.7882/19.6518 for OPT-350M. Lower PPL is better; eligible operator sets still differ as stated in Section 2.

| Model | Method | Block tiles | Mean WT PPL | Mean C4 PPL |
|---|---|---:|---:|---:|
| OPT-125M | Channel + LS | 4,536 | 30.0572 | 24.4732 |
| OPT-125M | CC + LS | 4,536 | 30.2255 | 24.5811 |
| OPT-350M | Channel + LS | 16,128 | 26.2124 | 21.9275 |
| OPT-350M | CC + LS | 16,128 | 25.0818 | 21.2748 |

On OPT-125M, the earlier advantage over uniformly narrowed FFNs disappears after giving channel pruning its own layer allocation. This corrects an allocation confound; it does not show that row-dependent supports lack representational value. At 75%, the initial checks of both models show smaller PPL losses for CC, but neither primary method meets the +10% gate. Relative improvement at that budget is not a passing deployment result.

OPT-350M also revises its initial single-seed result: although CC has lower mean PPL than channel pruning at 87.5%, its third calibration seed fails the WT +10% gate. The 90% CC setting passes both datasets in all three seeds. The 90% channel setting fails WT in the third seed. The full per-seed scale report retains this variability rather than relying on a favorable mean or the initial seed.

![OPT-125M complete development curves](./validation/figures/phase4/refined_curves.png)

Figure 1. All thirteen primary budgets, with three calibration pipelines. The horizontal work axis includes the unchanged head but excludes stalls. Lines guide the eye; no unmeasured quality crossing is used for selection. C4 intervals condition on the fixed pipelines and sampled documents.

### 4.2 Same-quality frontiers and fresh confirmation

Every development seed must pass both datasets. Table 2 selects measured points only; a dense fallback is used if no measured compressed point passes. These are discrete frontiers of the executed implementations.

The three-seed OPT-350M extension starts at 90% retention. A dense fallback therefore means no tested compressed point passes the gate; it does not rule out an unmeasured milder budget above 90%.

| Model | PPL limit | Channel tiles | CC tiles | Extra CC work allowed at equal clock/PE count |
|---|---:|---:|---:|---:|
| OPT-125M | +5% | 4,608 | 4,608 | 0 |
| OPT-125M | +10% | 4,404 | 4,404 | 0 |
| OPT-350M | +5% | 18,432 | 18,432 | 0 |
| OPT-350M | +10% | 18,432 | 16,576 | 1,856 |

The fine OPT-125M grid does not create a positive allowance at either primary quality limit. A positive allowance elsewhere is a necessary implementation budget under the stated clock/PE assumption, not measured speedup. Unchanged head/projection work and global hardware penalties enter Section 5.

The two OPT-125M +10% choices were frozen before the new C4 sample. Table 3 reports each fresh seed separately; a point gate and an interval wholly below the gate are distinct criteria.

| Method | Fresh seed | C4 PPL | PPL / new dense [paired 95% CI] | Point ≤ 1.10 | Upper CI ≤ 1.10 |
|---|---:|---:|---|---|---|
| cc | 3 | 26.4580 | 1.0786 [1.0705, 1.0882] | True | True |
| graph | 3 | 26.3916 | 1.0759 [1.0649, 1.0892] | True | True |
| cc | 4 | 26.4154 | 1.0769 [1.0693, 1.0859] | True | True |
| graph | 4 | 26.3323 | 1.0735 [1.0628, 1.0858] | True | True |

Both-seed method gates: **cc: pass, graph: pass**. The choices were not retuned on these documents. OPT-350M remains an adaptive development extension, without a corresponding fresh confirmation. Its different architecture prevents a size-only causal interpretation.

![OPT-350M development curves](./validation/figures/phase4/opt350_refined.png)

Figure 2. Three development seeds at three declared moderate budgets. The seed-0 75% failures remain in the initial report and are not silently promoted to a three-seed 75% study.

### 4.3 Downstream task evidence

All five pipelines completed all PIQA, HellaSwag and ARC-Easy examples. All twelve matched-budget CC-minus-channel paired intervals include zero across the two metrics, three tasks and two budgets. This is neither a superiority nor an equivalence result. At 75%, both methods have lower HellaSwag accuracy and normalized accuracy than dense, with the respective unadjusted paired intervals wholly below zero.

![Paired task differences](./validation/figures/phase4/downstream_paired.png)

Figure 3. Full-task paired example intervals, conditional on one development calibration pipeline per compressed configuration. All metrics, raw example outcomes and prompt hashes are retained in the [downstream report](./validation/LMEVAL_REPORT.md).

### 4.4 Compensation, grouping and calibration

In the earlier fixed-support intervention, adding anchored LS changes WT PPL from 34.2756 to 31.5427. Pooled local squared error on disjoint C4 documents falls 31.95%; a mean-only correction gives 3.43%. This supports recovery of predictable removed contributions in that setting. It does not prove Transformer-specific tolerance or reliable ranking of whole-model interventions by unweighted local reconstruction error.

The current component checks use 4,536 block tiles and one development seed. The no-LS control has exactly the compensated reference's mask. Fixed and bounded-swap groups share the RIA reference's operator allocation. Changing calibration to 32 or 64 sequences rebuilds moments, grouping, sensitivity and allocation together.

| Component | Calibration sequences | WT PPL | C4 PPL |
|---|---:|---:|---:|
| ria | 128 | 29.9779 | 24.4822 |
| graph | 128 | 29.8013 | 24.3980 |
| fixed | 128 | 29.8703 | 24.5954 |
| swap | 128 | 29.9837 | 24.6141 |
| ria_no_ls | 128 | 31.6739 | 25.2713 |
| ria | 32 | 32.4592 | 25.2446 |
| graph | 32 | 31.7280 | 24.9685 |
| ria | 64 | 30.5343 | 24.6738 |
| graph | 64 | 30.5912 | 24.5503 |

These are component checks, not an equal-search-runtime competition or a population claim about grouping algorithms. Their paired C4 intervals are reported without selecting a favorable metric in the [complete component report](./validation/COMPONENT_ABLATIONS_REPORT.md).

### 4.5 Maximum group size

The alpha sweep fixes the alpha-2 operator allocation. Increasing maximum group size to four or eight worsens WT and C4 PPL at both tested budgets.

| Alpha | Block budget | WT PPL | C4 PPL |
|---:|---:|---:|---:|
| 2 | 87.5% | 29.9779 | 24.4822 |
| 4 | 87.5% | 32.2589 | 25.7295 |
| 8 | 87.5% | 34.6205 | 27.4244 |
| 2 | 75.0% | 35.6516 | 27.0022 |
| 4 | 75.0% | 44.0253 | 31.6236 |
| 8 | 75.0% | 57.4257 | 39.5341 |

The larger-alpha partition extension is greedy and is not reallocated to optimize each alpha. The result supports alpha 2 for this pipeline, not a universal optimum. Because alpha is a maximum, larger-alpha feasible sets contain the smaller-alpha partitions; the observed loss does not establish reduced representational capacity. Compact selector metadata may decrease at fixed group count because more groups become singletons; fixed-width selectors and synthesized logic still become larger. The [encoding report](./validation/ALPHA_ABLATION_REPORT.md) separates these quantities.

### 4.6 Mixed allocation with matching pure controls

The hybrid uses the same candidate set and solver as its pure graph and expanded-CC restrictions. Expanded CC can reduce attention before FC2 is exhausted, unlike the staged primary recipe. This control prevents attributing every improvement from a larger candidate set to mixing.

| Budget | Mode | WT PPL | C4 PPL | Graph / CC blocks |
|---:|---|---:|---:|---:|
| 87.5% | graph | 29.8013 | 24.3980 | 12 / 0 |
| 87.5% | cc | 30.0331 | 24.3092 | 0 / 12 |
| 87.5% | hybrid | 29.7118 | 24.1755 | 1 / 11 |
| 85.0% | graph | 31.4955 | 25.0147 | 12 / 0 |
| 85.0% | cc | 30.9251 | 24.6804 | 0 / 12 |
| 85.0% | hybrid | 30.4977 | 24.5464 | 1 / 11 |
| 75.0% | graph | 39.6863 | 29.4217 | 12 / 0 |
| 75.0% | cc | 36.0926 | 27.0963 | 0 / 12 |
| 75.0% | hybrid | 34.8780 | 26.8520 | 3 / 9 |

At the fixed development seed, the mixed prototype has lower WT and C4 PPL than both pure restrictions at all three budgets. The six paired C4 document intervals for those comparisons lie below a PPL ratio of one. This is conditional evidence for these pipelines, not replication over calibration seeds. The mixed 75% point still fails the +10% quality limit.

The proxy optimum follows from the candidate choices; lower proxy loss does not guarantee lower full-model PPL. This one-seed prototype optimizes tile work, not measured routing overhead. HSP supplies direct prior art for heterogeneous pruning and resource-constrained allocation. The [hybrid report](./validation/HYBRID_REPORT.md) includes paired comparisons with both pure restrictions and with the primary staged CC recipe.

## 5. Hardware measurements and payoff accounting

### 5.1 What was implemented

The open-tool study uses Yosys, OpenROAD and a pinned Nangate45 library. First, a 16-bit selector/broadcast frontend is evaluated at alpha 1/2/4/8 and 1/16/128 receivers. Second, a single streaming PE uses unmodified HardFloat FP16 multiplication with fused FP32 accumulation. Third, an integrated macro supplies a shared registered activation bank to 16 independent arithmetic receivers. All variants have a direct-input alpha-1 reference.

The integrated designs share a 150 by 2,280 micrometer floorplan, use free internal placement and global-route RC estimation, and are tested under a common 10 ns constraint. There is no clock tree, detailed routing/DRC, SRAM/controller, inter-column partial-sum schedule or power/silicon measurement. Each integrated RTL and mapped-netlist simulation checks 33,792 receiver outputs, including reset and streaming alignment, followed by an additional independent-selector test. Single-PE arithmetic has a separate exact floating-point oracle.

The macro's FP16 operands and FP32 fused arithmetic define its local numerical contract. Its oracle tests do not establish bitwise equivalence to CUDA GEMM reduction order or to a complete language model implemented in RTL. The reported PPL and task metrics come from the stated PyTorch evaluation, with no measured hardware-in-the-loop quality result.

All four original single-PE designs failed their predeclared 5 ns target. The later integrated study is separately declared at 10 ns, where all four designs pass setup and electrical checks. It must not replace or conceal the earlier failure. Integrated alpha-2/4/8 cell areas exceed their own direct-input baseline by 4.335%, 5.857% and 10.157%. These ratios include arithmetic and the shared input bank in that macro; they are neither sums of earlier isolated areas nor measured full-chip penalties. One placement per design cannot establish a repeatable clock advantage from the small observed timing variations.

The ratios also depend on the arithmetic implementation. A different precision, a more compact FMA or the original CNN design's bit-serial PE changes the denominator and may change the relative input-network penalty. The HardFloat macro is a stated reference design, not a universal area estimate for Transformer accelerators.

### 5.2 Same quality, then cost

Let \(T_{\mathrm{ref}}\) and \(T_{\mathrm{CC}}\) be quality-matched block work, \(U\) unchanged work, \(R\) additional CC stall/gather work in compatible time units, and \(q\) the global clock ratio. With equal work per tile and a valid input schedule,

\[
S=q\frac{T_{\mathrm{ref}}+U}{T_{\mathrm{CC}}+U+R}.
\]

To exceed a target speedup \(s\), require

\[
R<\frac{q}{s}(T_{\mathrm{ref}}+U)-T_{\mathrm{CC}}-U.
\]

More generally, method-specific schedules give \(S=q(T_{\mathrm{ref}}+U+R_{\mathrm{ref}})/(T_{\mathrm{CC}}+U+R_{\mathrm{CC}})\). The reported screen assumes reference scheduling is included in the common baseline and asks how much positive net CC overhead it can support. Equal tile counts alone do not establish equal runtime: input traffic, partial-sum movement and tiling along different matrix axes can differ. A schedule with lower CC-specific costs would need to demonstrate those savings rather than being ruled out by the simplified zero-margin screen.

On a common CC-capable chip, selector area and the available clock are shared costs. For separately provisioned designs, those costs must be charged globally. Under a limited continuously divisible PE-throughput approximation, an area ratio \(a\) replaces \(q\) with \(q/a\). Using the measured 16-receiver ratio in this expression is a screening extrapolation, not a validated equal-area chip comparison. Discrete array dimensions and memory resources can invalidate the approximation.

The unchanged vocabulary head contributes 2,358 linear tiles for OPT-125M. OPT-350M's head and embedding projections contribute 1,636. Attention products, nonlinearities, pipeline filling and traffic remain additional costs. These work counts are not measured GPU or systolic latency.

### 5.3 Inputs are an explicit resource

For a packed group \(g\), let \(u_g\) be the number of distinct original inputs requested by its receiver rows. Supplying one group per cycle requires those values to be available; \(1\leq u_g\leq\alpha\). With \(p\) word reads per cycle and no overlap, input service needs at least \(\lceil u_g/p\rceil\) cycles. Prefetch can hide finite latency but cannot create sustained bandwidth. The integrated macro tests selection and arithmetic after the alpha-wide words arrive. It does not prove an SRAM/gather schedule can provide them.

A static audit of the evaluated masks counts distinct input demand per 128-row tile and screens an explicitly stated modulo-bank mapping. It is an address-demand analysis rather than a latency simulator; group-service counts must not be added directly to rectangular tile counts. Cross-tile reuse, physical-column concurrency, bank conflicts and the original CNN design's bit-serial delivery require an actual schedule before a net-payoff claim.

At 87.5% block work in the seed-0 alpha-2 comparison, the current CC graph emits 36,864 intermediate hidden values summed across the twelve FFNs for one token; channel pruning emits 29,952. The CC masks select 34,544 original FC2 input dimensions across those layers. These sums are not peak memory or measured transfers. They show why physically narrowed intermediate activations are a relevant baseline benefit even at matched arithmetic work.

The mask audit also identifies an ordinary compiler optimization absent from the executed CC graph: a hidden feature never selected by any FC2 row can have its FC1 producer row and bias removed, with selector indices remapped. Exact-arithmetic FFN equivalence follows from its all-zero FC2 column. Static row rounding suggests 96 fewer FC1 tiles for each audited alpha-2 budget in seed 0. This layout was not built or quality-evaluated; its hypothetical tiles must not replace the measured frontiers or the frozen confirmation costs. The null payoff result therefore concerns the stated pipeline rather than every possible CC compiler. The [footprint calculation](./validation/INPUT_FOOTPRINT_REPORT.md) preserves this distinction.

The original-index bank mapping is not an unavoidable cost. Given groups of size at most alpha, order their input dimensions consecutively in memory. With at least alpha modulo-address banks, all addresses within a group occupy distinct banks, without padding the sequence of groups. This eliminates conflicts **within one group served in isolation**. It does not guarantee a conflict-free schedule for many physical columns operating simultaneously or implement the required lane alignment.

For FC2, this permutation can be absorbed algebraically into the coupled FFN. If \(P\) reorders hidden dimensions, replace \(W_1,b_1,W_2\) with \(PW_1,Pb_1,W_2P^T\). The pointwise activation satisfies \(\phi(Pz)=P\phi(z)\), so the FFN map is unchanged in exact arithmetic. This uses established channel-permutation freedom [2], not a new algorithm. It does not establish bitwise equality of different CUDA kernels, remove the selected input dimensions, or justify independent permutations across residual/attention boundaries. A full delivery implementation must still resolve producer writes, concurrent reads, address generation, lane alignment and bandwidth.

### 5.4 Numerical break-even screens

Table 4 applies the measured alpha-2 macro ratio to a hypothetical equal-area PE array at a common clock. Fixed-PE and equal-area allowances are different questions. Both still require a valid input schedule, and the equal-area column assumes continuously divisible throughput rather than discrete array sizes.

| Model | PPL limit | Fixed-PE extra-work allowance | Equal-area screening allowance | Equal-area screening speedup at zero stalls |
|---|---:|---:|---:|---:|
| OPT-125M | +5% | 0.0 | -289.44 | 0.95845x |
| OPT-125M | +10% | 0.0 | -280.97 | 0.95845x |
| OPT-350M | +5% | 0.0 | 0.00 | 1.00000x |
| OPT-350M | +10% | 1856.0 | 1022.16 | 1.05613x |

A positive allowance is an implementation budget, not a measured saving. Zero or negative allowance cannot accommodate positive additional CC work under that scenario. This comparison charges the provisioned selector array globally, including graph-pruned layers.

When a method falls back to the entire dense model, no packed groups remain and the separate implementation can use the direct-input reference. Its area ratio is one. This differs from a graph-pruned layer on a chip that still supports packing in other layers.

![Conditional quality and cost screen](./validation/figures/phase4/payoff_screen.png)

Figure 4. Macro area extrapolated globally, common clock and zero extra stalls. The C4 mean/interval curves do not replace the all-seed, both-dataset selection rule.

For comparison with uncompressed dense execution, the same +10% quality selections give the following conditional linear-work ratios. A gain over dense does not establish a gain over quality-matched channel pruning.

| Model | Channel versus dense, ideal | CC versus dense, ideal | CC versus dense, equal-area screen |
|---|---:|---:|---:|
| OPT-125M | 1.11535x | 1.11535x | 1.06901x |
| OPT-350M | 1.00000x | 1.10191x | 1.05613x |

No value in these tables is a measured GPU, FPGA or whole-array speedup. Clock-ratio sensitivity scenarios and all source hashes are retained in the [payoff report](./validation/PAYOFF_REPORT.md).

### 5.5 Parameter encoding is a separate resource

A specified alpha-2 FP16 format stores values, a full original-input permutation, singleton/pair flags and row selectors. Compact selectors use one bit per pair and row; the fixed alternative reserves one bit per packed value. Both methods have equal-size per-operator headers. The tied vocabulary matrix is counted once, and OPT-350M projections are included. Biases, normalization, positional embeddings, real alignment and working state are excluded. This is a size calculation, not an implemented checkpoint encoder or measured memory traffic.

| Model | PPL limit | Channel MiB | Compact CC MiB range | Fixed-selector CC MiB range |
|---|---:|---:|---:|---:|
| OPT-125M | +5% | 217.6415 | 218.8221–218.8221 | 219.9471–219.9471 |
| OPT-125M | +10% | 211.2665 | 212.8451–212.8451 | 213.1732–213.1732 |
| OPT-350M | +5% | 627.0955 | 627.0955–627.0955 | 627.0955–627.0955 |
| OPT-350M | +10% | 627.0955 | 572.8693–572.8693 | 577.6193–577.6193 |

Ranges cover all three development pipelines. Under the separate assumption of streaming every encoded parameter once at equal sustained bandwidth without cache reuse, byte ratios describe that component of time. They do not establish end-to-end speed. A full model must satisfy compute, parameter and activation supply limits and dependency timing; the separate ideal ratios cannot simply be multiplied. The [format contract and per-seed counts](./validation/LINEAR_STORAGE_REPORT.md) keep these assumptions explicit.

## 6. Related work and scope of novelty

Kung, McDanel and Zhang established column combining and its MX input mechanism for sparse CNN systolic execution [1]. Pool and Yu optimized channel permutations for N:M sparsity [2]. RIA already provides no-gradient activation-informed scoring and channel reallocation, and its inspected preprint examines reconstruction [3]. PermLLM learns permutations while freezing the base weights; its use of gradient optimization distinguishes that procedure from our calibration-only recipe [4]. SparseGPT and SliceGPT are central post-training reconstruction and graph-compression references [5, 6]. Wanda supplies the activation-weight saliency used with our RIA grouping [10]; adopting RIA's grouping body does not imply that every score is RIA's relative-importance metric. These works prevent claims of first grouping, first permutation or first post-training recovery.

SpeedSparse executes fused sparse representations with CPU microkernels [7]. Its execution substrate and residual handling differ from the lossy, compensated systolic representation considered here, but fused-column execution is not an unoccupied topic. HSP already formulates heterogeneous pruning under resource budgets with a multiple-choice allocator [8]. Our mixed prototype adds a CC candidate and tests matching pure restrictions; it does not introduce generic mixed pruning or dynamic programming. LSA is an additional reconstruction-informed allocation prior [9]; its official allocation source was inspected, while full-paper retrieval remains unresolved.

Primary-source reading is bounded and version-specific. The original column-combining, Pool and Yu, PermLLM, SpeedSparse and relevant HSP sections have been inspected. RIA's official code and author-preprint methods were inspected, but identity with the inaccessible final proceedings PDF has not been established. These limits remain visible in the [literature audit](./validation/literature/phase4_novelty_boundaries.md).

## 7. Limitations and publication boundary

Two small OPT checkpoints do not establish generality to current multi-billion-parameter families. OPT-350M also changes normalization placement and embedding projections, so it is not a size-only intervention. The vision pilots have unequal compressed parameter coverage and limited calibration replication; they cannot support a Transformer-over-CNN mechanism claim. Local reconstruction error can be informative without reliably ranking full-network interventions.

The quality sweeps include adaptive development, explicitly reused configurations and only two fresh calibration seeds for one frozen primary comparison. Conditional document intervals do not repair the limited seed count. The downstream tasks are evaluated on OPT-125M only. The SliceGPT protocol and the primary candidate spaces limit comparator claims.

Most importantly, no complete systolic input schedule, full-chip physical design, energy result or measured end-to-end acceleration is available. Macro measurements and break-even bounds identify necessary implementation conditions. A positive work allowance would justify implementing those conditions; it would not establish that they hold. A zero or negative allowance is a meaningful boundary result under the stated setting.

A workshop study can focus on this measured boundary and the fairness correction. A broader conference claim requires stronger model-family evidence and an implementation that supports the net-payoff conclusion. INT8 composition, lightweight LoRA recovery and FPGA or cycle-level array measurements are follow-up studies, not completed results here.

## 8. Conclusion

Fair layer allocation materially changes the initial OPT-125M comparison: at the measured all-seed +5% and +10% quality frontiers, the executed packing pipeline saves no work over channel pruning. At the +10% gate on the three-seed OPT-350M grid, channel/CC require 18,432/16,576 block tiles, leaving 1,856 additional-work units under equal clock and PE count. This is a sampled development frontier, with dense fallback, rather than a continuous optimum or fresh confirmation. Measured selector/broadcast macros establish nonzero costs, while the input audit exposes the activation supply still required. The next deployment claim must join a passing quality frontier to a concrete memory and array schedule that fits its conditional cost allowance. Until that implementation exists, a complete-chip acceleration claim and a Transformer-over-CNN explanation remain unsupported.

## References and evidence

### Algebraic appendix: the compensation guarantee is local

For a fixed support, write \(\delta=w'-w\). Since \(\delta_D=-w_D\), stationarity in retained coordinates gives

\[
(H_{SS}+\lambda I)\delta_S-H_{SD}w_D=0.
\]

When \(H_{SS}+\lambda I\) is positive definite, this yields the retained-system solution in Section 2. Define \(A=H+\lambda I\). Adding \(\lambda\lVert\delta_D\rVert^2\) to the objective changes it only by a constant on the feasible set. The equivalent constrained quadratic solution is

\[
\delta=-A^{-1}_{:,D}(A^{-1}_{D,D})^{-1}w_D.
\]

This is the algebra behind the alternative solver, not a new pruning principle. The masked, uncompensated row is feasible with \(\delta_S=0\). Therefore, in exact arithmetic, the optimum's regularized reconstruction objective cannot exceed that masked baseline. Since the regularizer is nonnegative, its unregularized calibration reconstruction error also cannot exceed the uncompensated calibration error. This conclusion applies to the fixed-support calibration problem. It does not ensure lower held-out reconstruction error, lower model PPL, preservation after a finite-precision cast, or superiority to another method's different support and graph.

### Supporting vision pilot (historical appendix)

The earlier role-matched study compresses only MLP contraction (`mlp.fc2`) layers: 36 in ConvNeXt-B and 12 in DeiT-B. It uses the same public ImageNet-V2 split with 2,000 calibration images and 8,000 disjoint evaluation images, identical preprocessing and pinned checkpoints. Within each model, the one-of-two mask is identical before and after LS. These are historical supporting measurements, not additional Phase 4 evaluations.

| Model | Dense top-1 | Mask only | Same mask + LS | LS recovery, percentage points [95% CI] | Total parameters removed |
|---|---:|---:|---:|---:|---:|
| ConvNeXt-B | 73.9000% | 70.1625% | 72.1875% | 2.0250 [1.5500, 2.4875] | 23.64% |
| DeiT-B | 70.9250% | 67.3625% | 69.0625% | 1.7000 [1.2000, 2.2250] | 16.35% |

Both models benefit from analytical recovery, so such recovery is not exclusive to Transformers. The different parameter coverage, depth, training and dense accuracy prevent ranking architecture tolerance from this comparison. Intervals use 2,000 paired resamples within the fixed 1,000 classes and condition on one calibration split and checkpoint pair. They are not confidence intervals over architectures or calibration seeds. The [source report](./validation/PHASE2_REPORT.md) retains per-image outcomes and the original protocol.

### SliceGPT under the common-data protocol (historical appendix)

The earlier official-code study evaluates residual widths 672, 576 and 512 on OPT-125M using the same calibration-data protocol and three development seeds. These widths are not retained-work percentages: rotation shortcuts, final width restoration, padding and the unchanged output head all affect execution work. The dense reference has 5,184 block tiles and 2,358 head tiles.

| Residual width | Block and transformation tiles | Including unchanged head | Mean WT PPL | Mean C4 PPL |
|---:|---:|---:|---:|---:|
| 672 | 6,048 | 8,406 | 36.7425 | 27.1168 |
| 576 | 4,949 | 7,307 | 61.7443 | 37.7819 |
| 512 | 3,896 | 6,254 | 100.4901 | 54.1546 |

The widest tested setting costs more tiled linear work than dense despite reducing residual width. This is an observation about the recorded shapes and execution accounting, not a general claim that SliceGPT is slower. None of these three settings supplies a passing +10% quality comparison. The full recommended paper configuration and an optimized SliceGPT quality frontier have not been reproduced, so these results do not establish superiority over tuned SliceGPT. They are historical measurements, not additional Phase 4 runs. The [source report](./validation/PHASE3_REPORT.md) and [per-seed tables](./validation/PHASE3_RESULT_TABLES.md) retain the protocol and actual shape counts.

### Bibliography

1. H. T. Kung, Bradley McDanel and Sai Qian Zhang. *Packing Sparse Convolutional Neural Networks for Efficient Systolic Array Implementations: Column Combining Under Joint Optimization.* ASPLOS 2019. [Accessed preprint](https://arxiv.org/abs/1811.04770).
2. Jeff Pool and Chong Yu. *Channel Permutations for N:M Sparsity.* NeurIPS 2021. [Paper](https://papers.nips.cc/paper_files/paper/2021/file/6e8404c3b93a9527c8db241a1846599a-Paper.pdf).
3. Yingtao Zhang et al. *Plug-and-Play: An Efficient Post-training Pruning Method for Large Language Models.* ICLR 2024. [Proceedings](https://proceedings.iclr.cc/paper_files/paper/2024/hash/db6ccc979860d7a233ecaf588bb23512-Abstract-Conference.html); [inspected author preprint](https://www.preprints.org/manuscript/202310.1487).
4. Lancheng Zou et al. *PermLLM: Learnable Channel Permutation for N:M Sparse Large Language Models.* NeurIPS 2025. [Accessed version](https://arxiv.org/html/2510.10136v1).
5. Elias Frantar and Dan Alistarh. *SparseGPT: Massive Language Models Can Be Accurately Pruned in One-Shot.* ICML 2023. [Paper](https://arxiv.org/abs/2301.00774).
6. Saleh Ashkboos et al. *SliceGPT: Compress Large Language Models by Deleting Rows and Columns.* ICLR 2024. [Accessed version](https://arxiv.org/abs/2401.15024v2).
7. Alladi, Ros and Jimborean. *SpeedSparse: Exploiting Dense General Matrix Multiplication for Practical Sparse Neural Networks.* SPICE 2026. [Author-hosted paper](https://webs.um.es/aros/papers/pdfs/salladi-spice26.pdf).
8. Cameron Barker, Andreas Paraskeva, Jan N. van Rijn, Elliot J. Crowley and Henry Gouk. *Heterogeneous Structured Pruning Under Resource Constraints for Hardware-Efficient Large Language Models.* arXiv:2610.15781, 2026. [Accessed version](https://arxiv.org/html/2610.15781v1).
9. Zhiguo Yang et al. *LSA: Layer-wise Sparsity Allocation for Large Language Model Pruning Based on Minimal Linear Reconstruction Error.* ICLR 2026. [Primary record](https://openreview.net/forum?id=xq3lza5IjN); full-paper methods remain pending verification.
10. Mingjie Sun, Zhuang Liu, Anna Bair and J. Zico Kolter. *A Simple and Effective Pruning Approach for Large Language Models.* ICLR 2024. [Paper](https://arxiv.org/abs/2306.11695).

The [evidence map and research plan](./ProposalC_Phase4_Evidence_and_Paper_Plan.md) links the authoritative ledgers, protocols and reports. This draft does not supersede those records.

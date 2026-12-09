# When Does Post-Training Column Combining Pay Off on Systolic Arrays?

**Completed independent study, 11 November 2026 (UTC).**
This manuscript replaces neither the original proposal nor the 9 November
draft. All twenty declared endpoints, sixty PPL evaluations, sixty full-task
evaluations and forty paired contrasts are complete. Development studies are
retained in Appendix A. A complete study does not imply an accelerator win
or guarantee publication.

## Abstract

Column combining retains a row-dependent choice of weights while mapping a
sparse matrix onto fewer systolic columns. Its additional representational
freedom also requires input selection and delivery. We investigate whether
the quality benefit covers those costs after calibration-based compression.
We freeze a two-fit analytical compression recipe and strong coupled
head/FFN controls, then construct OPT-125M and OPT-350M with three fresh
calibration seeds. Twenty endpoints receive held-out-document and standard
perplexity evaluation, three full zero-shot tasks and twelve workload-cost
audits. Ten timing-closed connected circuits supply standard-cell areas;
their combination with a larger logical schedule is a cross-scale sensitivity.
Both CC families satisfy the declared perplexity limits. Against the primary
125M control, CC improves reserved-C4 PPL by 0.55%, but that control fails one
official-C4 limit. The prespecified wider 125M control and CC both pass the
full quality/task criteria; CC's 1.20–1.45% modeled cycle saving is outweighed
by a 2.395% cell-area premium, leaving 0.91–1.16% higher cost at the selected
short-prefill workload. At 350M, the primary comparison passes PPL criteria
but costs 3.28–3.56% more; task noninferiority remains inconclusive for some
contrasts. All 144 measured-area/modeled-cycle ratios exceed one. These
results establish a scoped quality–cost boundary, not whole-chip acceleration,
a universal impossibility result, or a new LS/OBS algorithm.

## 1. Introduction

Sparse weights are useful only when their execution saves a resource that
matters. Column combining packs several original input columns into one
physical column. Every cell keeps a weight and selects the corresponding
activation; different output rows can retain different inputs. This can
reconstruct a pretrained projection more accurately than forcing every row
to use one common retained-channel set. It does not follow that a packed
language model executes more cheaply than a structurally smaller model.

Three effects separate these questions. First, removing an FFN channel saves
an output row of its producer and an input column of its consumer; removing
attention heads also reduces dynamic attention and KV storage. Second, a
packed column may still need every original activation because its rows make
different selections. Third, a short prefill or one-token decode has a
different balance of weight loading, input service and useful arithmetic
from scoring every token in a long sequence. A favorable retained-weight
count can therefore coexist with an unfavorable execution cost.

We ask: **under a specified quality limit, input-service contract and workload,
when does compensated column combining outweigh strong structural alternatives
after charging for connected input-selection hardware?** The study reports
a reproducible feasibility boundary. Least-squares recovery, second-order
scores, permutations, broadcast and integer allocation are established
components, and we do not claim any one of them as a new algorithm. The
contribution is their audited comparison against graph-coupled structural
controls, linked to live-input service, connected-circuit area and frozen
independent quality tests. The positive quality findings, failed comparator
qualification and unfavorable cost cases are reported together.

The original motivation also asks why Transformers might be easier to combine
without retraining than CNNs. That premise is not established. The original
column-combining study used retraining, which does not prove it was necessary;
Wanda already reports pruning ConvNeXt and DeiT without retraining. Our
role-controlled vision experiment likewise finds that analytical compensation
helps both models. Differences in checkpoint size, activation distributions,
normalization, task and pruning coverage prevent a causal architecture ranking.

Here, **no-gradient post-training compression** means that unlabeled
calibration activations determine a support and analytical changes to retained
weights. It is not data-free compression. **Zero-shot task evaluation** means
no demonstrations in the evaluation prompt. **Recovery training** uses
gradients and is reported separately. These are three different properties.

## 2. Related work and the contribution boundary

Kung, McDanel and Zhang's ASPLOS 2019 work introduced the column-combining
packing constraint and MX selection/forwarding mechanism for CNNs. Its
bit-serial arithmetic and input interleaving must not be treated as our
parallel FP16-input/FP32-accumulation implementation. Pool and Yu's
*Channel Permutations for N:M Sparsity* already optimizes which channels share
sparsity groups. RIA adds activation-related importance and gradient-free
reallocation for LLMs; PermLLM learns permutations. The connection between
combining and permuted one-survivor groups is therefore prior art. Our code
uses a RIA-style assignment component, not a reproduction of every RIA
preprocessing and execution optimization.

VENOM shares a candidate set across a vector of output rows while retaining
row-specific choices inside that set. Tile-Wise Sparsity removes rows and
columns within GEMM tiles. Both precede broad claims about a row-granularity
quality/efficiency tradeoff. Our strict shared-one-survivor screen is a more
restrictive mask experiment; it is not a reproduction of either format or
their kernels. The [direction-screen audit](validation/literature/directions_screen_boundaries.md)
records the inspected method sections and graph-permutation constraints.

SparseGPT and the optimal-brain-surgeon literature establish second-order
post-training reconstruction. RIA also studies weight reconstruction. An
anchored least-squares fit for a fixed support, or changing which candidate
survives using its reconstruction cost, is not sufficient novelty. Our
inexpensive batch rule is evaluated as a preprocessing/quality tradeoff,
with expensive and unsuccessful alternatives preserved.
S3 already combines structured sparsity specifications with OBS/OBD and
cross-tensor coupling; using second-order information under a packing
constraint alone is not a novel method claim.

SliceGPT changes coordinated matrix dimensions using computational
invariances. Its deployment includes transformed projections and shortcuts,
so a nominal slicing percentage is not directly comparable with packed
input-column retention. SlimLLM and other structured pruning methods already
combine head/FFN removal, nonuniform allocation and regression recovery.
Our head/FFN control isolates those capabilities under common data and
compensation; it is not a reproduction of SlimLLM or proof of dominance over
all published structural pruners. HSP and related mixed-pruning work also
preclude claiming generic mixed allocation as new.
PATCH also learns tile-level choices between dense and 2:4 formats. Its
gradient-based mask optimization and GPU execution differ from our fixed
no-gradient construction and selector-based array; no performance superiority
over its full pipeline is established here.

Hardware work including [HSA](https://arxiv.org/abs/2507.09010v1),
[SISA](https://arxiv.org/abs/2603.29913v1) and
[SPDP](https://arxiv.org/abs/2607.21985v2) uses alternative organizations,
precisions, memory contracts and phase-specific execution. These alternatives
matter particularly for interpreting a negative finding. Our serial-preload,
row-tile service boundary cannot exclude double-buffered input reuse,
multicast, dynamic activation skipping, quantized arrays or GPU sparse kernels.
The focused primary-source audit is not an exhaustive novelty clearance.
STA/IDP already combines N:M Transformer training with selection-based
systolic hardware. SnipSnap jointly optimizes sparse formats and dataflow.
Both are included in the expanded execution-prior audit below.

Primary-source reading levels and version limitations are retained in the
[literature audit](ProposalC_Literature_and_Evidence_Audit.md),
[RIA final-paper follow-up](validation/literature/ria_final_paper_followup.md),
[hardware prior notes](validation/literature/phase3_hardware_prior_notes.md)
and [current execution boundary](validation/literature/current_execution_prior_boundary.md).

## 3. Representation and analytical recovery

Let a projection have weights $W\in\mathbb{R}^{m\times n}$. Partition its
input dimensions into disjoint groups $G_1,\ldots,G_g$, each with at most
$\alpha$ candidates. The packed computation is

$$
\widehat y_i=\sum_{j=1}^{g}v_{ij}x_{\pi_{ij}},\qquad \pi_{ij}\in G_j.
$$

The selected input $\pi_{ij}$ can differ across output rows. A retained
slot may have numerical value zero; its support identity and its actual live
input requirement are tracked separately. At moderate budgets, paired groups
coexist with singletons. We do not force every projection to 50% density
before assigning a milder overall budget.
Every main CC endpoint uses groups of at most two candidates; higher-alpha
and strict shared-selection experiments remain development studies.

For one output row, let $S$ and $D$ be the retained and removed coordinates,
and let $H=XX^T/N$ be the uncentered calibration second moment. We solve

$$
\min_{w':w'_D=0}(w'-w)^T H(w'-w)
 +\lambda\|w'_S-w_S\|_2^2,
\quad \lambda=0.01\,\operatorname{mean}(\operatorname{diag}(H)).
$$

Its retained-coordinate solution is

$$
w'_S=w_S+(H_{SS}+\lambda I)^{-1}H_{SD}w_D.
$$

This is ridge-anchored to the original retained weights, not shrinkage toward
zero. It estimates the contribution of deleted inputs from surviving
activations. Two grouped inputs are sufficient to define a meaningful
selection problem; the fit can use all retained coordinates in the row and
does not simply average the two weights. Larger groups change the feasible
support and hardware interface, without guaranteeing better quality.

The code provides retained-system and equivalent constrained inverse-Hessian
formulations. The frozen batch-CC recipe uses the latter on both models.
Development solver checks and some earlier score/LS runs record optimality
residuals; the main batch receipts instead record the two-fit objective
comparison and finite final weights, not a per-endpoint KKT-residual audit.
Candidate groups, allocation proxies and update counts are held fixed in the
declared survivor-transfer experiments. Neither FP32 optimality nor a smaller
calibration residual guarantees improved held-out language quality.

For support selection, the code uses the fully damped quadratic
$J_G=(w'-w)^T G(w'-w)$, with $G=H+\lambda I$.
For fixed $S$, this differs from the objective above by the constant
$\lambda\|w_D\|_2^2$, so it gives the same retained-weight solution.
That constant changes when the support changes. OBS scores and the batch
acceptance check therefore refer to $J_G$, not to undamped reconstruction
error or the retained-only penalty alone. The batch rule checks the refitted
row objective in FP32 before its final FP16 cast and can roll back a proposed
support. It does not guarantee a global support optimum or monotone PPL.

### 3.1 Exact recipe of the frozen batch support rule

For a projection assigned $g$ packed columns, the fixed RIA-style partition
first supplies $n/2$ input pairs. The following steps specify the main recipe;
they are a composition of established quadratic reconstruction components.

1. Activate $n-g$ pairs with the smallest summed rowwise minimum of
   $w_{ij}^2 H_{jj}$. Split every other pair into two singletons. The layer
   allocator and this active-pair choice are not updated by the later OBS rule.
2. Let $C=G^{-1}$. Within each active pair, remove the coordinate with the
   smaller $w_j^2/C_{jj}$, retaining all singletons. This initializes the
   survivor mask using inverse-diagonal OBS information.
3. Fit retained coefficients once to obtain $b$, and form
   $h=(b-w)G$. For a pair with removed coordinate $r$ and retained coordinate
   $s$, score its exchange by

   $$
   d_{r,s}=b_s^2G_{ss}
   -\frac{(b_sG_{rs}-h_r)^2}{G_{rr}}.
   $$

   This fixed-other-coefficients proxy uses stationarity on the current
   retained support; it is not the exact gain of a joint set of exchanges.
   The quadratic derivative $h$ is computed from moments, without network
   backpropagation or an optimizer step.
4. Propose every negative-score exchange simultaneously. The main call sets
   the generic exchange cap to $n$, so it does not truncate the possible
   $n/2$ pair exchanges. Fit the complete proposed support once more.
5. Accept a row only if its refitted FP32 $J_G$ is below
   $(1-10^{-6})$ times its initial fitted value. Otherwise retain that row's
   original mask and fit. Cast the accepted result to FP16 and retain the mask.

There are exactly two LS fits per modified projection. The final rowwise
acceptance calculation includes interactions between proposed exchanges.
The acceptance bound applies before the FP16 cast and is not a bound on
held-out NLL. [The constructor](validation/main_construction.py),
[group/support composition](ccpack/conditional_packing.py),
[exchange and rollback implementation](ccpack/cheap_selection.py), and
[constrained solver](ccpack/dual_ls.py) retain the exact implementation.

### 3.2 Why analytical recovery can help without training

The corresponding minimum retained-penalty objective is

$$
w_D^T H_{DD}w_D
-w_D^T H_{DS}(H_{SS}+\lambda I)^{-1}H_{SD}w_D.
$$

The subtracted term is the part of the removed contribution that the
retained calibration features can explain. This standard quadratic identity
provides a concrete reason for recovery without gradient training: the
cross-moments can be useful even when only two input columns share a group.
It neither requires Transformer-specific structure nor establishes that
Transformers have smaller unexplained residuals than CNNs. The fitted moments
also need not remain accurate under a changed data distribution or the
activations induced by earlier compressed layers.

An earlier secondary screen reports Spearman correlation 0.8286 for each of
three calibration seeds, between mean local reconstruction error and C4
excess NLL across six CC recipe/budget points. Budgets and pruning scopes
change together, and the local average includes untouched matrices. This
small descriptive association is not a validated predictor of unseen model
quality. The [mechanism report](validation/PHASE3_REPORT.md) and
[synthetic controls](validation/VALIDATION_REPORT.md) retain those boundaries.

## 4. Quality-constrained execution accounting

### 4.1 Graph-consistent structural alternatives

FFN channel removal compacts FC1 rows and biases together with FC2 columns;
FC2 receives compensation on its common retained support. Head removal
compacts matching Q/K/V rows and output-projection columns, and reduces the
attention head count used in both dynamic attention and KV accounting.
Every method uses the same calibration-token budget. The fine structural
grid includes 128-channel FFN steps and multiple retained-head choices,
with pure FFN restrictions retained as controls. Integer allocation follows
actual block counts rather than a continuous nominal sparsity percentage.

The tested CC allocation is staged: it first removes packed input slots
from FC2, then from Q, K and the attention output projection if the budget
requires further compression. FC1 and V remain dense in this recipe. At
the selected 350M budget of 0.875, only FC2 is compressed; the selected
125M budget of 0.82 also reaches the second stage. The structural control
can instead compact coordinated FC1/FC2 and Q/K/V/output dimensions. This
is a comparison of the declared deployed recipes and their quality-constrained
costs, not a same-projection causal isolation of packing versus deletion.
In particular, an unfavorable outcome cannot exclude a different CC
allocation or a redesigned recipe that also compresses FC1 and V.

The allocation search spaces also differ. CC retains the original quadratic
local-cost proxy, anchored to a half-compression intervention for each
eligible projection, with the staged order above. The structural dynamic
program uses a grid of measured FFN-width and head-removal interventions,
adding their proxy losses. It does not directly measure all joint head/FFN
interactions. Both use the same four calibration documents for teacher-KL
scoring and the same moment budget, but neither surrogate is a global
optimizer of held-out quality. The resulting comparison evaluates complete
declared pipelines, rather than isolating representation under identical
allocation search.

For method $a$, recipe $r$, seed $s$ and dataset $d$, a development
point is quality-eligible only if

$$
\frac{\operatorname{PPL}(a,r,s,d)}{\operatorname{PPL}(\mathrm{dense},d)}
\leq1.10
$$

for every declared seed and both development datasets. The structural
denominator is the least-cost eligible measured alternative, with dense
fallback. We do not interpolate an unmeasured frontier crossing. Giving CC
more recovery, stronger allocation or an easier comparator would confound
the deployment question.

"Matched quality" below means satisfying the same declared tolerance, not
identical perplexity or identical downstream predictions. We therefore show
the actual quality differences as well as the cost ratios. Finite measured
budget grids establish the best tested feasible point; they do not certify
the globally optimal allocation of either method.

### 4.2 Input service and preload

For row tile $r$ and group $g$, let $U(r,g)$ contain the original
input indices selected by at least one deployed nonzero weight. Under the
declared interface without cross-row-tile multicast, each token requires
at least $L=\sum_{r,g}|U(r,g)|$ candidate words. A smaller packed width
does not imply smaller $L$.

With serialized weight/metadata preload $P$, input bandwidth $B$ and
$T$ tokens, the optimistic volume bound is

$$
C\geq P+\left\lceil TL/B\right\rceil.
$$

This omits arithmetic and fill/drain latency. It applies to the stated serial
contract, not arbitrary overlapping or cached execution. Feasible schedules
also charge selected-input calendars, group maps, selector bits and tile
rounding. For generation prefill we compute only the final query and its
downstream last-block outputs where causality permits; the vocabulary
projection is not charged for every prompt position. Decode lengths include
the current token. OPT-350M's unequal embedding projections are included.

### 4.3 Physical cost and its interpretation

Both platforms may choose their own timing-closed connected implementation.
The fixed-clock sensitivity metric is

$$
J=A_{\mathrm{cell}}C_{\mathrm{logical}},\qquad
\frac{J_{\mathrm{CC}}}{J_{\mathrm{direct}}}
=\frac{A_{\mathrm{CC}}}{A_{\mathrm{direct}}}
 \frac{C_{\mathrm{CC}}}{C_{\mathrm{direct}}}.
$$

Thus an area premium $\epsilon$ is affordable only if
$\epsilon<C_{\mathrm{direct}}/C_{\mathrm{CC}}-1$.
The circuit has 8 by 4 connected cells; the execution model has 128 by 128
logical cells. Their join is a **cross-scale sensitivity**, not measured
whole-chip speed, equal-area throughput or energy. Memory banking, global
wiring, array control, output buffers and nonlinear operations remain
unmeasured. All circuits use a common Nangate45 typical library, die and
10 ns target. Positive slack is not a measured maximum-frequency comparison.

Here $A_{\mathrm{cell}}$ is the post-repair sum of standard-cell instance
areas, including clock-tree and repair cells. Every run uses the same
796-by-796-micrometer outer boundary; footprint minimization was not measured.
The best 2.395% area premium is a cell-instance premium, not a demonstrated
die-size increase. We also report the modeled cycle ratio separately. Legacy
JSON fields containing `macro_area` retain their names but use this cell-area
definition. See the [field-provenance note](validation/PHYSICAL_AREA_DEFINITION.md).

For common omitted serial work $N$ and area ratio $a>1$, a positive
sensitivity survives only while
$N<(C_{\mathrm{direct}}-aC_{\mathrm{CC}})/(a-1)$.
This allowance exposes a fragility; it does not bound every missing cost.

## 5. Experimental protocol and uncertainty

The recipe parameter $\rho$ is the fraction of a dense **decoder linear
tile budget**, after the implementation's integer rounding. It is not the
fraction of all model weights, the fraction of every layer's columns, or
an end-to-end runtime ratio. For a direct projection the tile count is
$\lceil m/128\rceil\lceil n/128\rceil$; a packed projection substitutes
its number of groups for $n$. The allocation includes decoder projections;
the subsequent execution model also charges embedding/vocabulary work,
remaining-head attention and the input/preload schedule. Comparing equal
$\rho$ is a controlled budget experiment, whereas the main deployment
comparison uses each method's quality-eligible actual execution cost.

Development uses pinned OPT-125M and OPT-350M checkpoints and calibration
seeds 0/1/2. Earlier seeds 3/4 have also been viewed and cannot be relabeled
unseen. Calibration uses 128 sequences of 2048 tokens. FP32 cross-entropy
on FP16 logits is primary; the historical FP16-CE metric is secondary.
WikiText-2 development uses 122 full windows. Development C4 contains 64
document windows, with 2047 targets per window and context reset between
documents. The two models differ in normalization and embedding topology,
so the comparison tests transfer within OPT rather than parameter count alone.

Recovery comparisons use the same token prefixes, teacher objective, fixed
supports and update budget for every arm. The context experiment compares
the same input text split into 512-token segments or retained as 2048-token
windows. Internal segment-boundary targets are excluded in the long arm to
match targets exactly; teacher and student context still change together.
Four million input tokens means 4,194,304 tokens and 1024 updates here.
Teacher computation and host offload belong to preprocessing, and concurrent
laptop wall times are resource diagnostics rather than controlled speed tests.

Independent construction uses disjoint calibration documents for seeds
5/6/7 after freezing the recipe, comparators, workload, hardware and contrast
families. The complete endpoint family was constructed and sealed before
opening the reserved 256 C4 document windows. In addition to each model's minimum
development-cost control, a prespecified secondary head/FFN control uses
0.85 on 125M and 0.90 on 350M to examine a larger quality margin. These controls
receive the same full evaluations and enter the same multiplicity families;
they cannot replace a failed primary comparison. This
[documented extension](validation/MAIN_QUALITY_MARGIN_CONTROL_EXTENSION.md)
was fixed before any independent construction or prediction.
These documents and the new calibration groups are sampled from the cached
C4 training shard, conditional on tokenized length exceeding 2048. They are
held out from this project's construction and tuning, not the official C4
validation split. Document IDs and exact text hashes are disjoint; semantic
near-duplicates and original model-pretraining overlap are not excluded.
Official C4 validation is evaluated separately using its pinned standard loader.
The declared analysis jointly resamples documents across the three fixed
pipelines, using 50,000 draws and prespecified multiplicity correction.
It never flattens pipelines and documents into pseudo-independent samples.
Pipeline-specific gates and the conditional average interval are reported
separately. Standard concatenated WikiText-test/C4-validation windows are
descriptive benchmarks, not independent-document confidence intervals.

Downstream evaluation uses full pinned PIQA, HellaSwag and ARC-Easy tasks,
zero demonstrations and unchanged prompts. Primary metrics are PIQA raw
accuracy and HellaSwag/ARC-Easy normalized accuracy; both metrics are retained.
Paired item intervals condition on the fixed pipelines and the benchmark
item-sampling approximation, not on an independently sampled population of
model checkpoints. Previous task results remain development history.

The practical noninferiority margin is two absolute accuracy percentage
points. A family passes only if every pipeline's point difference and the
multiplicity-adjusted conditional-average lower bound meet the margin.
Failure of that confidence-bound criterion can reflect uncertainty; it does
not, by itself, demonstrate inferiority. We distinguish observed pointwise
margin failures from inconclusive intervals when reporting the main tests.

## 6. Independent confirmation results

The entire frozen campaign completed before interpretation. Its twenty
endpoints comprise two dense references and eighteen independently constructed
compressed models. Each endpoint received all three PPL evaluations, all
14,256 items across PIQA/HellaSwag/ARC-Easy, and all twelve cost workloads.
The analysis retains six dense-PPL contrasts, four CC/direct-PPL contrasts
and thirty task contrasts. Bonferroni adjustment uses those complete family
sizes. No recipe, seed, task or comparator was replaced after confirmation.
The [complete report](validation/MAIN_CONFIRMATION_REPORT.md) contains all
seed-specific values, both task metrics and every cost case.

### 6.1 Analytical compression transfers, but the comparator matters

Both CC families pass every PPL point limit on all three datasets and the
reserved-C4 conditional-average interval gate. The table reports geometric-mean
ratios across the three fixed pipelines and family-wise 95% paired-document
intervals. The last column additionally requires all three standard-benchmark
points; it is not inferred from the reserved-C4 interval alone.

| Model | Recipe / role | Reserved-C4 PPL / dense | Family-wise 95% interval | All PPL point limits |
|---|---|---:|---|---|
| OPT-125M | CC, 0.82 | 1.073160 | [1.067367, 1.079816] | Pass |
| OPT-125M | Heads/FFN, 0.825, primary | 1.079073 | [1.070193, 1.089741] | **Fail: one official-C4 point** |
| OPT-125M | Heads/FFN, 0.85, secondary | 1.052269 | [1.045027, 1.061097] | Pass |
| OPT-350M | CC, 0.875 | 1.065296 | [1.060312, 1.070941] | Pass |
| OPT-350M | Heads/FFN, 0.875, primary | 1.061845 | [1.053156, 1.072744] | Pass |
| OPT-350M | Heads/FFN, 0.90, secondary | 1.041725 | [1.036022, 1.048253] | Pass |

![Reserved-C4 independent quality](validation/figures/main_paper/quality.png)

This figure concerns reserved C4 only. The 125M primary structural seed-5
model has official-C4 PPL 29.327311 versus dense 26.563981: a ratio of
1.104025, exceeding 1.10. It therefore fails the complete PPL criterion,
despite passing the reserved-C4 and WikiText criteria. This failure remains
in the primary result; the wider secondary control does not replace it.
Dense reserved-C4 PPL is 24.243258 on 125M and 20.351180 on 350M; dense
WikiText-test PPL is 27.655869 and 22.002206, respectively. These are the
matched main references, not the different development-split references.

The CC/direct reserved-C4 ratios are:

| Model / comparator | CC / direct PPL | Family-wise 95% interval | All-seed CC-superiority gate |
|---|---:|---|---|
| 125M / primary 0.825 | 0.994520 | [0.990269, 0.998348] | Pass |
| 350M / primary 0.875 | 1.003250 | [0.996938, 1.008258] | Fail |
| 125M / secondary 0.85 | 1.019852 | [1.016290, 1.023025] | Fail |
| 350M / secondary 0.90 | 1.022628 | [1.018887, 1.025977] | Fail |

Thus a small 125M quality advantage is confirmed against its primary control,
but that comparator is not fully PPL-eligible. The advantage does not transfer
to the 350M primary comparison. Both wider controls have lower reserved-C4
PPL than CC. Satisfying a common tolerance must not be described as equal
accuracy or evidence that CC dominates structural pruning.

### 6.2 Full tasks distinguish compatibility from inconclusive evidence

Every one of the thirty task contrasts satisfies the per-pipeline pointwise
margin of minus two percentage points. Twenty-four also pass the adjusted
conditional-average interval criterion. The six remaining contrasts have
intervals crossing the margin; none has an observed pipeline point below
the margin. These six are inconclusive for the declared noninferiority test,
not demonstrations that compression loses more than two points.

| Candidate versus dense | Task / primary metric | Average difference (pp) | Family-wise 95% interval (pp) |
|---|---|---:|---|
| 125M heads/FFN 0.825 | PIQA / raw accuracy | -0.617 | [-2.067, 0.871] |
| 125M heads/FFN 0.825 | ARC-Easy / normalized accuracy | -1.150 | [-2.441, 0.140] |
| 350M CC 0.875 | ARC-Easy / normalized accuracy | -0.954 | [-2.329, 0.407] |
| 350M heads/FFN 0.875 | PIQA / raw accuracy | -1.070 | [-2.394, 0.254] |
| 350M heads/FFN 0.875 | ARC-Easy / normalized accuracy | -1.108 | [-2.483, 0.295] |
| 350M heads/FFN 0.90 | ARC-Easy / normalized accuracy | -1.024 | [-2.301, 0.243] |

The 125M CC family and the prespecified 0.85 head/FFN family pass all three
dense-relative task tests and all three CC/direct task tests. The primary
125M comparison does not pass the whole task family because of its direct
control. Neither 350M comparison passes the whole family, although every
CC/direct task contrast is noninferior under the declared margin. Passing
noninferiority permits a bounded loss; for example, the 350M CC HellaSwag
difference is -1.162 pp, with interval [-1.757, -0.581], which remains within
the permitted two-point loss.

![125M full-task confirmation](validation/figures/main_paper/tasks_opt-125m.png)

![350M full-task confirmation](validation/figures/main_paper/tasks_opt-350m.png)

These intervals condition on the three fitted pipelines and the benchmark
item-sampling approximation. They do not establish equivalence over future
calibration seeds, model checkpoints, benchmark clusters or task distributions.

### 6.3 Fewer columns do not deliver a qualifying cost win

All 144 actual cell-area-times-modeled-cycle ratios exceed one: four declared
pairs, three calibration pipelines and twelve workloads. The table preserves
both comparator roles and summarizes the prespecified opportunity case,
prefill 128 at 256 FP16 input words per clock. Ranges are pipeline spread,
not confidence intervals. Cost below one favors CC.

| Model / comparator | Actual cost ratio | Cycle-only, imposed equal area | Synthetic free-selection / direct-area ratio |
|---|---|---|---|
| 125M / primary 0.825 | 1.032567–1.035181 | 1.008411–1.010964 | 1.004363–1.006900 |
| 350M / primary 0.875 | 1.032818–1.035611 | 1.008657–1.011384 | 1.005075–1.007804 |
| 125M / secondary 0.85 | 1.009137–1.011628 | 0.985529–0.987962 | 0.981573–0.983996 |
| 350M / secondary 0.90 | 1.006409–1.008727 | 0.982865–0.985129 | 0.979375–0.981642 |

The primary 125M cost comparison is a raw deployment comparison, not a
negative cost claim at fully matched PPL: its direct control failed one
standard-benchmark limit. The 350M primary pair does meet all PPL criteria,
so its 3.28–3.56% higher short-prefill cost and unfavorable sign in every
workload establish a **PPL-constrained** negative boundary. Its inconclusive
task tests prevent extending that claim to the complete downstream criterion.

The prespecified secondary 125M pair satisfies all declared PPL and task
criteria, while CC costs 0.91–1.16% more at the opportunity workload and
more on every seed in all twelve workloads. This is a quality-compatible
secondary negative result. It remains secondary, and it does not certify
the global minimum cost among untested structural or CC allocations.
The secondary 350M cost result is likewise unfavorable, with its task
qualification limited by ARC-Easy uncertainty.

![All primary cost cases](validation/figures/main_paper/cost_primary.png)

![All prespecified secondary cost cases](validation/figures/main_paper/cost_secondary.png)

The original decision JSON reserves its `joint_positive_cross_scale_case`
field for primary workloads. A secondary entry's false value is therefore
not itself a numerical cost verdict. The explicit raw ratios above show
that these secondary costs are also unfavorable. No primary joint positive
case passes the frozen rules.

### 6.4 The measured boundary identifies what a redesign must change

The optimized packed implementation has 2.395448% more standard-cell area
than the optimized direct implementation. Against the secondary 125M
control, CC saves 1.20–1.45% modeled cycles at the opportunity workload.
Its allowable area premium is only 1.218–1.468%; winning on all three fixed
pipelines requires staying below the smallest allowance, **1.218%**. At
unchanged cycles, this corresponds to more than **1.149% reduction of the
current packed cell area**. This is a target for a new implementation,
not an achieved circuit. For the secondary 350M control, the respective
allowances are 1.510–1.743%, with task compatibility still inconclusive.

An ordered sensitivity decomposition makes the costs explicit. Write
$a=A_{\rm CC}/A_{\rm direct}$, $c=C_{\rm CC}/C_{\rm direct}$ and
$o=C_{\rm oracle}/C_{\rm direct}$. Then

$$
ac-1=(a-1)c+(c-o)+(o-1).
$$

For the secondary 125M opportunity case, these terms span +2.361–2.367,
+0.396–0.397, and -1.843 to -1.600 percentage points of direct cost.
The equality holds within each pipeline; extrema across different terms
must not be added as if they came from one pipeline. These are ordered
counterfactual differences, not independently measured area or runtime
components. The oracle remainder contains all endpoint and schedule
differences left by the oracle, rather than only arithmetic.

The contrast with the primary 350M pair is informative. Even its free-selection
oracle costs more on every pipeline in all twelve workloads, assuming the
measured direct cell area and fixed tiling/arithmetic/serial contract.
Improving only selector service cannot rescue that particular pair under
those assumptions. In the secondary short-prefill cases the oracle is
favorable, so a blanket impossibility claim would be false. The
[complete break-even table](validation/MAIN_BREAK_EVEN_REPORT.md) and
[all ordered decompositions](validation/MAIN_COST_COMPONENTS_REPORT.md)
retain all 144 cases, including those qualifications.

## 7. Functional validity and limitations

The final mapping implementation passes 72 real packed projections from
three historical artifacts, including an aggressive budget with 48 modified
projections. Shape/schedule assembly exactly reproduces 180 historical
cases. The common constructor additionally reproduces the full historical
batch and head/FFN endpoints exactly on both models, including dense moments
and the checked grouping/candidate scores. These development replays complete
before new calibration is opened and do not evaluate new quality data.
Importing a helper that passes unit tests is not a substitute for this full
pipeline replay.

Independent confirmation adds 138 real packed-projection checks across the
six CC endpoints and 240 endpoint/workload cost rows. All mapping checks
pass. The largest absolute probe error is 2.8611e-5, and the largest error
divided by its elementwise tolerance is 0.05140. These finite probes supplement
the support/layout invariants; they do not certify whole-model RTL/GPU
bitwise equivalence.

GPU quality uses PyTorch FP16 deployment and its kernel accumulation/reduction
behavior. Disabling TF32 does not disable the backend's default permission
for reduced-precision FP16 GEMM reductions; the exact kernel selected for each
matrix is not traced. See the [precision note](validation/MAIN_NUMERICAL_PRECISION_NOTE.md).
The circuit
oracle uses ordered FP16-input/FP32 fused accumulation. Mapping agreement
within tolerance and connected RTL tests do not prove whole-model bitwise
quality equivalence between those arithmetic behaviors. The process library,
typical corner and global-route parasitics also limit physical inference.

The [evidence campaign](validation/PAPER_MAIN_RESULT_GATES.md) is complete;
the broad positive accelerator claim is not established. The study covers
two small OPT checkpoints, fixed three-pipeline inference, a finite development
grid and one physical run per circuit at a typical corner. The two models'
topologies differ, so their results are not a pure parameter-scaling law.
The final circuit evidence uses global-route parasitics and ideal zero-delay
connectivity certification, not detailed-route multi-corner signoff or a
fabricated chip. Memory banking, global wires, nonlinear operators and
whole-system energy remain outside the measured boundary.

The unsuccessful direction screens in Appendix A also have explicit scope.
Strict shared selection trades quality for fewer live inputs; lossless
broadcast is a different mechanism. Equal recovery removes the apparent
unique feasibility of CC at the tested aggressive budget. The larger-model
screen and hybrid-allocation studies are development evidence, not new
independent main families. None excludes redesigned allocation, FC1/V packing,
overlapped input reuse, quantization or a different array architecture.
Those changes would require new frozen recipes and new confirmation data.

## 8. Conclusion

Calibration-based analytical compensation can preserve language-model quality
without recovery training, and the fixed CC recipe transfers its PPL limits
to all six new pipelines. That result does not make LS novel or establish a
Transformer-specific advantage over CNNs. A small confirmed 125M PPL advantage
depends on the comparator; coupling structural changes across the graph
changes both the feasible quality boundary and execution cost.

Within the tested execution contract, no declared comparison yields a joint
quality-and-cost win. The most completely qualified secondary 125M case saves
modeled cycles, but its circuit-area premium exceeds its allowance. The 350M
primary pair remains more expensive even under its stated free-selection
sensitivity, with downstream noninferiority still incompletely resolved.
The resulting contribution is a reproducible, explicitly limited feasibility
boundary and quantitative redesign targets. It supports a measurement paper;
it does not demonstrate whole-chip acceleration or prove the direction a
universal dead end.

## Reproducibility and evidence

- [Complete independent results](validation/MAIN_CONFIRMATION_REPORT.md)
- [All statistical and cost records](validation/results/main_confirmation_analysis.json)
- [Successful CPU replay of stored evidence](validation/results/main_artifact_reproduction.json)
- [Archive restoration and reproduction scope](validation/ARTIFACT_REPRODUCTION.md)
- [Completed progress and historical studies](ProposalC_Main_Result_Progress.md)
- [Claim-to-evidence map](validation/PAPER_CLAIM_EVIDENCE_MAP.md)
- [Independent endpoint execution contract](validation/MAIN_ENDPOINT_EXECUTION_CONTRACT.md)
- [Statistical specification](validation/CONFIRMATION_STATISTICAL_SPECIFICATION.md)
- [Execution assumptions and lower bounds](validation/EXECUTION_BOUNDARY_ANALYSIS.md)
- [Preserved context execution extension](validation/CONTEXT_MEMORY_EXECUTION_EXTENSION.md)
- [Preserved native-driver failure and unchanged retry](validation/MAIN_NATIVE_FAILURE_CONTINUATION.md)
- [Task-environment routing correction before evaluation](validation/MAIN_TASK_ENVIRONMENT_CONTINUATION.md)
- [Source, launch, checkpoint and result records](validation/results/)
- [Core primary-reference BibTeX](ProposalC_References.bib)

All current model runs fit the local 6 GB GPU through serialized execution;
this resource observation does not establish that the same setup suffices
for a modern 7B-model hardware evaluation. Dataset/model caches are excluded
from version control; manifests preserve their revisions and identities.

The completed CPU replay checks sixty raw result hashes, finite stored task
samples, every one of the forty 50,000-draw paired calculations, all 144 cost
ratios and the original decisions, with absolute floating tolerance 1e-12.
It loads no model or external cache. This is a replay of stored evidence,
not a clean-machine repeat of model predictions or physical design.
Sixty-seven large text/netlist files are distributed as deterministic gzip
archives; decompression reproduces their original bytes and SHA-256 hashes.
The original native CUDA failure, unchanged retry and interpreter-routing
continuation remain preserved. No failed numerical evidence was replaced
by a favorable rerun.

## References

The linked BibTeX file retains complete author lists and accessed-version notes.
Additional hardware sources are linked in Section 2 and its primary-source audits.

- Chun-Ting Chen, HanGyeol Mun, Jian Meng, Mohamed S. Abdelfattah, Jae-sun Seo. 2025. [Hybrid Systolic Array Accelerator with Optimized Dataflow for Edge Large Language Model Inference](https://arxiv.org/abs/2507.09010v1). ISLPED 2025; inspected arXiv version.
- Luigi Altamura, Alessio Cicero, Mateo Vázquez Maceiras, Mohammad Ali Maleki, Pedro Trancoso. 2026. [SISA: A Scale-In Systolic Array for GEMM Acceleration](https://arxiv.org/abs/2603.29913v1). Euro-Par 2026, LNCS 16781, pages 359–372; inspected arXiv version.
- Jinhyeok Kim, Yejoon Lee, Jaeyoung Do. 2026. [Unified Static-Dynamic Pruning for Efficient LLM Inference](https://arxiv.org/abs/2607.21985v2). PVLDB 19(11); inspected arXiv version.

- Roberto L. Castro, Andrei Ivanov, Diego Andrade, Tal Ben-Nun, Basilio B. Fraguela, Torsten Hoefler. 2023. [VENOM: A Vectorized N:M Format for Unleashing the Power of Sparse Tensor Cores](https://arxiv.org/abs/2310.02065v1). SC 2023; inspected arXiv version.
- Cong Guo, Bo Yang Hsueh, Jingwen Leng, et al. 2020. [Accelerating Sparse DNN Models without Hardware-Support via Tile-Wise Sparsity](https://arxiv.org/abs/2008.13006v1). SC 2020; inspected arXiv version.

- Cameron Barker, Andreas Paraskeva, Jan N. van Rijn, Elliot J. Crowley, Henry Gouk. 2026. [Heterogeneous Structured Pruning Under Resource Constraints for Hardware-Efficient Large Language Models](https://arxiv.org/abs/2610.15781v1). arXiv preprint arXiv:2610.15781v1.
- Younes Hourri, Mohammad Mozaffari, Maryam Mehri Dehnavi. 2026. [PATCH: Learnable Tile-level Hybrid Sparsity for LLMs](https://arxiv.org/abs/2509.23410v5). arXiv preprint arXiv:2509.23410v5.
- Ayoub Ghriss. 2026. [S3: Structured Sparsity Specification](https://arxiv.org/abs/2604.11315v1). arXiv preprint arXiv:2604.11315v1.
- Junyi Wu, Chao Fang, Zhongfeng Wang. 2026. [SnipSnap: A Joint Compression Format and Dataflow Co-Optimization Framework for Efficient Sparse LLM Accelerator Design](https://arxiv.org/abs/2509.17072). Proceedings of the 31st Asia and South Pacific Design Automation Conference.
- Susan Zhang, Stephen Roller, Naman Goyal, et al. 2022. [OPT: Open Pre-trained Transformer Language Models](https://arxiv.org/abs/2205.01068). arXiv preprint arXiv:2205.01068.
- Colin Raffel, Noam Shazeer, Adam Roberts, et al. 2020. [Exploring the Limits of Transfer Learning with a Unified Text-to-Text Transformer](https://www.jmlr.org/papers/v21/20-074.html). Journal of Machine Learning Research.
- Stephen Merity, Caiming Xiong, James Bradbury, Richard Socher. 2016. [Pointer Sentinel Mixture Models](https://arxiv.org/abs/1609.07843). arXiv preprint arXiv:1609.07843.
- Yonatan Bisk, Rowan Zellers, Ronan Le Bras, Jianfeng Gao, Yejin Choi. 2020. [PIQA: Reasoning about Physical Commonsense in Natural Language](https://arxiv.org/abs/1911.11641). Proceedings of the AAAI Conference on Artificial Intelligence.
- Rowan Zellers, Ari Holtzman, Yonatan Bisk, Ali Farhadi, Yejin Choi. 2019. [HellaSwag: Can a Machine Really Finish Your Sentence?](https://aclanthology.org/P19-1472/). Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics.
- Peter Clark, Isaac Cowhey, Oren Etzioni, et al. 2018. [Think You Have Solved Question Answering? Try ARC, the AI2 Reasoning Challenge](https://arxiv.org/abs/1803.05457). arXiv preprint arXiv:1803.05457.
- H. T. Kung, Bradley McDanel, Sai Qian Zhang. 2019. [Packing Sparse Convolutional Neural Networks for Efficient Systolic Array Implementations: Column Combining Under Joint Optimization](https://www.eecs.harvard.edu/~htk/publication/2019-asplos-kung-mcdanel-zhang.pdf). Proceedings of the Twenty-Fourth International Conference on Architectural Support for Programming Languages and Operating Systems.
- Jeff Pool, Chong Yu. 2021. [Channel Permutations for N:M Sparsity](https://proceedings.neurips.cc/paper/2021/hash/6e8404c3b93a9527c8db241a1846599a-Abstract.html). Advances in Neural Information Processing Systems.
- Elias Frantar, Dan Alistarh. 2023. [SparseGPT: Massive Language Models Can Be Accurately Pruned in One-Shot](https://arxiv.org/abs/2301.00774). Proceedings of the International Conference on Machine Learning.
- Mingjie Sun, Zhuang Liu, Anna Bair, J. Zico Kolter. 2024. [A Simple and Effective Pruning Approach for Large Language Models](https://arxiv.org/abs/2306.11695). International Conference on Learning Representations.
- Yingtao Zhang, Haoli Bai, Haokun Lin, Jialin Zhao, Lu Hou, Carlo Vittorio Cannistraci. 2024. [Plug-and-Play: An Efficient Post-training Pruning Method for Large Language Models](https://proceedings.iclr.cc/paper_files/paper/2024/hash/db6ccc979860d7a233ecaf588bb23512-Abstract-Conference.html). International Conference on Learning Representations.
- Saleh Ashkboos, Maximilian L. Croci, Marcelo Gennari do Nascimento, Torsten Hoefler, James Hensman. 2024. [SliceGPT: Compress Large Language Models by Deleting Rows and Columns](https://arxiv.org/abs/2401.15024). International Conference on Learning Representations.
- Jialong Guo, Xinghao Chen, Yehui Tang, Yunhe Wang. 2025. [SlimLLM: Accurate Structured Pruning for Large Language Models](https://proceedings.mlr.press/v267/guo25a.html). Proceedings of the 42nd International Conference on Machine Learning.
- Lancheng Zou, Shuo Yin, Zehua Pei, Tsung-Yi Ho, Farzan Farnia, Bei Yu. 2025. [PermLLM: Learnable Channel Permutation for N:M Sparse Large Language Models](https://openreview.net/forum?id=V13dSX1wAs). Advances in Neural Information Processing Systems.
- Chao Fang, Aojun Zhou, Zhongfeng Wang. 2022. [An Algorithm-Hardware Co-Optimized Framework for Accelerating N:M Sparse Transformers](https://arxiv.org/abs/2208.06118). IEEE Transactions on Very Large Scale Integration (VLSI) Systems.

## Appendix A. Completed development studies

### A.1 A strong structural control changes the recovery conclusion

All equal-context recovery trajectories have completed and passed source,
data, support, frozen-parameter and update-count audits.

| OPT-125M endpoint, 4,194,304 recovery input tokens | WikiText PPL | C4 PPL | Both within +10% |
|---|---:|---:|---|
| Original dense, no recovery | 28.80283 | 23.26959 | Reference |
| CC + teacher KL | 31.60261 | 24.97950 | Yes |
| Coupled heads/FFN + teacher KL | 31.49644 | 25.29926 | Yes |
| Fine FFN allocation + teacher KL | 32.69637 | 26.13519 | No |
| Quadratic FFN allocation + teacher KL | 32.24622 | 26.09987 | No |
| SliceGPT, width 512 + teacher KL | 42.67706 | 36.06998 | No |

CC beats both FFN-only controls on both datasets. That apparent conclusion
does not survive the coupled head/FFN baseline: CC is 0.337% worse on WikiText
and 1.264% better on C4, with only a 0.467% geometric-mean advantage. The
nominal C4 ratio interval is [0.980176, 0.994062], conditional on one pipeline
and 64 development documents. It does not establish two-dataset dominance
or independent calibration transfer. The earlier 1 Mi-token endpoint favors
CC on both datasets, but WikiText reverses by 4 Mi tokens.

![Matched CC and head/FFN trajectories](validation/figures/context_packing_vs_heads/comparison.png)

The poor SliceGPT result is specific to the tested width and calibration/
recovery protocol. OPT-350M's pinned SliceGPT adapter rejects its post-LN
topology; an unsupported implementation is not evidence that every SliceGPT
adaptation fails. Recovery therefore cannot be presented as a unique CC
feasibility result at this budget.

[Full long-context audit](validation/CONTEXT_STRONG_CONTROLS_REPORT.md).

### A.2 Sharing selections trades quality for actual input reduction

The mask audit exactly reproduces 252 recorded supports. Selected examples
from the frozen direction-A screen illustrate the boundary:

| Model | Shared row count k | Clustering | FC2 input volume / original | WikiText PPL | C4 PPL |
|---|---:|---|---:|---:|---:|
| OPT-125M | 1 | No | 0.93644 | 29.97810 | 24.48210 |
| OPT-125M | 8 | Yes | 0.79855 | 35.78736 | 27.64165 |
| OPT-350M | 1 | No | 0.99989 | 24.03739 | 20.82699 |
| OPT-350M | 8 | Yes | 0.93174 | 28.53714 | 23.18896 |

These are fixed-screen examples, not selected confirmation endpoints. Every
tested shared-selection k at least four fails the quality limit in that
screen. Clustering does not restore k=1 quality. Near-unity input volume at
350M explains why fewer stored columns can provide little service reduction.
The 125M exception also matters: some globally unused producers can be
eliminated, so a blanket claim of zero input saving would be false. Any
changed-shape deployment still requires its own numerical/quality check.

Row clustering is not automatically free for the FC2 projections packed in
this screen. Permuting FC1 output channels can be canceled by permuting FC2
inputs, but permuting FC2 outputs changes residual-stream coordinates and
must respect all consumers and normalization. The clustering pilot maps its
mask back to the original row order for evaluation. It does not establish a
zero-cost physical output permutation or scatter network.

[Complete occupancy and quality study](validation/SELECTION_OCCUPANCY_REPORT.md).

### A.3 Hardware improvements must be offered to both platforms

The broadcast span in this section is a circuit-distribution parameter,
distinct from the shared-selection row count in Appendix A.2. Broadcasting
candidate inputs across several rows preserves each row's original selector
and weights; it does not force those rows to select the same candidate.
Consequently, these lossless distribution changes do not inherit the
shared-mask screen's quality loss. Their net area effect is measured for the
whole connected implementation, not inferred from a 1/k selector-bit rule.

Ten completed circuits pass setup, hold and electrical checks at the common
10 ns target. Independent RTL/mapped simulations check arithmetic and
forwarding; the final buffered-netlist certificate checks ideal zero-delay
connectivity against the simulated parent. These are distinct checks.

| Connected design | Direct cell area (um²) | Two-candidate cell area (um²) |
|---|---:|---:|
| Original one-row propagation | 156,754.864 | 162,815.940 |
| Broadcast across 4 rows | 152,585.846 | 157,210.256 |
| Broadcast across 8 rows | 149,909.354 | 155,184.932 |
| Predecode across 4 rows | 152,333.412 | 154,517.804 |
| Predecode across 8 rows | 150,580.738 | 153,500.354 |

![All ten completed connected implementations](validation/figures/certified_hardware/areas.png)

Cell area is not die area; all flows use the same die. Each point is one
physical implementation run, not a mean over placement seeds or process
corners. The annotated values and final-netlist identities are retained in
the figure's provenance record.

The original 3.8666% area premium exceeds the old frontier's maximum robust
3.338% logical allowance. Broadcast reduces both designs' cost. At 128-token
prefill with 256 input words/clock, fixing both designs to k=4 gives a worst-seed
ratio of 0.99738, apparently favorable. Allowing each platform to choose its
best of the six original/broadcast circuits changes the ratio to 1.00219.
All twelve workloads in that six-circuit comparison are unfavorable. This is a small
numerical margin and a development sensitivity, not a whole-chip finding.

![Effect of the hardware comparator](validation/figures/broadcast_comparator_effect/comparison.png)

The four additional candidate-predecode circuits now complete under the
same constraints. The old frontier's robust 128-token/B=256 prefill cost ratio
becomes 0.991307; short decode is approximately 0.99345. Long prefill and
long decode remain unfavorable. These gains below 1% use the older FFN-only
quality comparator. The completed joint head/FFN comparison removes them.
At short prefill with bandwidth 256, the original batch CC family costs
1.03139--1.03414 times the final 125M structural reference and
1.03207--1.03630 times the final 350M reference. All 24 model/workload cases
are unfavorable after the full refinement. These remain development
comparisons; independent confirmation is a separate stage.

[Six-circuit frontier](validation/BROADCAST_FRONTIER_REPORT.md),
[ten-circuit frontier](validation/IMPLEMENTATION_FRONTIER_REPORT.md), and
[final certified netlists](validation/results/certified_hardware_catalog.json).

### A.4 Scale and preprocessing do not yet supply a main win

The historical OPT-1.3B screen passes quality at 90% and 87.5% for both
methods, but has only one calibration seed and an FFN-only structural
comparator. At 87.5%, the C4 CC/direct ratio is approximately 0.9984 with a
nominal interval containing one. After correcting generation work and
including the six completed circuits, all twelve cost-frontier ratios exceed
one; the best is 1.01793. This does not establish a scaling law.

The no-gradient OBS survivor transfer now completes all three OPT-350M
development seeds at an 87.5% block budget, keeping groups, allocation and
LS compensation fixed. It improves both datasets for every seed and removes
the original seed-2 WikiText quality failure:

| Seed | Original WT PPL | OBS + LS WT PPL | Original C4 PPL | OBS + LS C4 PPL | New point passes both |
|---:|---:|---:|---:|---:|---|
| 0 | 24.72323 | 24.17062 | 21.20397 | 20.95679 | Yes |
| 1 | 24.95902 | 24.14797 | 21.30026 | 20.97190 | Yes |
| 2 | 25.56309 | 24.48549 | 21.32031 | 20.97981 | Yes |

![All three survivor-transfer seeds](validation/figures/opt350_survivor_transfer/comparison.png)

The exact original values are retained in the [raw transfer ledger](validation/results/opt350_cheap_transfer.jsonl).
This is a development quality improvement at unchanged declared execution
layout. Whether it lowers the same-quality cost depends on the stronger
structural grid and connected implementations. Neither is omitted because
the new quality result is favorable.

The inexpensive batch support rule previously improved a fresh-document
125M result relative to its earlier support rule. That is evidence about
preprocessing and quality, not an accelerator win or algorithmic firstness.
The complete two-refit batch transfer now passes both original development
quality limits on all three seeds of both models:

| Model / retention | Seed | WT PPL | C4 PPL |
|---|---:|---:|---:|
| OPT-125M / 0.82 | 0 | 31.02591 | 24.93400 |
| OPT-125M / 0.82 | 1 | 30.81563 | 25.05282 |
| OPT-125M / 0.82 | 2 | 31.14023 | 25.01607 |
| OPT-350M / 0.875 | 0 | 24.16633 | 20.92193 |
| OPT-350M / 0.875 | 1 | 24.04385 | 20.94255 |
| OPT-350M / 0.875 | 2 | 24.42770 | 20.94291 |

These are development results. Improvements over diagonal OBS at 350M are
small, and an extra refit is required. The
[declared lower CC grid](validation/BATCH_LOWER_BOUNDARY_EXTENSION.md)
tests whether this gain permits a cheaper quality-eligible endpoint. All
fifteen added endpoints have completed. On 125M, 0.775 fails all seeds and
0.80 fails two seeds. On 350M, 0.80 and 0.825 fail all seeds; 0.85 passes two
but fails seed 2's WikiText gate (25.11840 versus a 25.06707 limit).
Consequently, the all-seed eligible batch budgets remain 0.82 and 0.875.

All three 350M head/FFN seeds pass at 0.90, leaving substantial quality
slack. The completed 0.80/0.825/0.85/0.875 extension finds that 0.875 passes
all three seeds, whereas every tested lower budget fails WikiText. At 0.875,
WT PPL is 24.24802/24.39004/24.64510 and C4 PPL is
20.69183/20.84351/20.73346. This is a measured grid boundary, not a proof
that no untested allocation below 0.875 can pass.
The 125M grid passes at 0.85 but fails its all-seed rule at 0.82. All twelve
[additional structural midpoint endpoints](validation/OPT125_HEAD_MIDPOINT_PROTOCOL.md)
have now completed. The 0.825 family passes all seeds, with WT PPL
31.17360/31.32728/31.64749 and C4 PPL 24.99804/25.23394/25.10091.
It is the minimum-cost measured eligible structural family in all twelve
workloads. Its narrow WikiText margin motivated the prespecified secondary
control described in Section 5, without dropping this primary comparator.
The seed-0 350M head/FFN endpoint at 0.90 retains 324 of 384 attention heads and 91,136 of 98,304 FFN
channels. Its reduced head count also reduces modeled attention/KV work;
nominal projection-tile retention alone cannot capture this advantage.

Two execution sensitivities accompany the actual cost: exact omission of
candidates unused by any selected row in a tile, and a deliberately optimistic
oracle with free row-dependent selection and direct-macro area. The latter
is not implementable evidence. It tests whether selection optimization alone
could change the conclusion while the tested arithmetic, tiling, preload and
serial operator schedule remain fixed, and while cell area is no smaller
than the measured direct reference. That area is not a proven lower bound
on every possible circuit. See the
[oracle protocol](validation/PERFECT_SERVICE_ORACLE_PROTOCOL.md).

![Complete current development grid](validation/figures/development_boundary/quality_cost.png)

The figure includes all 72 pipeline/budget points in the current symmetric
batch/head grid, including quality failures. Circles identify the selected
development budgets. Lines connect descriptive pipeline-average points and
do not certify an unmeasured interpolation. At the selected measured direct
cell area, the synthetic free-selection oracle loses on every seed in 9 of
12 workloads for 125M and all 12 for 350M. The short-prefill/B=256 ratios are
1.00321--1.00588 and 1.00436--1.00847, respectively. These secondary
development sensitivities preserve the arithmetic/tiling/serial-service
contract and are not a global circuit lower bound.

[Complete refined frontier](validation/REFINED_DEVELOPMENT_FRONTIER_REPORT.md)
and [all actual/oracle service records](validation/results/refined_service_sensitivities.json).

# When Does Post-Training Column Combining Pay Off on Systolic Arrays?

**Working research position, 9 November 2026. The declared Phase 4 campaign is complete.** This is an updated evidence map and paper plan. Earlier proposals and slides are preserved. The linked experiment reports, rather than this planning snapshot, are authoritative for numerical results.

## Overview

The research question has shifted from whether Transformer columns can be combined to: **at the same quality requirement, can the computational savings pay for selectors, input delivery, and routing?** This is more amenable to rigorous testing than assuming Transformers are easier to compress than CNNs.

The most important favorable and unfavorable evidence is as follows:

- **Fair baselines changed the OPT-125M conclusion.** After giving channel pruning the same per-layer sensitivity allocation and LS compensation, its mean WT PPL at the 87.5% budget is 30.06, versus 30.23 for CC. The full fine grid covers two main methods, 13 budgets, and three development seeds. Requiring every seed on both datasets to pass, both methods need at least 4,608 / 4,404 tiles for the +5% / +10% PPL gates. The current implementation therefore saves no work to pay for the additional input network. Fresh-C4 confirmation at the frozen 4,404-tile point is complete: both methods pass +10% with both new seeds, and the upper endpoints of their paired intervals remain below the gate. The between-method comparison still shows no clear advantage.
- **Three-seed OPT-350M validation is complete and gives a stricter conclusion than a single run.** At 87.5%, mean WT PPL is 25.08 for CC and 26.21 for channel pruning, but CC fails the +10% WT gate on the third seed. At 90%, CC passes all three seeds on both datasets; channel pruning fails WT on one seed. Selecting from tested 90%/87.5%/85% budgets and the uncompressed reference gives minimum counts of 16,576 CC tiles and 18,432 channel-pruning tiles. Untested channel-pruning configurations between 90%-100% might pass. This is neither a continuous-optimum comparison nor independently confirmed on fresh data.
- **Break-even analysis now yields conditional numbers.** On the tested 350M frontier, equal frequency and PE count leave 1,856 additional work units. Extrapolating the area ratio of the 16-receiver macro to equal-area arrays leaves approximately 1,022.16 work units and a zero-additional-stall linear-work ratio of 1.05613x. This is a budget an implementation must satisfy, not achieved speed. The matched-quality 125M comparison has no such work margin.
- **75% remains too aggressive.** Neither model meets the requirements at this budget in the current results. Although CC loses less quality than channel pruning on OPT-350M, comparatively better quality does not mean the gate passes.
- **Full downstream tasks are complete.** Five OPT-125M configurations completed 15 full zero-shot evaluations across PIQA, HellaSwag, and ARC-Easy. At 87.5% and 75%, all 12 paired accuracy-difference intervals for CC versus channel pruning include zero. Neither method can currently be declared the winner on these tasks; failure to detect a difference does not establish equivalence.
- **Larger groups did not improve quality.** With the same per-layer budgets, alpha=2/4/8 gives WT PPL 29.98/32.26/34.62 at the 87.5% total budget and 35.65/44.03/57.43 at 75%. Hardware area also grows with alpha, so alpha=2 remains the main setting. This conclusion is limited to the tested fixed allocation and group extension.
- **Input demand falls much less than compute-slot count.** At alpha=2 and the 87.5% total budget, the 12 compressed FC2 layers retain 62.5% of weight slots, but their masks still select approximately 93.7% of original input dimensions. Each packed group within a 128-row tile selects an average of 1.50 inputs. These are input selections counted from verified masks, not DRAM accesses or array cycles.
- **Synthesizable RTL and open-source-tool evidence exist, but chip acceleration is unproven.** A single floating-point unit adds approximately 4.11%/8.25%/19.38% area at alpha=2/4/8; all four versions, including direct input, miss the original 5 ns target. A subsequently declared 16-receiver shared-broadcast study passes timing and electrical checks at a common 10 ns target, with **4.34%/5.86%/10.16%** area increases relative to its own direct-input baseline. The two studies have different interfaces, physical scope, and targets. The later study neither erases the earlier failures nor permits adding the area percentages.
- **The hybrid allocator shows a useful but limited signal.** Nine comparisons are complete. At all three budgets, hybrid WT/C4 PPL is lower than that of both pure methods in the matched candidate space. At 85%, for example, WT PPL is 30.50 for hybrid, 30.93 for pure CC, and 31.50 for channel pruning. This uses only one development seed; 75% still fails and input cost is unvalidated. HSP already covers general heterogeneous pruning and budget allocation, so these results do not establish the first hybrid allocator.
- **All 9/9 component ablations are complete.** At the 87.5% budget with the same mask, LS improves WT PPL from 31.67 to 29.98 and C4 from 25.27 to 24.48. Reducing calibration from 128 sequences to 64 or 32 worsens WT/C4 for both methods; this remains a full-pipeline comparison with one development seed. Fixed grouping is slightly better on WT and slightly worse on C4, so there is no consistent grouping winner.

The local RTX 3060 Laptop 6 GB completed full-model evaluation for both models. GPU memory does not currently require rental. Calibration, grouping, and repeated evaluation take more time; one OPT-350M calibration cache took approximately 26 minutes and is reusable across budgets. Hardware synthesis uses CPU/WSL. GPU jobs run serially to avoid memory contention.

## 1. Definitions that prevent misleading claims

For a linear operator, let `W` have shape `m x n`, and let calibration inputs be `X` with shape `n x N`. Partition the original input indices into groups `G_1,...,G_g`, each of size at most alpha. A packed representation keeps at most one weight in each output row and group, storing its value and an index identifying the selected original input.

For output row i, the reconstructed map is

`y_i = sum_j packed_weight[i,j] * x[selected_input[i,j]]`.

Different output rows can select different members of the same group. Channel deletion instead uses one common surviving input set for every row. At moderate budgets, the alpha-2 implementation mixes pairs and singletons; it does not force every operator to half density. Group count, nonzero count, value-slot storage and tiled execution cost are distinct quantities.

There is a narrow representation argument, not an empirical superiority theorem. For a **single fixed projection**, a shared support of g columns can be represented by some one-per-group partition whenever `n <= alpha*g`: place one retained column in each group and distribute the removed columns among the remaining slots. Thus optimization over all feasible partitions and row-wise survivors includes that shared-support solution. Our heuristic RIA partition need not find that solution. More importantly, graph-consistent FFN narrowing saves work in two coupled matrices, so this single-projection inclusion does not prove dominance at the same whole-model hardware budget.

**No-gradient post-training compression** means that masks and compensation use unlabeled calibration activations without backpropagation-based recovery. It does not mean data-free compression or unchanged weights. **Zero-shot task evaluation** separately means zero task examples in the prompt. The paper should not conflate these meanings.

## 2. Why compensation can help, and what remains unknown

For one output row, let S be its retained inputs, D its removed inputs, and `H = XX^T/N` the uncentered second moment. The implemented anchored objective minimizes

`(w' - w)^T H (w' - w) + lambda * ||w'_S - w_S||^2`, subject to `w'_D = 0`.

Its retained solution is

`w'_S = w_S + (H_SS + lambda I)^(-1) H_SD w_D`,

with column-vector notation and `lambda = 0.01 * mean(diag(H))`. Surviving inputs can reconstruct the predictable part of the deleted contribution. This is a known constrained quadratic reconstruction principle, not a new optimizer or a guarantee of full-model quality.

The earlier fixed-support intervention gives a concrete observation: WT PPL changed from 34.28 without compensation to 31.54 with LS; held-out local squared error fell by 31.95%, compared with 3.43% for a mean-only correction. These numbers support a recoverable linear contribution in that experiment. They do not prove that Transformers are inherently easier than CNNs, or that local error always predicts end-to-end loss. The operator-family screen already supplies a counterexample to ranking network interventions by unweighted local reconstruction error alone.

Keep the architecture mechanism question secondary. The current vision pilots have unequal compressed parameter coverage and one calibration split; they belong in limitations/supporting evidence. OPT-350M changes depth, width, normalization placement and embedding projections, so the two OPT checkpoints are not a controlled size-only experiment.

## 3. Evidence contract

| Research claim | Evidence required | Current evidence or scheduled test |
|---|---|---|
| CC preserves more quality at a given hardware-work budget | Same integer tile cap; each method has its own calibration-only sensitivity and LS; all seeds reported | Complete OPT-125M grids: 78 primary points plus 18 fixed-allocation controls; OPT-350M initial 7 points and complete 18-point extension, including 2 initial references |
| CC needs less work at the same quality | Each method's cheapest measured point passing both WT/C4 limits for every development seed | OPT-125M gives equal work at +5% and +10%; OPT-350M +10% gives CC 16,576 versus channel dense fallback 18,432 on the limited measured grid |
| The selected primary pipeline generalizes to unused data | Freeze separate method budgets before viewing 128 new C4 documents; new calibration seeds 3/4 | Both frozen methods pass both fresh C4 point gates and upper-CI gates at 4,404 tiles; paired CC/channel intervals include one |
| Language quality beyond PPL is retained | Full PIQA, HellaSwag, ARC-Easy; fixed zero-shot prompts; paired example intervals | Five pipelines and 15 full task evaluations completed; all 12 matched-budget CC/channel intervals include zero; no equivalence or superiority claim |
| Alpha provides a useful quality/cost tradeoff | Alpha 2/4/8 at identical work and operator allocation; matched hardware measurements | Six quality points completed; alpha 4/8 worsen both datasets at both tested budgets and cost more macro area |
| Mixed choices help beyond a larger candidate set | Same candidate space and solver restricted to pure graph, pure CC and mixed modes | Nine points complete; hybrid improves both PPL datasets at all three budgets, conditional on one seed; 75% still fails +10% |
| Benefit comes from compensation/grouping/data rather than an accidental setting | Same-support LS on/off; fixed/swap/RIA grouping; full-pipeline calibration 32/64/128 | Nine configurations completed and verified; LS improves both PPL datasets, smaller calibration sets worsen both pipelines, grouping order depends on the dataset; one development seed |
| Actual hardware overhead fits within the saved work | Integrated arithmetic/input network plus clock, area and input-delivery constraints | Break-even formulas, frontend, single-PE and integrated broadcast measurements completed; full delivery schedule still missing |

Historical seeds 0/1/2 remain development evidence because their results have been viewed. The new seeds 3/4 check frozen OPT-125M settings; they do not retroactively make every budget a five-seed study. Reused configurations are explicit references, not fresh replicates. Failed attempts remain in the logs and ledgers.

## 4. Fairness and statistics

The physically narrowed FFN baseline selects hidden channels, removes corresponding FC1 rows/bias and FC2 columns, then compensates FC2 with shared-support LS. Its layer allocation uses its own half-FFN sensitivity, the same four teacher-KL sequences and the same discrete quadratic allocation rule as CC. CC retains a different eligible operator space; that difference must remain visible even when total tiles match.

Report two comparisons separately:

1. **Matched work:** compare PPL and task accuracy at the same realized 128-square tile count.
2. **Matched quality:** compare the cheapest measured configurations satisfying +5% or +10% PPL on both datasets for every specified seed. Preserve nonmonotone points and use dense fallback when needed; do not interpolate an unmeasured crossing.

C4 intervals use 10,000 paired document bootstrap resamples. For three fixed pipelines, average each document's NLL difference across those pipelines before resampling documents. State that these intervals condition on the chosen pipelines; they are not population-seed confidence intervals or multiplicity-corrected tests. WT provides a full contiguous corpus score; its windows should not be presented as independent sampled documents.

The fixed-window evaluation uses all 122 complete 2,048-token windows of the tokenized WT validation corpus, scoring 249,734 next-token targets and dropping the final 1,193 tokens. Each C4 document window scores 2,047 targets; the 64-document development and 128-document confirmation samples have no trailing partial window. These conventions are unchanged across methods and recorded in every PPL result.

Downstream comparisons use saved per-example outcomes, matched document/prompt/target hashes, and paired correctness differences. Report accuracy and normalized accuracy without selecting whichever metric looks favorable after inspection.

SliceGPT is currently a result **under the common-data protocol used here**. Its recommended complete paper protocol has not been reproduced, and no general superiority over optimized SliceGPT is claimed. Include its transformation/shortcut and vocabulary-output work in any deployment comparison.

## 5. Cost model and input delivery

Let T_ref and T_CC be quality-matched block work, U unchanged work, R extra CC routing/gather/stall work in the same time units, and q the global clock ratio. A conditional speedup is

`S = q * (T_ref + U) / (T_CC + U + R)`.

For target speedup s, the additional-work allowance is

`R < q * (T_ref + U) / s - T_CC - U`.

This is meaningful only after stating the time-per-tile and input schedule. The vocabulary head contributes 2,358 unchanged linear tiles for OPT-125M. OPT-350M contributes 1,636 unchanged head/projection tiles. Attention products, nonlinearities and traffic are additional costs.

If the methods have different schedules, use `S = q * (T_ref + U + R_ref) / (T_CC + U + R_CC)`. Equal tile counts alone do not imply equal runtime. The simplified allowance screens positive net CC overhead under its stated baseline; a different compiler or dataflow would need to demonstrate any traffic or scheduling savings separately.

On the **same CC-capable chip**, a graph-pruned layer still pays the provisioned selector area. On **separately provisioned implementations**, that area and any chip-wide clock loss must be charged globally. Under the limited approximation of continuously divisible PE throughput, an area ratio a replaces q with `q/a`; this is not a validated whole-chip model.

For packed group g, let u_g count original input values actually selected by its rows. Supplying one group per cycle requires those u_g values to be available; `u_g <= alpha`. With p reads per cycle and no overlap, delivery takes at least `ceil(u_g/p)` cycles. Prefetch can hide finite latency but cannot create sustained memory bandwidth. Bank conflicts, address gathering, cross-column reuse and bit-serial scheduling need an explicit implementation.

The completed static audit reconstructs all six alpha/budget masks on CPU and checks exact equality with their evaluated mask hashes. It counts distinct selected dimensions and a stated modulo-bank service scenario. This does not evaluate coefficient-zero elimination or a controller that exploits additional reuse. Its group-service counts must not be added to rectangular tile counts. A lower compact selector-bit minimum at larger alpha is also distinct from a lower hardware cost: concentrating removals in fewer large groups can reduce minimum metadata while increasing the physical multiplexer width.

Original-index banking is a scenario, not an inherent lower bound. A group-contiguous permutation makes each group of size at most alpha conflict-free in isolation with at least alpha modulo-address banks. For FC2, the permutation can be absorbed into FC1 rows/bias and FC2 columns because the intervening activation is pointwise. This is established permutation freedom, not a new contribution. It leaves selected-input demand unchanged and does not implement simultaneous delivery to a full array, lane alignment or the memory controller. Those costs still require a concrete schedule.

The original CNN architecture's multi-stream/bit-serial input design has already been checked in the [literature audit](./ProposalC_Literature_and_Evidence_Audit.md). The question for the professor is which precision, streaming schedule and interface this Transformer project should inherit—not whether the old paper had no input mechanism. The current floating-point macros deliberately state a different FP16/FP32 interface.

The arithmetic oracle verifies the macro's fused operation. It does not establish bitwise equivalence to CUDA GEMM reduction order or a complete model in RTL. Language-quality results come from PyTorch; a hardware-in-the-loop model-quality result is not claimed.

## 6. Method novelty and go/no-go rules

Use the [primary-source reading notes](./validation/literature/phase4_novelty_boundaries.md) and [HSP decision](./validation/literature/phase4_hsp_decision.md). Channel permutation, RIA-style assignment, closed-form compensation, mixed sparsity and dynamic programming are established components. The mixed prototype currently optimizes tile work; it must not be labeled a validated routing-aware allocator.

| Gate | Pass condition | If it fails |
|---|---|---|
| Fair quality advantage | A reproducible useful region survives own-allocation channel controls | Report the boundary/negative result; remove blanket CC superiority |
| Same-quality work advantage | Positive measured work allowance after all required seed/data gates | Zero allowance cannot pay positive net extra work in this screen; a changed compiler or schedule needs separate evidence |
| Implementation feasibility | Functional correctness and acceptable timing/electrical behavior under declared constraints | Keep failed target visible; redesign or narrow the implementation claim |
| Net payoff | Measured/validated delivery and provisioned costs fit within the allowance | Report when packing does not pay, rather than calling ideal tile ratios speedups |
| Hybrid contribution | Mixed mode improves the quality/cost frontier over both pure restrictions of the same candidate space | Keep it as an ablation, not a headline method contribution |

Target an efficient/hardware-aware ML workshop first. A full conference paper remains conditional on stronger scale/family evidence and an implementation that supports the net-payoff claim. Completing experiments cannot guarantee acceptance or create novelty that prior work already covers.

The next method study should separate two decisions. First choose a provisioned array design (precision, maximum alpha, PE count and memory interface), paying its input-network area globally. Then choose a graph or CC option per block using measured or cycle-validated execution costs. A graph option may save activation traffic or cycles, but it does not refund provisioned selector silicon. An entirely graph-only model can instead be compared with a separately provisioned direct-input design. This outer-design/inner-allocation distinction is required before calling the prototype overhead-aware.

The next bounded implementation gate is a complete path from a stated memory organization through gathering/broadcast to the array. It must reproduce the selected masks, charge all input and partial-sum movement, and demonstrate that its net overhead fits the measured same-quality allowance. Preserve the present model recipes as controls. A new compiler optimization, finer threshold grid or modern model family is a separately declared follow-up; it must not be inserted retrospectively into the frozen confirmation result.

## 7. Paper structure

1. **Introduction:** the unresolved cost/quality question and why a fair channel baseline matters.
2. **Representation and implementation contract:** grouping, selectors, compensation, tile accounting and supplied-input assumptions.
3. **Evaluation protocol:** model/data revisions, baselines, development versus confirmation, paired statistics.
4. **Quality versus work:** both OPT checkpoints, matched work and matched quality, all failed budgets.
5. **Hardware and break-even:** frontend, single-PE failure, integrated broadcast, explicit unresolved memory/schedule costs.
6. **Ablations and mechanism:** LS, grouping, calibration, alpha and allocation; hybrid only if supported.
7. **Related work and limitations:** bounded comparisons, scale/family limits, SliceGPT protocol, vision appendix.

The [working manuscript](./ProposalC_Paper_Draft.md) now includes the completed results, conditional cost tables and supporting appendices. Its numerical claims link to verified ledgers and reports. It remains a research draft with explicit publication limitations, not a submission-ready paper.

## 8. Resource decisions and the next implementation gate

- This campaign finished on the existing 6 GB GPU. Per-layer statistics and bounded-batch compensation enabled OPT-350M. The observed limitation was runtime, not an out-of-memory result.
- Reproduction should run one GPU experiment at a time and reuse hashed calibration caches. CPU-only synthesis/reporting can proceed concurrently with bounded threads.
- Do not rent merely to obtain a positive result. Consider a 16–24 GB GPU only for a concrete larger-model or throughput requirement after the current gates, with measured runtime/storage needs and an agreed cost cap.
- Do not contact the professor or submit to Canvas automatically. Prepare the concrete evidence and the precision/input-schedule question for the discussion.
- The [new four-slide PDF](./discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and [editable PPTX copy](./discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx) contain the complete campaign evidence and a roughly four-minute discussion script. All four PowerPoint slides and PDF pages passed visual review. The [earlier PDF copy](./discussion_2026-11-09_phase4/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and its PPTX remain unchanged.

## Evidence index

- [Completed campaign and remaining publication limits](./validation/PHASE4_REPORT.md)
- [Chinese discussion brief](./ProposalC_Phase4_Discussion_Brief_zh.md)
- [English working manuscript](./ProposalC_Paper_Draft.md)
- [Fair OPT-125M coarse curves](./validation/PHASE4_CURVES.md)
- [Complete OPT-125M refined frontier](./validation/REFINED_CURVES_REPORT.md)
- [Frozen primary comparison on new C4 documents and seeds](./validation/PHASE4_CONFIRMATION_REPORT.md)
- [Initial complete OPT-350M results](./validation/OPT350_PHASE4_REPORT.md)
- [Three-seed OPT-350M refinement](./validation/OPT350_REFINED_REPORT.md)
- [Joined same-quality hardware bounds](./validation/PAYOFF_REPORT.md)
- [Input-network measurements](./validation/HARDWARE_FRONTEND_REPORT.md)
- [Single-PE arithmetic and failed 5 ns target](./validation/FP_MAC_REPORT.md)
- [Integrated broadcast and common 10 ns checks](./validation/FP_BROADCAST_REPORT.md)
- [Earlier compensation/role evidence](./validation/PHASE2_REPORT.md)
- [Execution contracts and order](./validation/PHASE4_PLAN.md)
- [Downstream execution amendment](./validation/LMEVAL_EXECUTION_NOTES.md)
- [Full downstream results and paired intervals](./validation/LMEVAL_REPORT.md)
- [Complete alpha quality and encoding comparison](./validation/ALPHA_ABLATION_REPORT.md)
- [Mask-verified input-demand audit](./validation/INPUT_DELIVERY_REPORT.md)
- [FFN producer footprint and unimplemented dead-feature compaction](./validation/INPUT_FOOTPRINT_REPORT.md)
- [Execution and reporting amendments](./validation/PHASE4_EXECUTION_NOTES.md)
- [Complete mixed-candidate prototype and pure restrictions](./validation/HYBRID_REPORT.md)
- [Complete grouping, compensation and calibration ablations](./validation/COMPONENT_ABLATIONS_REPORT.md)
- [Specified linear-weight storage, distinct from measured traffic](./validation/LINEAR_STORAGE_REPORT.md)

All listed campaign matrices and reports are complete. Protocol snapshots preserve the chronology of their declarations; they must not be rewritten to make adaptive development appear prospectively confirmed. The complete input schedule, broader model-family validation and routing-aware hybrid remain follow-up work.

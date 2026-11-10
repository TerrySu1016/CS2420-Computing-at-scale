# Proposal C: Results of the follow-up study

Date: November 9, 2026. This report records the experiments after Phase 4; earlier reports and slides were preserved.

**This round made substantive progress.** On OPT-125M, choosing channel pruning or CC by layer improves language-model quality over both pure methods in every tested combination of 3 budgets and 3 calibration seeds. We also physically removed intermediate features no longer needed after packing, reducing tile counts further. However, strengthening the OPT-350M baseline leaves the current hardware costs insufficient to support a net-acceleration claim.

This round adds **51 full-model PPL evaluations**, alongside **18 explicitly labeled references to historical results**, and two activation audits of the original model. Full-model means evaluating the entire compressed model rather than only single-layer reconstruction error. Evaluation remains limited to the protocol-defined WT validation and C4 development text. These new methods have not yet been evaluated on a new independent confirmation set or downstream tasks.

## 1. The current idea in plain language

Think of intermediate channels in a model as a team of workers.

Channel pruning removes some workers entirely. This is easy for hardware, but all of their contributions disappear. CC lets different outputs keep contributions from different workers and packs the remaining work into fewer computation positions. This is more flexible, but the hardware must select and deliver additional inputs.

The new evidence supports choosing by layer. Some layers have substantial whole-channel redundancy and suit channel removal; others need finer retention and suit CC. After selection, if an intermediate channel has no remaining downstream use, remove the computation that produces it as well.

This continues the original idea that Transformers might suit direct column combining, but makes the question more specific: **where is CC worthwhile, how much executable work does it save, and can those savings pay for input selection and routing?**

## 2. Positive findings that have been checked

### The hybrid retains better quality at the same compute budget

PPL measures difficulty in predicting text; lower is better. A percentage reduction in PPL is not the same percentage increase in accuracy.

The table below gives means over 3 calibration seeds for OPT-125M at approximately 85% of Transformer-block linear work. Every method uses LS, its own sensitivity estimates, and the same budget solver. These comparisons precede compaction; all three methods use **4,404 tiles**.

| Method | WT PPL (lower is better) | C4 PPL (lower is better) |
|---|---:|---:|
| Channel pruning only + LS | 31.23 | 25.09 |
| CC only + LS | 31.02 | 24.73 |
| Per-layer hybrid + LS | **30.67** | **24.60** |

The direction is consistent across **all 9 combinations** of 87.5%, 85%, and 75% budgets with calibration seeds 0, 1, and 2: the hybrid outperforms both pure methods on both datasets. Relative gains are larger at 75%, but the maximum 10% PPL-increase gate still fails. This is not yet a compression point with acceptable quality under that criterion.

For example, at 85%, the C4 PPL ratio of hybrid to pure CC is **0.9946, with paired 95% interval [0.9938, 0.9954]**. The interval resamples paired C4 documents after averaging results over the three fixed seeds. It does not provide coverage over future random seeds and is not adjusted for multiple comparisons. See the [experimental report](./validation/COMPACTION_FOLLOWUP_REPORT.md) for all points and statistical details.

### Fewer tiles are needed at the same quality gate

Tiles here measure linear work after rounding to **128 x 128** blocks. They are not model layers or measured GPU time. Passing requires all three seeds on both datasets to meet the gate, using unrounded PPL values.

| Model and quality gate | Strong channel-pruning baseline | New pipeline | Tiles saved |
|---|---:|---:|---:|
| OPT-125M, maximum 5% PPL increase | 4,608 | Hybrid + compaction: **4,494** | **114** |
| OPT-125M, maximum 10% PPL increase | 4,404 | CC + compaction: **4,308** | **96** |
| OPT-350M, maximum 10% PPL increase | 17,232 | CC: **16,576** | **656** |

These are the best passing points on the tested grid, not continuous optima over all possible parameters. The 125M vocabulary output layer adds a fixed 2,358 tiles; the 350M output layer and projections add 1,636. The hardware analysis below includes them, rather than reporting only Transformer-block savings.

The 125M advantage at the 5% gate is small, with one WT seed close to the threshold; independent confirmation is needed. After compaction, actual costs differ between methods, so equal nominal budgets no longer establish equal hardware costs.

### Compaction is implemented and numerically checked

The implementation removes unused FC1 output rows and biases, corresponding FC2 input columns, and remaps packed groups and selectors. Retained weight values and original-input identities are preserved. Decisions use selector-mask support; even selected zero weights are retained, with no arbitrary small-weight threshold.

All 9 pure-CC OPT-125M configurations save **96 FC1 tiles**. The hybrid saves 42 tiles at the two moderate budgets because channel pruning has already removed part of the same redundancy. OPT-350M loses only a few intermediate channels and **saves no complete tiles**.

All 21 compaction configurations pass the predefined numerical gates. The largest calibration-output relative L2 error is **0.0009483**; the largest absolute log PPL ratio is **0.00002315**, below the predefined 0.001 limit. There are also 5 CPU unit tests. The algebraic justification is that the corresponding packed FC2 columns are already zero, so their producers can be removed. This does not assume a channel will never activate in the future. Dead-feature elimination has prior work and is not independently a new invention.

## 3. Current answers to the questions from the professor

**Why can this work without retraining?** We still use 128 unlabeled calibration sequences and least squares to adjust retained weights, allowing retained inputs to compensate for removed contributions. In a fixed-mask control, LS reduces WT PPL from 31.67 to 29.98. The precise description is calibration and recovery without gradient retraining, not data-free zero-shot compression with no adjustments. See the [compensation ablation](./validation/COMPONENT_ABLATIONS_REPORT.md).

**Why do some layers suit channel pruning and others CC?** There is now a traceable observation: layer 4 of 125M (code index 3) has **1,246 features** inactive under all three calibration seeds. At both moderate budgets, the hybrid selects channel pruning for this layer. A separate observation of the original model over **131,072 C4 development token positions** also finds these same features inactive.

Other layers contain a few features that are zero during calibration but active on development text. Comparable inactivity is rare in 350M. This supports studying redundancy in particular models and layers; it does not establish scale or architecture as the cause, or provide a causal ablation of hybrid allocation. See the [calibration feature profile](./validation/CALIBRATION_ZERO_PROFILE.md) and [activation audit on text outside calibration](./validation/ACTIVATION_AUDIT_REPORT.md). The latter still uses existing development data, not a fresh confirmation set.

**Are Transformers better suited than CNNs?** This is unproven. Earlier vision experiments compress different scopes and do not support a fair architecture comparison; this round adds no CNN control. GPU capacity is not why the question remains unanswered. The missing pieces are controlled comparisons and empirical evidence.

## 4. Why hardware claims remain limited

Additional mild-compression points on 350M show that the strong channel-pruning baseline passes the 10% PPL gate at the **93.5% budget**, using 17,232 tiles. The old coarse grid made channel pruning fall back to the dense model and overstated the CC advantage. The new report explicitly corrects this.

At the same quality gate, including uncompressed output and projection layers, channel pruning requires **18,868** linear tiles and CC **18,212**. Ignoring extra input stalls, assuming equal frequency and continuously area-scalable throughput, the maximum tolerable extra CC area is approximately:

`18,868 / 18,212 - 1 = 3.60%`

The current synthesized/physical-design alpha=2 macro measures **4.34%** extra area, yielding an estimated equal-area ratio of **0.993**, below 1. The new passing 125M points also fail the current area-cost screen. This round establishes quality improvements and tile savings, not net system acceleration.

The macro includes 16 FP16/FP32 arithmetic receivers, selectors, and a broadcast network, with post-global-route RC estimation in Nangate45. It is not a complete array, memory system, or silicon measurement. The common timing target is 10 ns, and the original 5 ns failures are retained. Timing differences between single placements at different alpha values cannot support a higher-frequency claim. See the [hardware report](./validation/FP_BROADCAST_REPORT.md).

An explicitly exploratory [storage-format analysis](./validation/FOLLOWUP_STORAGE_REPORT.md) estimates 572.86 MiB for CC and 589.60 MiB for channel pruning in the specified compact FP16 format at the 350M 10% gate, including selectors, permutations, and the vocabulary matrix. No file encoder or measured memory traffic exists yet. Storage and compute savings must not be multiplied to infer speedup.

## 5. A supported account for the professor and remaining paper requirements

The findings can be described as follows:

> A single compression granularity for every layer is not ideal. On OPT-125M, choosing channel pruning or CC by layer retains more quality at matched compute budgets. Removing unused intermediate computation after packing eliminates additional whole tiles. OPT-350M also shows a CC work advantage at matched quality, but after strengthening the baseline, the savings do not yet cover the area of the current input logic. We can now quantify when CC would pay off and identify the remaining optimization margin.

Report-ready formulation:

> In OPT-125M, calibration-selected mixed granularity improves perplexity over both pure restrictions under matched block-work budgets. A support-preserving compaction pass provides additional whole-tile savings with negligible numerical change. On OPT-350M, column combining retains a work advantage at a 10% perplexity cap, but a strengthened channel-pruning baseline reduces that margin below the current input-selector area cost. These results motivate optimization against the final compiled cost and quantify the hardware break-even requirement.

General hybrid allocation must cite HSP. Grouping/permutation, LS, and dead-feature elimination also have prior work. Candidate contributions should focus on **complete CC execution cost, controlled comparisons, and how compiled costs change the preferred method**. Do not claim the first hybrid pruning method, the first Transformer use of CC, or novelty from renaming existing components. See the [prior-work and novelty boundaries](./validation/literature/phase4_novelty_boundaries.md).

The next priorities are:

1. **Give the allocator actual post-compaction candidate costs.** Allocation currently precedes compaction, so the solver does not know which producers will disappear. Compute compiled whole-tile work for both channel-pruning and CC candidates before solving fairly. Charge selectors as a global hardware configuration rather than only to layers that use CC.
2. **Freeze that pipeline, then run independent confirmation and downstream tasks.** Development seeds 0/1/2 cannot be relabeled as confirmation seeds because results look favorable. The new hybrid pipeline requires fresh text and seeds, paired against pure methods under the same protocol. Earlier downstream results do not automatically apply to it.
3. **Implement complete input-delivery scheduling and check break-even.** The 350M 3.60% area ceiling is an ideal screen assuming no extra stalls. Scheduling stalls would reduce the allowable area. The original MX design already supplies multiple bit-serial inputs. Ask the professor about precision, bandwidth, and alpha-way timing rather than assuming the original design ignored input delivery.
4. **Add a modern model from another family.** OPT-350M provides a second scale, but two OPT checkpoints cannot represent all Transformers. A formal paper needs broader coverage.

These experiments remain incomplete and are not counted as results of this round. The current evidence suits a workshop-oriented research report and discussion with the professor. A full conference paper still needs stronger generalization evidence and system results.

## 6. Resources and deliverables

**No GPU rental is currently needed.** All 51 new evaluations and activation audits ran on the local RTX 3060 6 GB. Compiled-cost allocation, scheduling models, and small-model confirmation can begin locally. If larger models or parallel execution become necessary, estimate memory, runtime, and a spending limit before confirming rental with the project owner.

One native Windows process exited abnormally before producing a quality result, with exit code 0xC0000409. The failure was retained and an identical retry with the same frozen code and configuration succeeded. No parameters were changed, unfavorable quality results discarded, or extra seed counted because of this retry.

- [Experimental report and complete result tables](./validation/COMPACTION_FOLLOWUP_REPORT.md)
- [Quality versus linear work curves (PDF)](./validation/figures/followup/compaction_quality_work.pdf): error bars show the range of three calibration seeds, not confidence intervals.
- [Machine-readable summary](./validation/results/compaction_followup_summary.json)
- [New four-slide presentation (PDF)](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf)
- [New editable presentation (PowerPoint)](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx)

The slides were created as a new copy, retaining member information and photos, with speaker notes and sources. Earlier versions were not modified. Nothing was submitted to Canvas in this round.

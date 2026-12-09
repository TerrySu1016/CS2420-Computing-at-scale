---
title: "One-Shot Column Combining for Transformers"
subtitle: "Completed Experiment Report and Evidence Ledger"
author: "Terry Su, Simon Kang, Kyle Wang, Mark Hu | Harvard CS2420, Team 5"
date: "November 24, 2026"
toc: true
toc-depth: 1
numbersections: true
colorlinks: true
geometry: "margin=0.8in"
fontsize: 11pt
---

# Executive assessment

The project demonstrates that conventional column combining (CC) can be applied to selected Transformer feed-forward projections in one shot, using calibration and closed-form weight compensation, with zero gradient recovery steps. The strongest evidence is a replicated quality advantage over compensated, coupled channel pruning at equal static linear work. This is a successful feasibility and execution-boundary study. It is not evidence of a newly invented pruning primitive or a measured end-to-end accelerator win.

The Qwen2.5-7B campaign is now complete: seven compressed strategies, 28 layers per strategy, both declared evaluation corpora, and 196 saved layer endpoints. This report supersedes the earlier pending status. The cloud result finished at 09:03 UTC on November 24 and was collected at 14:50 UTC. Four project GPU VMs were observed **TERMINATED** during assembly. OPT-6.7B never ran because of A100-80GB capacity stockout; it is not counted as a completed experiment.

The main findings are:

- **Replicated language quality:** OPT-1.3B C4 confirmation PPL increases by only 0.410% and 0.369% for two calibration seeds, versus 5.863% and 6.744% for the compensated channel control with equal static work.
- **Larger-model continuation:** Qwen2.5-7B at 3:4 retention changes C4 PPL from 12.5233 to 12.6704 (+1.175%). The nearly work-matched channel baseline reaches 13.1290 (+4.836%). At 7:8 retention, CC reaches 12.5480 (+0.197%), at a lighter compression budget.
- **Downstream screen:** dense and CC both answer 1,317/1,838 PIQA items correctly (71.654%) on OPT-1.3B seed 23. Seventeen answers improve and seventeen regress; normalized accuracy decreases. Equal aggregate raw accuracy is not formal equivalence.
- **CNN comparison:** both ConvNeXt and DeiT support ordinary one-shot CC. ConvNeXt loses less accuracy at the matched budgets, so the experiment does not support the original suggestion that Transformers are easier than CNNs.
- **Executable systolic implementation:** all 72 paired workloads pass RTL, mapped-netlist and post-physical-netlist functional checks in a 48-PE FP16/FP32 macro. Packing reduces the array-run segment by 25%.
- **Acceleration boundary:** at 32 tokens, total cycles decrease 1,864 to 1,810 against indexed dense (2.897% fewer cycles). A stronger counter-derived dense control removes its 48 index-installation clocks, leaving only 1,816 to 1,810 (0.330% fewer). Shorter workloads lose against that control.

The accompanying manuscript is titled **“One-Shot Column Combining for Transformers: Quality Preservation and Systolic Execution Costs.”** It is a complete research draft with methods, related work, results, limitations, references and appendices. Its positioning is an empirical systems/transfer paper. Publication readiness is an editorial judgment; the current evidence does not establish algorithmic novelty, broad state-of-the-art superiority, or full-system speedup.

# Deliverables and how to use them

- [Paper TeX](../../paper/oneshot_cc_20261124/paper.tex), [bibliography](../../paper/oneshot_cc_20261124/references.bib), and [paper PDF](../../output/pdf/OneShot_CC_Transformer_Paper_2026-11-24.pdf).
- [Report PDF](../../output/pdf/OneShot_CC_Experiment_Report_2026-11-24.pdf) and this editable Markdown report.
- [Data directory](../../paper/oneshot_cc_20261124/data): 19 main CSV/JSON exports, paired contrasts, source hashes, audit results and experiment/protocol inventory.
- [Figure directory](../../paper/oneshot_cc_20261124/figures): six scientific figures in vector PDF and high-resolution PNG.
- [CPU evidence builder](../../paper/oneshot_cc_20261124/build_evidence.py), which regenerates figures and numerical tables from saved evidence without launching GPU work.
- [Build instructions](../../paper/oneshot_cc_20261124/README.md), including the distinction between rebuilding a paper and rerunning model/EDA experiments.

Older proposals and reports remain preserved. Their numerical statements belong to their own stage and protocol; the new report does not silently overwrite unfavorable historical results.

# What was actually tested

| Campaign | Models / scope | Evidence role | Completion and interpretation |
|---|---|---|---|
| Control scale study | OPT-125M/1.3B/2.7B; Qwen2.5-0.5B/1.5B/3B; FFN output 3:4 | One-seed development | Both Wanda-style and RIA-style grouping complete; all 24 compressed PPL records retained |
| Qwen-7B matrix | Qwen2.5-7B; seven strategies; FFN output 3:4 or 7:8 | One-seed development continuation | All 196 layers and 14 compressed PPL endpoints complete; dense evaluated on both corpora |
| Coupled-channel controls | OPT-125M/1.3B/2.7B | Matched static-work development | Both producer and consumer savings credited; same LS objective |
| Discrete quality/work frontier | Three OPT checkpoints | Development budget screen | Multiple channel widths and both CC controls; finite grid, not global optimum |
| Frozen replication | OPT-1.3B, seeds 23/37 | Fresh C4 primary; reused WikiText secondary | Both seeds pass the declared gate; no independent task confirmation |
| Full PIQA screen | OPT-1.3B seed 23, four models | Reused public task | All 1,838 items for every method; both raw and normalized metrics retained |
| Matched vision comparison | ConvNeXt-Base and DeiT-Base | Controlled but reused evaluation subset | 26 endpoints; two budgets, two calibration draws, three methods, two dense models |
| Sequential coding screen | OPT-125M and Qwen-0.5B, nine methods each | Separate all-linear development recipe | 54 PPL outcomes; both algorithm promotion gates fail |
| Shared-feeder schedule model | Six earlier LMs plus Qwen-7B | Conditional analytical cycles | 1,080 earlier records and 117 new records; no physical large-array measurement |
| Integrated buffered systolic macro | Six actual OPT-1.3B weight patches; 48 PEs | Simulated hardware execution and physical estimation | 144 circuit records / 72 paired cases; RTL and both netlist stages pass |
| Planned OPT-6.7B continuation | No endpoint | Resource-limited, unrun | A100-80GB stockout; no extrapolated result |

The report inventory also retains older preliminary, recovery, mixed-allocation, selector-sharing and main-confirmation campaigns. Some older research branches use different projection scopes and evaluation samples. Counts in this ledger must not be added as if they were a single homogeneous benchmark.

# Method specification

## One shot and the target operator

For language models, only the contraction/output projection of each feed-forward network is modified. Producers, attention projections, embeddings and vocabulary output remain dense for CC. Retaining 75% of this projection does not mean retaining 75% of the entire model. The whole-linear static useful-MAC savings in the original OPT study are approximately 5.73%, 7.68% and 7.93% at 125M, 1.3B and 2.7B respectively.

One shot means a fixed post-training transformation using calibration activations, with no SGD, LoRA or recovery epochs. It permits changes to surviving weights through one closed-form fit. It is not data-free compression. Zero-shot PIQA evaluation separately means no in-context demonstrations.

## Scoring, grouping, deletion and compensation

The pipeline has four distinct operations:

1. Collect dense-model calibration inputs and an FP32 covariance for each target projection. Dense activations are propagated before any candidate projection is exposed for mutation, so methods receive the same input statistics.
2. Partition input columns into groups of four or eight using either Wanda-style or RIA-style scores. The assignment procedure makes one coordinate pass over group slots, solving a linear assignment for each slot. It does not globally optimize all partitions.
3. In each output row and each group, delete the entry with the smallest singleton OBS score. Every row retains three of four or seven of eight values. Different rows may delete different positions. Fixed grouping retains the same deletion and fitting rules.
4. Fit the remaining coefficients once by constrained, anchored least squares. The ridge is 0.01 times the mean covariance diagonal. Solves are FP32, followed by conversion to the checkpoint dtype. The no-LS ablation uses exactly the same groups and support.

The manuscript gives the full objective, solution and pseudocode. Implementations are [N:M assignment](../../ccpack/nm_assignment.py), [scale matrix methods](../../cluster/gcp/scale_matrix_methods.py), and [dense calibration/evaluation](../../validation/cluster_scale/pilot.py).

For a group with one deletion, packed lane j selects either the j-th or (j+1)-th input in group order. Thus both 3:4 and 7:8 use two-choice retained lanes. Group width, selector fan-in, and sharing one selector across several output rows are different concepts. No successful new row-sharing algorithm is claimed here.

LS, activation-aware importance, channel permutation, and the two-choice construction have relevant prior art. We use them as components to test transfer and execution. “RIA-style” and “Wanda-style” refer to common-harness adaptations, not the complete official pipelines or a claim to reproduce their published benchmark tables.

## The structural baseline

The channel baseline receives the same LS objective and deletes one shared intermediate support. An OPT FFN has one producer; a Qwen gated FFN has two. Removing a channel therefore saves two or three matrix contributions respectively. The baseline is credited for all of them even when quality is evaluated with equivalent masked dense GEMMs.

For OPT, 75% retention in the CC consumer matches 87.5% intermediate-channel retention in useful work. For Qwen-7B, the 3:4 baseline removes 1,578 out of 18,944 channels; the 7:8 baseline removes 789. Because of integer rounding, channel saved MACs are 0.0422% below CC saved MACs, slightly favoring the structural control in quality. Hardware cycle accounting additionally charges tile padding. Equal static MACs do not establish equal latency, die area or power.

## Vision transfer recipe

Vision uses ordinary adjacent-pair CC: only enough low-penalty pairs are merged to meet the budget, while other columns remain singleton slots. Wanda scores choose pair conflicts and survivors. Both CC+LS and channel+LS use the anchored objective. There is no preliminary 50% pruning step at a light budget.

This is a separate pair-packing recipe, not the language-model 3:4 permutation experiment. That distinction matters when interpreting CNN-versus-Transformer results. See the [ordinary CC implementation](../../ccpack/ordinary_cc.py) and [frozen vision protocol](../../validation/vision_cc_20261122/PROTOCOL.md).

# Language-model results

## The strongest confirmation

The primary confirmation uses 64 newly selected official-C4 validation documents, fixed OPT-1.3B RIA-style 3:4 CC, and calibration seeds 23/37. Dense PPL is 13.7427. CC PPL is 13.7991 and 13.7934; matched channel PPL is 14.5485 and 14.6695. Even a wider channel baseline with half as much removed structural work gives 14.1313 and 14.1853.

The evidence supports a quality advantage at equal static work. It does not prove quality equivalence to dense or superior latency. WikiText test is retained as a secondary endpoint because the project had already used it. Two seeds are a limited replication, not a precise estimate over arbitrary calibration choices.

Raw records and the frozen decision are in the [replication report](../../validation/results/gcp_replication_20261121k/REPORT.md); all four primary/secondary rows are exported in [confirmation data](../../paper/oneshot_cc_20261124/data/opt13b_confirmation.csv).

## The completed Qwen2.5-7B experiment

All seven strategies finish 28 layers. The model has 7,615,616,512 parameters, uses BF16, and was evaluated on an A100-SXM4-40GB. The run has zero gradient updates. Its 128 calibration sequences, token offsets, tokenizer outputs, 64 C4 development documents and 128 WikiText evaluation windows have the same identities as the smaller Qwen scale experiments. This permits a descriptive continuation of that curve.

At 3:4 retention, RIA+LS increases C4 PPL by 1.175%; fixed+LS increases it 1.548%; the same RIA mask without LS increases it 1.580%. These ablations support both components but show modest effects. RIA versus Wanda is only -0.083% relative C4 PPL, with paired interval [-0.187%, +0.022%], so a RIA advantage is not established by this comparison.

The strongest 3:4 contrast is against coupled channel+LS: CC has 3.492% lower C4 PPL, with descriptive paired interval [-4.558%, -2.691%] expressed as CC relative to channel. At 7:8, the analogous contrast is -1.473%, interval [-1.945%, -1.079%]. These are development comparisons conditional on one calibration seed.

The whole matrix took 19,441.5 seconds (5.40 hours) and peaked at 24,743.4 MiB allocated. This includes shared covariance preparation and evaluation, not only compression. Per-layer `seconds_since_layer_start` values are cumulative across methods; summing them would misstate method runtime. Offline preprocessing cost is excluded from inference cycle counts and must be amortized separately.

![Completed Qwen-7B matrix; descriptive paired intervals.](../../paper/oneshot_cc_20261124/figures/qwen7b_ablations.png)

## Scale trends

RIA-style C4 relative PPL penalties decrease across the tested OPT sizes (0.454%, 0.329%, 0.308%) and Qwen sizes (2.100%, 2.008%, 1.742%, 1.175%). The result is encouraging for the user's scale hypothesis. It does not establish a universal law: OPT RIA WikiText is nonmonotone, and checkpoint training differences are not controlled causally.

Absolute PPL must not be compared across unrelated tokenizers, corpus roles or earlier campaigns. Each curve uses change relative to its own dense reference. The full export includes both grouping controls rather than selecting the best one after evaluation.

![Scale association on C4 development; model size is not a randomized intervention.](../../paper/oneshot_cc_20261124/figures/scale_quality.png)

## Downstream performance

The full PIQA screen uses the first prespecified replication seed. Dense and CC both get 1,317 items correct, but the equal totals conceal 17 improvements and 17 regressions. The paired raw-accuracy interval is -0.598 to +0.598 percentage points. Normalized accuracy is 72.524% dense versus 71.980% CC. Matched and wider channels score 71.708% and 72.144% raw accuracy; all raw paired CC contrasts cross zero.

This supports a limited statement that the compressed model remains usable on this task. It does not support “accuracy never drops,” downstream superiority, or statistical equivalence. Raw and normalized metrics are both retained in [PIQA data](../../paper/oneshot_cc_20261124/data/piqa.csv).

## Quality-matched work

For OPT-1.3B at a 3% two-corpus PPL increase threshold, the best passing structural point in the tested development grid needs 78,480 whole-linear tiles. CC needs 73,872 under flat packing, or 5.87% fewer; group-aligned packing reduces that advantage to 5.38%. At a 10% threshold, the matched channel point uses the same flat tile count. Thus the quality requirement determines how much overhead budget CC has available.

These points are a finite-grid result. SliceGPT and other stronger structural methods were not reproduced under the final matched hardware protocol. The report therefore does not claim that CC beats all structural alternatives. All threshold decisions, including dense fallbacks, appear in [frontier exports](../../paper/oneshot_cc_20261124/data/quality_frontier_gates.csv).

# Does a Transformer compress better than a CNN?

Not in the matched vision experiment. At approximately 5%/10% whole-model static MAC savings, CC+LS loses 0.175/0.613 pp on ConvNeXt versus 0.850/1.413 pp on DeiT. Both meet the declared 2 pp feasibility criterion in both calibration draws.

Transformer loss minus CNN loss is +0.675 pp at 5% and +0.800 pp at 10%, with descriptive intervals [0.244, 1.100] and [0.250, 1.338]. The positive differences favor the CNN. For DeiT at 10%, CC still clearly beats channel+LS by 1.988 pp, interval [1.512, 2.475].

The controlled protocol uses two checkpoints, common 224-pixel preprocessing and the same 8,000 images, not official full-dataset benchmark evaluation. The calibration draws overlap in 504/1,000 images, and the evaluation subset was previously used. Neither this outcome nor the language-model result proves an intrinsic architecture-level explanation. A more defensible explanation of one-shot feasibility is that calibration-aware row-dependent support and compensation can preserve useful local information in both architectures.

![Vision comparison at matched whole-model static MAC savings.](../../paper/oneshot_cc_20261124/figures/vision_quality.png)

# Systolic-array evidence

## What each experiment proves

| Evidence | Measures | Supports | Does not establish |
|---|---|---|---|
| GPU full-model evaluation | PPL and task predictions | Quality after compression | Custom array speed |
| 128-by-128 analytical schedules | Conditional padded linear-operation cycles | Sensitivity to inputs, setup, tiles and metadata | Large-array timing closure or end-to-end speed |
| 48-PE clocked RTL/netlist execution | Actual simulation counters and bit-level outputs | Packed execution correctness and finite-workload cycle savings | Silicon, FPGA or full-LLM latency |
| OpenROAD/Nangate45 flow | Cell area and global-route timing estimates | Feasibility at a declared corner and target | Signoff, maximum frequency, power or a fabricated die |

## Large-array conditional model

The model charges all linears and the vocabulary head, tile rounding, metadata transfer, weight installation and startup/drain. It does not include attention QK/AV, nonlinearities, KV traffic, host work or a real bank-conflict/DRAM model. Its source service is idealized and conflict-free. Dense is charged no learned-index metadata.

For a 128-by-128 array, 2,048 token vectors and 192 input words per clock, earlier-model CC predicts 4.70-7.44% lower cold-cycle counts; Qwen-7B predicts 6.28%. At 128 words per clock, CC is slower. For Qwen-7B at 192 words per clock, channel predicts a 6.54% reduction and CC 6.28%, with CC preserving more quality. At 7:8, the reductions are 3.27% channel and 2.81% CC. This is a tradeoff, not domination of both quality and cycles.

The underlying [shared-input model](../../hardware/shared_candidate_cost.py) reads four candidates once per 3:4 group rather than six independent candidate words. It reduces duplicate delivery, not the need for the original inputs. An independently measured small frontend's cell area cannot be scaled into a measured full 128-by-128 accelerator result.

![Bandwidth changes the sign of the conditional cycle benefit.](../../paper/oneshot_cc_20261124/figures/bandwidth_boundary.png)

## The integrated 48-PE experiment

The circuit is a 4-by-12 FP16-multiply/FP32-accumulate systolic array with a two-choice input option in the CC design. It includes original-index requests, activation banks, synchronous reads, candidate sharing, PE connections, control, weight/selector installation and partial-sum storage/writeback. It executes actual OPT-1.3B compensated weight patches from two calibration seeds and three layers. Synthetic finite inputs and nonzero partial sums exercise arithmetic.

The comparison is dense execution and packed execution of the **same compensated matrix**, not original-model quality versus compressed-model quality. Dense uses four tiles for 48 inputs; CC uses three for 36 retained coefficients. Both fetch 48 input words per token. There is no double buffering. One source FP16 word is accepted per unstalled clock; initial/final partial sums transfer four FP32 words per clock. Reset is excluded while setup and drain are included.

The 72 paired cases combine six weight patches, token counts 1/8/32, issue intervals 1/2 and periodic source stalls on/off. Every simulation stage verifies 27,552 FP32 outputs plus the same number of stored partial sums against an independent exact integer FMA oracle. All four deletion positions occur; 57/72 distinct groups have different choices across rows. RTL, technology-mapped netlists and post-physical netlists all pass.

At 32 tokens, II=1 and no source stalls:

| Component | Indexed dense clocks | CC clocks |
|---|---:|---:|
| Initial partial sums | 32 | 32 |
| Index installation | 48 | 48 |
| Weight/selector installation | 16 | 12 |
| Fill control | 4 | 3 |
| Input words | 1,536 | 1,536 |
| Array run with startup/drain | 196 | 147 |
| Final output | 32 | 32 |
| **Total** | **1,864** | **1,810** |

Array-run cycles fall 25%, but input service is 82.40% of dense total. Total reduction is 2.897%, or 1.0298x common-clock speedup. At a common assumed 10 ns period, latency estimates are 18.64 and 18.10 microseconds; these are not measured silicon latencies.

The indexed dense circuit loads all 48 learned indices to follow the CC group order. An optimized contiguous dense implementation could avoid that installation. A post-run sensitivity subtracts 48 clocks from dense alone, leaving CC unchanged. At 1/8/32 tokens, this produces dense/CC ratios 0.8503x, 0.9665x and 1.0033x. Short workloads lose; the longest primary case retains a six-clock advantage (0.330%). This is a counter-derived control, not a separately built circuit with measured area/frequency.

![Measured simulation counters and the stronger dense setup control.](../../paper/oneshot_cc_20261124/figures/rtl_boundary.png)

## Physical estimates and evidence limits

Both designs use Nangate45 typical cells at 1.10 V and 25 C, a common 10 ns clock, a common 1,286-micrometer-square die, equal I/O constraints and the same explicit hold-repair margin. Final dense cell area is 438,948.4 square micrometers; CC is 424,354.1 (-3.325%). Setup slacks are +2.741/+2.653 ns and hold slacks +0.038/+0.032 ns. Clock-tree cells are included.

The smaller cell sum reflects the complete implementation, including differing address/controller structures. It is not a proof that selectors inherently reduce area, nor a reduction in die footprint. These are global-route estimates, not detailed-route signoff. No power or maximum-frequency claim is made. The memories are synthesized registers/logic, not characterized SRAM macros. The external source memory, full-model sequencer, attention, nonlinearities and host remain outside the circuit.

The circuit uses FP16/FP32 whereas Qwen quality uses BF16. Full-model inference in the hardware reduction order has not been evaluated. Thus it is incorrect to combine GPU PPL and the macro's cycle ratio into a certified full-model accelerator result.

The [complete hardware report](../../validation/results/buffered_systolic_final_20261124/REPORT.md), [raw cycle records](../../validation/results/buffered_systolic_final_20261124/cycles.json), [RTL](../../hardware/buffered_cc_tile.sv), and [physical evidence summary](../../validation/results/buffered_systolic_final_20261124/summary.json) retain the full scope, initial hold violations, repaired results and archive verification.

# Research branches that did not become the main method

The final positive story is not built by discarding failed candidate algorithms. Important branches remain explicit:

| Branch | Observed outcome | Decision / boundary |
|---|---|---|
| Early character-model CC | Mild budgets were biased by preliminary 50% pruning; only best configurations could support a per-budget claim | Historical evidence, not a fair main benchmark |
| Selection granularity, row exceptions, mixed allocation and recovery controls | Local or protocol-specific gains did not establish a stable stronger main method | Preserve stage-specific results; do not present as a successful new algorithm |
| OBS/tile-restricted grouping | Did not consistently beat strong RIA/Wanda-style controls | Candidate promotion gate failed |
| Earlier 20-endpoint small-model confirmation | All 144 conditional cost ratios above one; selected CC costs 0.91-1.16% more at 125M and 3.28-3.56% more at 350M | Negative hardware/cost result under its own protocol |
| Sum/difference representation | Can improve over restricted selector representations; INT8 remains a strong storage/quality comparator | Representation evidence differs from ordinary CC and does not by itself establish new method novelty |
| Sequential learned pairing | Both OPT-125M and Qwen-0.5B nine-method screens fail frozen gates | No model-scale promotion of the failed candidate |
| Local residual-direction refinement | Reconstruction NMSE improves 4.20%/3.68%, below the 10% per-model gate | Local screen, not full-model PPL or a main result |

The complete sequential screen has 54 PPL values across WikiText, C4 development and PTB validation. Its dense OPT C4 PPL is 25.6145, distinct from the FFN scale dataset. On OPT, learned-forward C4 28.4958 improves static coding 28.6272 modestly. On Qwen, learned-forward 23.4320 is worse than fixed-forward 23.4203. It would be misleading to mix the favorable representation comparison with the failed same-format algorithm comparison.

For details see the [sequential report](../../validation/results/gcp_sequential_20261122a/REPORT.md), [routing strategy screen](../../validation/routing_graph/STRATEGY_SCREEN_REPORT.md), [earlier complete confirmation](../../validation/MAIN_CONFIRMATION_REPORT.md), and the [inventory of existing reports/protocols](../../paper/oneshot_cc_20261124/data/report_protocol_inventory.csv). These preserve the historical record instead of attributing all previous experiments to the final recipe.

# Claim-to-evidence map

| Proposed statement | Evidence | Status and acceptable wording |
|---|---|---|
| CC works on Transformers without retraining | Full-model OPT/Qwen PPL, zero-gradient records | Supported within the FFN scopes and budgets tested |
| CC loses less quality than coupled channel pruning at equal static work | OPT confirmation and Qwen-7B paired comparisons | Supported for tested controls; no universal structural-method claim |
| Bigger models benefit more | Within-family development scale curves | Descriptive positive association, not causal or universally monotone |
| Transformer is easier than CNN | Matched ConvNeXt/DeiT losses | Not supported; CNN loses less in this protocol |
| Accuracy does not drop | C4 penalties, PIQA raw/normalized and item changes | Too strong; say small quality loss and equal aggregate raw PIQA on one seed |
| Systolic execution is possible | Saved-weight packing, bit-level RTL/netlist checks | Supported for the declared macro and finite workloads |
| CC reduces compute cycles | Three tiles versus four, 72 paired workloads | Supported: 25% fewer array-run cycles |
| CC accelerates full LLM inference | No full accelerator with optimized dense baseline | Not established |
| CC is always faster at the macro boundary | Stronger free-index dense sensitivity | False for the short tested workloads |
| LS or RIA grouping is our novel algorithm | Existing pruning/permutation literature | Not a defensible claim |
| An original new algorithm passes strong gates | Candidate algorithm records | Not established |

# Data handling, statistics and reproducibility

All primary plots and tables are generated from JSON records rather than manually transcribed chart values. Paired differences use the same evaluation windows/items. The new Qwen-7B intervals use 10,000 paired bootstrap resamples with analysis seed 20261124. Vision uses paired class clusters and PIQA uses paired items. Intervals are descriptive and unadjusted for multiple exploratory comparisons; they do not capture arbitrary calibration-seed variation. No intervals are attached to deterministic hardware cycle counts.

The CPU evidence builder currently passes 461 checks across 60 directly referenced source files. These verify recorded source identities, recomputed PPL, final-layer counts, complete column partitions, identical LS-ablation masks, common covariances, the vision raw endpoint identities, hardware cycle ratios and final physical setup/hold signs. This is an audit of saved evidence, not a clean-machine reproduction of every GPU and EDA run. The exact check count and generator identity are in [audit JSON](../../paper/oneshot_cc_20261124/data/audit.json).

The new Qwen raw result has SHA256:

`1644e413f67f9b896043f6ee7f39ea62c38a347d13fbe84429a1b001ad1a9292`

Its pinned checkpoint revision is:

`d149729398750b98c0af14eb82c78cfe92750796`

The remote endpoint inventory finds all seven sets of 28 `.pt` objects. That check establishes presence, not a fresh payload-hash audit of 196 large remote tensors. The complete raw result, groups and recorded endpoint identities remain in the project/cloud evidence. The manuscript bundle includes compact sufficient loss/prediction records for aggregate replay; large weight tensors, original data assets and the complete EDA toolchain are not silently bundled or relicensed.

The hardware evidence archive is separately retained under the private project bucket with SHA256:

`6eb91672fc86c670d7cabd7a8fc12725fc1f4d19269001515912de7002fc8a4e`

It contains 232 evidence members; the original collection verified downloaded object identities and the archive member inventory. See the hardware collection receipts for the difference between object MD5, composite-object CRC32C and local SHA256. No cloud credentials or temporary signed URLs belong in the paper package.

# Paper positioning and remaining limits

The current manuscript can tell a coherent, defensible story: **ordinary one-shot CC transfers to Transformer FFNs, preserves more quality than a work-matched coarse structural support, and runs correctly on a selector-equipped systolic macro; actual acceleration depends on input delivery and setup costs.** The favorable 7B result strengthens the quality side and scale association. The fair CNN comparison and stronger dense hardware control keep the claim scientifically bounded.

A strong new-algorithm paper would require a candidate that beats established methods under identical representation, fitting and execution cost. That result has not emerged from the completed screens. A strong accelerator paper would require an optimized contiguous dense circuit, larger integrated workloads with concrete memory behavior, full-model traces and deployment arithmetic, and power or hardware timing measurements appropriate to its claims. Those are missing evidence, not results to invent in a report.

No new GPU work was launched for this document assembly. Existing completed results were collected and audited. The two finished documents provide a complete account of what has been measured, what failed and what is still unknown.

# Numerical appendix

The following appendix is generated from the same machine-readable data as the paper. It retains both grouping controls, all Qwen-7B strategies, every vision configuration and the negative sequential screen. The separate CSV/JSON files contain full precision, paired intervals and raw provenance; rounded values below are for reading.

<!-- GENERATED_TABLES -->

## OPT scale: both controls

| Model | Grouping | Corpus | Dense PPL | CC PPL | Change (%) |
| --- | --- | --- | --- | --- | --- |
| opt-125m | Wanda | WT | 28.8029 | 28.1189 | -2.3744 |
| opt-125m | Wanda | C4 | 25.9885 | 26.1059 | 0.4520 |
| opt-125m | RIA | WT | 28.8029 | 28.3262 | -1.6549 |
| opt-125m | RIA | C4 | 25.9885 | 26.1064 | 0.4539 |
| opt-1.3b | Wanda | WT | 15.1263 | 14.7415 | -2.5437 |
| opt-1.3b | Wanda | C4 | 15.5853 | 15.6421 | 0.3644 |
| opt-1.3b | RIA | WT | 15.1263 | 14.7364 | -2.5774 |
| opt-1.3b | RIA | C4 | 15.5853 | 15.6367 | 0.3295 |
| opt-2.7b | Wanda | WT | 12.8067 | 12.4290 | -2.9498 |
| opt-2.7b | Wanda | C4 | 14.0159 | 14.0554 | 0.2817 |
| opt-2.7b | RIA | WT | 12.8067 | 12.5201 | -2.2386 |
| opt-2.7b | RIA | C4 | 14.0159 | 14.0592 | 0.3083 |


## Qwen scale: both controls

| Model | Grouping | Corpus | Dense PPL | CC PPL | Change (%) |
| --- | --- | --- | --- | --- | --- |
| Qwen2.5-0.5B | Wanda | WT | 13.6484 | 14.0476 | 2.9253 |
| Qwen2.5-0.5B | Wanda | C4 | 19.1173 | 19.5048 | 2.0269 |
| Qwen2.5-0.5B | RIA | WT | 13.6484 | 14.0334 | 2.8205 |
| Qwen2.5-0.5B | RIA | C4 | 19.1173 | 19.5188 | 2.1002 |
| Qwen2.5-1.5B | Wanda | WT | 10.1060 | 10.3248 | 2.1657 |
| Qwen2.5-1.5B | Wanda | C4 | 14.5951 | 14.8764 | 1.9273 |
| Qwen2.5-1.5B | RIA | WT | 10.1060 | 10.3067 | 1.9863 |
| Qwen2.5-1.5B | RIA | C4 | 14.5951 | 14.8881 | 2.0082 |
| Qwen2.5-3B | Wanda | WT | 8.4544 | 8.6334 | 2.1163 |
| Qwen2.5-3B | Wanda | C4 | 12.5859 | 12.7957 | 1.6667 |
| Qwen2.5-3B | RIA | WT | 8.4544 | 8.6169 | 1.9221 |
| Qwen2.5-3B | RIA | C4 | 12.5859 | 12.8052 | 1.7424 |
| Qwen2.5-7B | RIA | WT | 8.2313 | 8.3542 | 1.4934 |
| Qwen2.5-7B | RIA | C4 | 12.5233 | 12.6704 | 1.1749 |
| Qwen2.5-7B | Wanda | WT | 8.2313 | 8.3516 | 1.4608 |
| Qwen2.5-7B | Wanda | C4 | 12.5233 | 12.6810 | 1.2593 |


## Qwen-7B: all seven strategies

| Method | Corpus | PPL | Change (%) |
| --- | --- | --- | --- |
| ria w4 ls | WT | 8.3542 | 1.4934 |
| ria w4 ls | C4 | 12.6704 | 1.1749 |
| wanda w4 ls | WT | 8.3516 | 1.4608 |
| wanda w4 ls | C4 | 12.6810 | 1.2593 |
| fixed w4 ls | WT | 8.4017 | 2.0698 |
| fixed w4 ls | C4 | 12.7172 | 1.5484 |
| ria w4 no ls | WT | 8.4042 | 2.0999 |
| ria w4 no ls | C4 | 12.7212 | 1.5802 |
| ria w8 ls | WT | 8.2507 | 0.2355 |
| ria w8 ls | C4 | 12.5480 | 0.1973 |
| channel match w4 ls | WT | 8.8025 | 6.9388 |
| channel match w4 ls | C4 | 13.1290 | 4.8362 |
| channel match w8 ls | WT | 8.4804 | 3.0257 |
| channel match w8 ls | C4 | 12.7356 | 1.6949 |


## OPT-1.3B confirmation: primary and secondary

| Seed | Corpus | Dense | CC | Channel | Wider channel |
| --- | --- | --- | --- | --- | --- |
| 23 | C4 | 13.7427 | 13.7991 | 14.5485 | 14.1313 |
| 23 | WT | 14.6237 | 14.4003 | 15.5123 | 15.3461 |
| 37 | C4 | 13.7427 | 13.7934 | 14.6695 | 14.1853 |
| 37 | WT | 14.6237 | 14.3268 | 16.0932 | 15.4937 |


## PIQA: both accuracy definitions

| Method | Correct / 1838 | Raw (%) | Normalized (%) |
| --- | --- | --- | --- |
| dense | 1317 | 71.6540 | 72.5245 |
| nm ria lsa ls | 1317 | 71.6540 | 71.9804 |
| channel obs w8 ls | 1318 | 71.7084 | 71.2731 |
| channel obs w16 ls | 1326 | 72.1436 | 71.8716 |


## Vision: all configurations

| Model | MAC saved (%) | Method | Top-1 (%) | Loss (pp) |
| --- | --- | --- | --- | --- |
| ConvNeXt | 4.9978 | cc wanda | 73.4250 | 0.4750 |
| ConvNeXt | 4.9978 | cc wanda ls | 73.7250 | 0.1750 |
| ConvNeXt | 4.9978 | channel wanda ls | 73.4938 | 0.4062 |
| ConvNeXt | 10.0132 | cc wanda | 72.6125 | 1.2875 |
| ConvNeXt | 10.0132 | cc wanda ls | 73.2875 | 0.6125 |
| ConvNeXt | 10.0132 | channel wanda ls | 73.0312 | 0.8688 |
| DeiT | 5.0031 | cc wanda | 69.3500 | 1.5750 |
| DeiT | 5.0031 | cc wanda ls | 70.0750 | 0.8500 |
| DeiT | 5.0031 | channel wanda ls | 69.6000 | 1.3250 |
| DeiT | 10.0061 | cc wanda | 68.4062 | 2.5188 |
| DeiT | 10.0061 | cc wanda ls | 69.5125 | 1.4125 |
| DeiT | 10.0061 | channel wanda ls | 67.5250 | 3.4000 |


## Negative sequential screen: opt-125m

| Method | Corpus | PPL |
| --- | --- | --- |
| dense | wikitext validation | 26.0335 |
| dense | c4 development | 25.6145 |
| dense | ptb validation | 38.2653 |
| int8 rtn | wikitext validation | 26.0150 |
| int8 rtn | c4 development | 25.6763 |
| int8 rtn | ptb validation | 38.3870 |
| axis cc | wikitext validation | 75.0683 |
| axis cc | c4 development | 53.0915 |
| axis cc | ptb validation | 107.5036 |
| partition 2of4 | wikitext validation | 51.1241 |
| partition 2of4 | c4 development | 40.2782 |
| partition 2of4 | ptb validation | 75.5012 |
| static codes | wikitext validation | 30.9618 |
| static codes | c4 development | 28.6272 |
| static codes | ptb validation | 47.7261 |
| fixed forward | wikitext validation | 31.6489 |
| fixed forward | c4 development | 28.6775 |
| fixed forward | ptb validation | 47.1456 |
| fixed reverse | wikitext validation | 31.5635 |
| fixed reverse | c4 development | 29.3010 |
| fixed reverse | ptb validation | 47.7793 |
| learned forward | wikitext validation | 30.8234 |
| learned forward | c4 development | 28.4958 |
| learned forward | ptb validation | 46.3355 |
| learned reverse | wikitext validation | 31.3490 |
| learned reverse | c4 development | 29.1162 |
| learned reverse | ptb validation | 47.1629 |


## Negative sequential screen: Qwen2.5-0.5B

| Method | Corpus | PPL |
| --- | --- | --- |
| dense | wikitext validation | 11.9152 |
| dense | c4 development | 19.7635 |
| dense | ptb validation | 24.7533 |
| int8 rtn | wikitext validation | 11.9448 |
| int8 rtn | c4 development | 19.7882 |
| int8 rtn | ptb validation | 24.8441 |
| axis cc | wikitext validation | 110.7822 |
| axis cc | c4 development | 75.8532 |
| axis cc | ptb validation | 132.6434 |
| partition 2of4 | wikitext validation | 47.3338 |
| partition 2of4 | c4 development | 44.3275 |
| partition 2of4 | ptb validation | 81.4892 |
| static codes | wikitext validation | 15.9496 |
| static codes | c4 development | 23.8780 |
| static codes | ptb validation | 31.6200 |
| fixed forward | wikitext validation | 15.6189 |
| fixed forward | c4 development | 23.4203 |
| fixed forward | ptb validation | 31.0734 |
| fixed reverse | wikitext validation | 15.8281 |
| fixed reverse | c4 development | 23.5892 |
| fixed reverse | ptb validation | 31.2897 |
| learned forward | wikitext validation | 15.5204 |
| learned forward | c4 development | 23.4320 |
| learned forward | ptb validation | 30.9041 |
| learned reverse | wikitext validation | 15.8833 |
| learned reverse | c4 development | 23.7076 |
| learned reverse | ptb validation | 31.7425 |


## All distinct integrated macro schedules

| Tokens | II | Stalls | Dense clocks | CC clocks | Ratio | Free-index ratio |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | False | 190 | 167 | 1.1377 | 0.8503 |
| 1 | 1 | True | 205 | 182 | 1.1264 | 0.8626 |
| 1 | 2 | False | 190 | 167 | 1.1377 | 0.8503 |
| 1 | 2 | True | 205 | 182 | 1.1264 | 0.8626 |
| 8 | 1 | False | 568 | 538 | 1.0558 | 0.9665 |
| 8 | 1 | True | 695 | 665 | 1.0451 | 0.9729 |
| 8 | 2 | False | 596 | 559 | 1.0662 | 0.9803 |
| 8 | 2 | True | 723 | 686 | 1.0539 | 0.9840 |
| 32 | 1 | False | 1864 | 1810 | 1.0298 | 1.0033 |
| 32 | 1 | True | 2375 | 2321 | 1.0233 | 1.0026 |
| 32 | 2 | False | 1988 | 1903 | 1.0447 | 1.0194 |
| 32 | 2 | True | 2499 | 2414 | 1.0352 | 1.0153 |


All six weight patches repeat each schedule exactly. They are functional coverage, not six independent timing estimates. The free-index ratio is a post-run counter sensitivity.

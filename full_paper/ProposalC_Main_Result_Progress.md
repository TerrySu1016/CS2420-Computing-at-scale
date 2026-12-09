# Proposal C: completed main-result evidence

Status: 11 November 2026 (UTC). The frozen main campaign completed at
01:17:29 UTC, and the CPU replay of stored statistics passed at 01:21:54 UTC.
Original proposals, failed experiments and all frozen launch records remain
preserved. The historical snapshots below describe earlier stages.

## Current answer

**The independent main study is complete. It supports a scoped feasibility
boundary; it does not establish a net accelerator win.** The
[completed manuscript](ProposalC_Paper_Main_Result.md) contains the abstract,
methods, all main findings, limitations, references and development appendix.
The [full report](validation/MAIN_CONFIRMATION_REPORT.md) retains every result.

- Twenty endpoints: two dense references and eighteen compressed models,
  with new calibration seeds 5/6/7 on OPT-125M and OPT-350M.
- Sixty PPL dataset evaluations, sixty full downstream benchmark evaluations,
  forty paired contrasts and 144 paired workload-cost comparisons.
- Ten certified connected circuits and 138 new packed-projection mapping
  checks. Physical area means standard-cell instance area; the logical
  schedule and measured circuit have different scales.
- Every scientific endpoint, task and declared contrast completed. The CPU
  replay reproduced stored statistics and cost arithmetic; no model was
  rerun or retuned after confirmation.

## What the result supports

Both CC families pass all three datasets' +10% PPL point limits and their
reserved-C4 conditional-average interval gates. On 125M, CC has a small
confirmed reserved-C4 advantage over its primary 0.825 structural control:
PPL ratio 0.994520, adjusted interval [0.990269, 0.998348]. That control,
however, fails one official-C4 point (seed 5: ratio 1.104025). The primary
125M pair therefore cannot support a fully PPL-matched cost conclusion.

| Declared comparison | PPL qualification | Whole task family | Cost ratio at prefill 128 / B=256 |
|---|---|---|---|
| 125M CC 0.82 / primary heads-FFN 0.825 | Direct seed 5 fails official C4 | Two direct-versus-dense intervals are inconclusive | 1.032567?1.035181 |
| 350M CC 0.875 / primary heads-FFN 0.875 | Pass | Three dense-relative intervals are inconclusive | 1.032818?1.035611 |
| 125M CC 0.82 / secondary heads-FFN 0.85 | Pass | Pass | 1.009137?1.011628 |
| 350M CC 0.875 / secondary heads-FFN 0.90 | Pass | ARC-Easy remains inconclusive | 1.006409?1.008727 |

Ratios below one favor CC; ranges are the three fixed pipelines, not
confidence intervals. All 144 actual cost ratios exceed one. Secondary
comparators were fixed before construction and remain secondary; they are
not replacements for failed primary comparisons.

The secondary 125M case meets all declared quality and task criteria but
still costs 0.91?1.16% more at the opportunity workload. It saves 1.20?1.45%
modeled cycles, while the packed circuit carries a 2.395% area premium.
Its worst-pipeline allowance is below 1.218% area premium, or more than
1.149% reduction of the current packed circuit area at unchanged cycles.
This is a quantitative redesign target, not an achieved design.
See [all break-even quantities](validation/MAIN_BREAK_EVEN_REPORT.md) and
[the ordered cost decomposition](validation/MAIN_COST_COMPONENTS_REPORT.md).

All thirty task contrasts pass the per-pipeline point margin. Twenty-four
also pass the adjusted interval gate; six are inconclusive because their
intervals cross the minus-two-percentage-point margin. None of those six
establishes a loss larger than the margin. The 350M primary result is thus a
PPL-constrained cost boundary, with downstream compatibility still unresolved.

These findings do not prove that every CC recipe, architecture, precision
or input-service contract fails. The current CC recipe leaves FC1 and V
dense; the array study excludes whole-chip memory/control costs and overlap.
LS/OBS and the grouping components have prior art. The contribution is the
joined quality, strong-control, input-service and measured-area boundary.

## Evidence gates and reproducibility

| Evidence gate | Completed evidence and claim limit |
|---|---|
| Functional validity | Full constructor replays, graph/cache checks, 138 new packed-projection checks, connected RTL/mapped checks and final-netlist certificates. GPU/RTL whole-model bitwise equivalence is not established. |
| Strong development controls | All equal-recovery arms, lower CC budgets and fine head/FFN grids completed. Original apparent wins and subsequent failures are retained. |
| Frozen confirmation | All 20 endpoints sealed before predictions; all 95 active-campaign steps completed. No result-dependent recipe change. |
| Quality uncertainty | All 40 declared contrasts completed with 50,000 paired draws; intervals condition on three fixed pipelines. |
| Second model | Same locked method and declared controls completed on 350M. This is not a universal scaling law. |
| Downstream tasks | Full PIQA, HellaSwag and ARC-Easy completed for every endpoint, with both accuracy metrics retained. Six interval gates remain inconclusive. |
| Physical cost | Ten connected circuit implementations and all twelve workloads accounted for. This is a cross-scale sensitivity, not measured whole-chip speed or energy. |

The [CPU stored-evidence replay](validation/results/main_artifact_reproduction.json)
passed: sixty raw identities, all forty statistical contrasts, all 144 cost
ratios and the original decisions, at absolute floating tolerance 1e-12.
It also checked every stored task sample number for finiteness. This does
not replace a full clean-machine model or physical-flow reproduction.

The [archive manifest](validation/large_evidence_manifest.json) records 67
losslessly compressed text/netlist files (2,003,354,610 original bytes;
214,058,461 archive bytes). Every archive has been verified against the
original bytes. The [reproduction guide](validation/ARTIFACT_REPRODUCTION.md)
explains verification, restoration and the excluded model/data/IP caches.

The [completed continuation](validation/results/main_campaign_continuation_v2_execution.json)
is the authoritative final execution record. The
[original native failure](validation/MAIN_NATIVE_FAILURE_CONTINUATION.md)
and [task-environment routing correction](validation/MAIN_TASK_ENVIRONMENT_CONTINUATION.md)
remain linked with their original receipts. The old retired-controller record
is historical, not an active experiment. All GPU work fit the existing 6 GB
card; no rented GPU was required or purchased.

## Earlier development snapshot (16:20 UTC)

**Latest execution update:** both full-constructor replays passed. The added
350M structural grid is complete: 0.875 passes all three development seeds,
and every tested lower budget fails WikiText. The six lower 125M batch
endpoints are complete: 0.775 fails all seeds and 0.80 fails two of three.
The nine lower 350M batch endpoints are running, followed by the twelve
fine 125M structural endpoints. These results will replace the earlier-grid
numbers below once the complete refined frontier is audited.

The original-batch cost comparison against the stronger 350M structural
boundary is now 1.03207--1.03571 at prefill 128 / bandwidth 256. The fixed-mask
unused-candidate audit saves no cycles on the three 350M batch endpoints and
at most 0.05545% on 125M. At the selected measured direct cell area, the
synthetic free-selection oracle still loses on all three 350M pipelines in
all twelve workloads. This is a conditional sensitivity, not a global
circuit lower bound or an independent confirmation.

A [one-time serial dispatch](validation/MAIN_DISPATCH_PROTOCOL.md) is waiting
for the complete refined frontier. Its source snapshot and
[decision rules](validation/FINAL_CONFIRMATION_DECISION_PROTOCOL.md) are
frozen. It will select the declared families, freeze the exact main launch,
construct seeds 5/6/7, evaluate every cost/PPL/task endpoint, and generate
the complete report. Launching that queue is not completing the main result.
At this timestamp, independent construction and prediction remain unopened.

The paragraphs below retain earlier development stages and their limitations.
The newer boundary above supersedes their pending-status statements.

**The strengthened joint comparison currently has no positive cost case.**
The completed original-grid join includes all ten certified circuits and
both models' three-seed batch recipes. Even at prefill 128 / bandwidth 256,
CC/direct standard-cell-area-times-cycle ratios are **1.00801--1.01063 on
125M** and **1.00570--1.00904 on 350M**. All 24 model/workload cases fail
the every-seed positive-cost rule. This supersedes the old FFN-only favorable
cases; the declared lower CC and structural refinements are still running.
See the [complete original-grid join](validation/results/final_development_frontier.json).
The exact [area definition](validation/PHYSICAL_AREA_DEFINITION.md) is
post-repair standard-cell instance area, not a minimized silicon footprint.

**New no-gradient progress:** OPT-350M at the 87.5% block budget now passes
the fixed quality gate on all three development seeds using OBS survivor
selection plus the same LS compensation. WikiText PPL is 24.17062, 24.14797
and 24.48549; C4 PPL is 20.95679, 20.97190 and 20.97981. All six values improve
over the corresponding original CC recipe; its seed-2 WikiText failure is
removed. This transfers established components rather than inventing OBS/LS.
The two-refit batch transfer is now complete on both models. Quality success
alone does not yet establish lower inference cost or an independent main result.

| Model / retention | Seed | Batch WT PPL | Batch C4 PPL |
|---|---:|---:|---:|
| OPT-125M / 0.82 | 0 | 31.02591 | 24.93400 |
| OPT-125M / 0.82 | 1 | 30.81563 | 25.05282 |
| OPT-125M / 0.82 | 2 | 31.14023 | 25.01607 |
| OPT-350M / 0.875 | 0 | 24.16633 | 20.92193 |
| OPT-350M / 0.875 | 1 | 24.04385 | 20.94255 |
| OPT-350M / 0.875 | 2 | 24.42770 | 20.94291 |

Every row passes both original development limits. The
[125M batch audit](validation/OPT125_MODERATE_BATCH_REPORT.md) is complete.
The improved CC recipe now receives a
[symmetric lower-budget extension](validation/BATCH_LOWER_BOUNDARY_EXTENSION.md),
rather than inheriting the old recipe's failing lower boundary. All fifteen
additional endpoints are declared before independent data are opened.

The original 125M head/FFN grid has completed all three seeds: 0.82 fails
because seed 2 reaches WT PPL 31.86984 (limit 31.68311), while 0.85 passes.
The [midpoint extension](validation/OPT125_HEAD_MIDPOINT_PROTOCOL.md) adds
0.825/0.830/0.835/0.840 to avoid attributing a coarse 3% sampling gap to a
benefit smaller than the roughly 2.4% selector area premium.

The actual common constructor has reproduced the entire 125M historical
batch and head/FFN endpoints exactly, after reproducing calibration moments
and checked candidate scores. The corresponding 350M replay is running.
Neither replay evaluates new quality data.

[Complete three-seed transfer report](validation/OPT350_CHEAP_TRANSFER_REPORT.md)
and [paired development figure](validation/figures/opt350_survivor_transfer/comparison.png).

All three strong head/FFN seeds pass at the original grid's lowest budget,
0.90. WT PPL is **23.73028 / 23.41930 / 24.08864** and C4 PPL is
**20.32441 / 20.44671 / 20.38290**. Its lower quality/cost
boundary is therefore still unmeasured. A declared extension adds 0.80,
0.825, 0.85 and 0.875 for every development seed, reusing the exact original
candidate scores. No minimum-cost claim or independent recipe freeze may
omit these stronger alternatives. See the
[boundary extension](validation/OPT350_HEAD_BOUNDARY_EXTENSION.md).

A separate [lossless candidate-service audit](validation/UNUSED_CANDIDATE_SERVICE_PROTOCOL.md)
is queued after the complete boundary. It preserves every selected input
identity and every weight while checking whether unused row-tile candidates
can be omitted. It conservatively retains the old metadata preload charge.
All nine declared endpoints will be included. No quality reevaluation is
needed because the weights and consumed inputs are unchanged; cycle results
are still pending. The selection and schedule checks pass
two small-case tests. The original cost frontier remains preserved.

A [perfect-service oracle](validation/PERFECT_SERVICE_ORACLE_PROTOCOL.md)
also grants CC free row-dependent input selection, no selector/group-map
metadata and direct-macro area. It is explicitly synthetic. Its results can
separate an input-service limitation from a lack of arithmetic opportunity
within the fixed tiling and schedule. Every lower CC endpoint will receive
the same lossless-service and oracle analyses. The
[final decision protocol](validation/FINAL_CONFIRMATION_DECISION_PROTOCOL.md)
fixes the downstream two-percentage-point tolerance and interpretation before
independent predictions; the final method/budget selection is still pending.

All ten connected hardware designs have completed timing/electrical checks
and final-netlist connectivity certification. The best alpha=2 predecode
macro has area 153,500.354 um²; the best alpha=1 broadcast macro has area
149,909.354 um². On the **older FFN-only** quality frontier, this produces
small favorable cases (best robust ratio 0.991307). Those results cannot be
combined with a claim that the stronger head/FFN frontier is complete. See the
[ten-circuit comparison](validation/IMPLEMENTATION_FRONTIER_REPORT.md) and
[certified catalog](validation/results/certified_hardware_catalog.json).

The completed matched-text long-context pilot now passes both development
quality limits: WikiText PPL 31.60261 and C4 PPL 24.97950 after 4,194,304 input
tokens. The now-completed equal-context head/FFN control also passes, at
31.49644 / 25.29926. It beats CC on WikiText while CC wins on development C4.
Thus the long-context recipe does not satisfy the prespecified strict
two-dataset dominance screen. Independent confirmation remains unopened.
The [matched trajectory figure](validation/figures/context_packing_vs_heads/comparison.png)
shows that CC is slightly better on both datasets at 1 Mi tokens, but the
WikiText ranking reverses at 4 Mi tokens. Its geometric-mean advantage at
the final endpoint is 0.4666%, below the fixed 2% descriptive screen.

The other completed controls are the fine FFN allocation, which reaches
32.69637 / 26.13519 and the quadratic KL FFN allocation reaches
32.24622 / 26.09987 (WikiText / development C4). Both miss the WikiText
limit. The matched SliceGPT control completed at 42.67706 / 36.06998,
missing both limits. The complete frozen family has now passed the source,
data, endpoint, mask and update-count audit. CC's nominal paired C4 interval
against head/FFN is [0.980176, 0.994062], conditional on one development
pipeline and 64 documents; its WikiText ranking remains worse. See the
[complete long-context control report](validation/CONTEXT_STRONG_CONTROLS_REPORT.md).
The three-seed moderate-budget studies are now using the released GPU.

The head/FFN run suffered a transient execution stall. Its final diagnostic
sample showed that progress had resumed, but it was unnecessarily interrupted
at approximately update 160. This was an execution decision error, not evidence
of an OOM or a persistent paging diagnosis. The partial log, cancellation and
review are preserved. A separately frozen restart uses checkpointed loss
intermediates with the same KL expressions. Full-vocabulary GPU tests show
bitwise-identical losses and gradients; all ten shared logged objectives
through update 160 also match exactly. The complete-model eight-update probe
took 9.87 seconds with no skipped updates. The full head/FFN restart has now
completed 1,024 updates and both saved quality endpoints. The prefix check
validates the tested early numerical behavior, not equivalence of two complete
trajectories (the original attempt was interrupted). See the
[execution extension](validation/CONTEXT_MEMORY_EXECUTION_EXTENSION.md),
[interruption review](validation/results/context_memory_interruption_review.json)
and [prefix comparison](validation/results/context_memory_prefix_audit.json).

The earlier complete short-context recovery comparison does not support a
quality-superiority claim over the strongest structural baseline. At 4M tokens, CC and coupled
head/FFN pruning have almost identical two-dataset geometric-mean PPL (ratio
0.999949), with opposite rankings on the individual datasets. CC also misses
the +10% dense quality gate. The first connected hardware implementation has
a measured area premium above the old OPT-350M logical cycle margins.
A paper-level accelerator win is therefore **not established**. These results
do not prove all CC implementations or model settings are a dead end.

## Completed recovery comparison

Six trajectories used identical input-token prefixes, optimizer updates,
fixed masks, FP16 deployment and disabled student dropout. KL means imitation
of the original dense model's full output distribution. Both graph labels
describe their allocation rules; their recovery objective is also KL.

| Method | Input tokens | WikiText-2 PPL | C4 development PPL |
|---|---:|---:|---:|
| Original dense | — | 28.80283 | 23.26959 |
| CC + teacher KL | 1,048,576 | 32.55729 | 25.29716 |
| CC + teacher KL | 4,194,304 | 32.14610 | 25.20595 |
| Graph-fine + teacher KL | 1,048,576 | 34.06517 | 26.71538 |
| Graph-fine + teacher KL | 4,194,304 | 33.11072 | 26.14645 |
| Graph-KL allocation + teacher KL | 1,048,576 | 33.21219 | 26.75061 |
| Graph-KL allocation + teacher KL | 4,194,304 | 32.41078 | 26.15832 |
| Heads + FFN + teacher KL | 1,048,576 | 32.42526 | 25.78910 |
| Heads + FFN + teacher KL | 4,194,304 | 31.90375 | 25.40003 |
| SliceGPT 512 + teacher KL | 1,048,576 | 47.88800 | 44.75054 |
| SliceGPT 512 + teacher KL | 4,194,304 | 46.71829 | 40.68437 |
| CC + ordinary CE, no dropout | 1,048,576 | 33.55778 | 25.35651 |
| CC + ordinary CE, no dropout | 4,194,304 | 34.10585 | 25.42898 |

At 4M tokens, CC improves geometric-mean PPL by 2.24% against the stronger
FFN graph allocation. Its WikiText PPL is nevertheless 11.61% above dense,
exceeding the fixed +10% tolerance. The threshold has not been relaxed.
The clean KL-versus-CE comparison separates the training objective from
removing dropout. Distillation and LS/OBS are established methods, not claimed
algorithmic novelties. All four structural controls have completed both
endpoints. The strongest control is coupled head/FFN pruning, and CC does
not dominate it on both datasets. SliceGPT remains poor at this width and
under this recovery protocol; this is not a universal claim about SliceGPT.

[Complete six-arm report](validation/TEACHER_STRONG_CONTROLS_REPORT.md),
[audit](validation/results/teacher_strong_controls_summary.json), and
[full-range and gate-detail figure](validation/figures/teacher_strong_controls/gate_detail.png).
Training wall times include concurrent CPU research activity and are resource
diagnostics rather than controlled runtime comparisons.

## Completed connected-hardware result

Both 8-by-4 tiles pass exact RTL and mapped arithmetic/forwarding checks.
After the same post-route repair, both pass setup, hold and electrical checks
at 10 ns under Nangate45 typical, with a common 796 um square die.

| Input capacity per PE | Cell area (um²) | Setup slack (ns) | Hold slack (ns) |
|---|---:|---:|---:|
| One candidate, direct | 156,754.864 | 2.724087 | 0.050478 |
| Two candidates, CC | 162,815.940 | 2.745211 | 0.050170 |

The measured premium is **3.8666%**. The maximum positive logical allowance
at the fixed OPT-350M +10% quality frontier is approximately 3.33%. Importing
the measured premium into that model produces no positive area-normalized
workload result. This is a small-macro/large-logical-array sensitivity study,
not a measured whole-chip result. SRAM, banking, global wiring, output buffers,
controller and detailed-route signoff remain unmeasured.

[Hardware report](validation/CONNECTED_TILE_REPORT.md) and
[figure](validation/figures/connected_tile/cost_boundary.png).
The earlier 2.1% single-bank estimate is historical evidence and must not
replace this connected-macro measurement in current claims.

## Other completed findings

- **Issue scheduling matters, within limits.** A feasible nonuniform issue
  schedule, charged for calendar preload and available to all methods, turns
  OPT-350M's 128-token/B=128 prefill allowance from -2.27% to +1.51%. Long
  prompts remain limited by input service. See the
  [schedule report](validation/APERIODIC_SCHEDULE_REPORT.md).
- **Recovery does not eliminate the input requirement.** All four saved CC
  recovery endpoints still require exactly 963,836 live input words/token
  across the modeled row tiles. The optimistic serial input/weight bound at
  T=2048, B=128 is 16,220,672 cycles, above the fixed graph schedule's
  15,468,996. This counts actual deployed nonzero weights and survives
  arbitrary input issue improvements under the declared interface. It is a
  fixed-layout linear-kernel bound, not an equal-quality whole-model proof.
  See the [protocol](validation/RECOVERED_INPUT_BOUND_PROTOCOL.md) and
  [exact recount](validation/results/recovered_input_bound.json).
- **Shared selection is not free input suppression.** The audited row masks
  expose the tradeoff between support sharing, quality and candidate inputs;
  reducing metadata does not automatically remove the second stream. See the
  [occupancy report](validation/SELECTION_OCCUPANCY_REPORT.md).
- **Average compression hides peak per-layer demand.** Restricting a 128-column
  array to 32 dual-input columns inflates the fixed OPT-350M layout by at
  least 17.97–18.67% in tile count. A new allocator would need new quality
  evidence. See the [capacity screen](validation/DUAL_COLUMN_CAPACITY_SCREEN.md).

## Work currently executing

1. The six-arm short-context teacher/CE comparison is complete and audited;
   its main-result gate fails. See the table and complete comparison above.
2. The OPT-350M CPU-optimizer-offload resource probe **passed** eight updates
   at 4,814 MiB peak allocated GPU memory in 41.5 seconds. This is resource
   evidence, not model quality; the current laptop can run the tested setting.
3. The matched-text 512-versus-2048 context pilot is complete. Only the long
   4M-token endpoint passes both quality limits. Both contexts saw exactly the
   same tokens and scored next-token positions. Teacher distributions differ
   across context arms; see the [interpretation](validation/CONTEXT_TARGET_INTERPRETATION.md).
   All four equal-context structural
   controls have completed and passed the audit under the
   [frozen branch](validation/CONTEXT_RECOVERY_PROTOCOL.md).
4. Lossless K=4/8 row-cluster broadcast is complete, including mapped checks,
   physical repair and final-netlist connectivity. All six original/broadcast
   circuits pass. On the old 350M quality frontier, the best robust CC/direct
   area-times-cycles ratio is 1.002186: still 0.219% worse. A matched-K=4
   comparison hides a better direct K=8 option. See the
   [completed broadcast frontier](validation/BROADCAST_FRONTIER_REPORT.md).

5. Connected candidate predecode is complete: all four physical variants pass
   synthesis/CTS/routing/hold repair and final connectivity. The exact runtime
   catalog verifies all ten final netlists and source/record chains.
6. OPT-350M at retention 0.875: run pure-diagonal OBS as an ablation and the
   previously selected OBS-plus-batch-refit finalist, each on all three old
   development seeds. The earlier finalist already improved C4 at 0.90 on
   seed 0; it had no WikiText evaluation. Preserve that history and the
   [explicit correction](validation/OPT350_BATCH_SELECTION_EXTENSION.md).
   Diagonal OBS is complete and all three seeds pass. The batch-refit family
   follows the original head/FFN grid in the serial GPU queue.
7. The OPT-350M head/FFN baseline grid is running: four original nominal budgets
   and all three seeds. Its actual compacted operators, remaining heads and
   KV work enter the same quality-gated execution comparison. The primary
   batch recipe is fixed before reading new scores; no seedwise best-method
   selection is permitted. Four additional lower budgets are now declared
   because the first seed still passes at the original minimum of 0.90.
8. The 125M moderate batch transfer, refined head/FFN grid and full-construction
   development replay follow. The additional 350M boundary executes after the
   existing replay queue. All must complete before independent construction.

At 4M tokens, extending context from 512 to 2048 changes WT PPL from 32.11614
to 31.60261 and C4 PPL from 25.19477 to 24.97950. The unchanged WT limit is
31.68311. The two-dataset geometric-mean PPL improves by 1.2274%. This is one
development construction seed and gradient recovery, not no-retraining
compression or proof of a CC-specific advantage. See the
[complete context audit](validation/CONTEXT_RECOVERY_REPORT.md).

All ten final repaired netlists now have exact ideal-connectivity
certificates in addition to the earlier mapped simulation and physical timing
checks. A conservative textual comparison was inconclusive for drive variants;
the preserved [extension](hardware/POSTROUTE_TRUTH_TABLE_EXTENSION.md) uses
exhaustive four-state cell truth tables. An independent Icarus run also checks
42,732 four-state combinations across all 96 combinational cell models. The
predecode family is included. This does not replace timing signoff.

The completed equal-context controls have 4M-token PPL 32.69637 / 26.13519
(graph-fine) and 32.24622 / 26.09987 (graph-KL), versus CC 31.60261 / 24.97950.
The head/FFN control completes at 31.49644 / 25.29926 and the SliceGPT control
at 42.67706 / 36.06998. All controls are complete; CC and head/FFN exchange
dataset rankings, so overall superiority is not established.

The historical [OPT-1.3B scale screen](validation/DIRECTIONS_SCREEN_REPORT.md)
also remains part of the evidence. At 87.5%, CC has WT/C4 PPL 15.29936 /
14.82125 and compensated FFN pruning 15.49906 / 14.84500; both are quality
eligible. This is one development seed with an older comparator family,
not a scaling law or proof that the CC hardware premium is repaid.
The [corrected scale execution analysis](validation/SCALE13_EXECUTION_REPORT.md)
now covers 180 layout/workload cases and all six completed circuits. Even
against those historical FFN-only controls, the best of 12 quality-eligible
frontier ratios is 1.017931 and the worst is 1.123622. C4's 0.16% improvement
at 87.5% has a paired interval containing no difference. These are one-seed
development results and a small-macro/large-array cost sensitivity, not new
model evaluations or a universal exclusion of larger models.

The [independent inference specification](validation/CONFIRMATION_STATISTICAL_SPECIFICATION.md)
and [sealed endpoint runner](validation/MAIN_ENDPOINT_EXECUTION_CONTRACT.md)
are prepared. Five paired-inference tests and six launch-guard tests pass.
These are execution safeguards, not new model-quality evidence. Standard
WikiText-test and official-C4-loader token assets have been prepared but no
new main endpoint has been evaluated on them. Reserved calibration seeds
5/6/7 and the independent 256-document set remain unopened for construction
and inference.

The [survivor/producer audit](validation/SELECTION_PRODUCER_TRADEOFF_REPORT.md)
also shows why better PPL can coexist with less removable producer work.
The new 125M cost audit includes the existing exact support-cleanup option.

The updated [prior-art boundary](validation/literature/current_execution_prior_boundary.md)
distinguishes existing joint pruning/regression and phase-specific sparse
hardware from the measurements this project still needs to establish.

The corrected [strong-control cost report](validation/STRONG_CONTROL_SCHEDULE_REPORT.md)
charges head removal, SliceGPT transforms and an equal last-query prefill
optimization. It also preserves an erratum: the first extension missed the
fully qualified baseline names in that optimization. Its apparent extra CC
margin is invalid; the corrected maximum K=1 allowance is 3.338%.

The [joint head/FFN-packing screen](validation/HEAD_PACKING_SCREEN_REPORT.md)
reconstructed all 36 original masks and used an exact cost/proxy frontier.
At the prespecified 85% total-cost budget, the hybrid proxy is 22.04% worse
than the newly optimized structural comparator after charging whole-platform
area. That branch does not trigger an expensive model trial. This is a
calibration-screen rejection, not a held-out PPL or universal impossibility.

These experiments use local resources. No GPU rental has been purchased.
The hardware tools and recovery jobs are substantial computations; launching
them does not count as completing validation.

## What still separates this from a main result

The [main-result gates](validation/PAPER_MAIN_RESULT_GATES.md) remain binding:
the original equal controls are now complete; identify and freeze one eligible recipe; use new
compression seeds 5/6/7; evaluate the reserved 256-document C4 confirmation;
repeat on a second model; run the full pinned downstream tasks; and compare
hardware cost at the same stated quality tolerance. The reserved calibration
and confirmation data have not been used for model selection.

If quality passes but the full cost margin fails, report that separation.
If a bounded design family fails independent confirmation, report a scoped
negative boundary. Do not turn a marginal development point into a positive
paper claim by changing its gate or omitting a stronger baseline.

## Professor's original questions

Transformer superiority over CNNs is still unproved. No-retraining compression
uses calibration statistics and weight compensation; gradient recovery is a
separate setting and must not be called zero-shot compression. The public
2019 paper already documents alpha candidate streams and bit-serial MX input
delivery; the current FP16/FP32 implementation uses a different arithmetic
contract. See the [original-input audit](validation/literature/original_mx_input_contract.md).

The earlier same-mask vision control also provides a concrete correction to
the exclusivity premise: LS recovers 2.025 accuracy points on ConvNeXt-B and
1.700 points on DeiT-B on their shared 8,000-image evaluation split. The total
pruned fractions differ, so this is evidence that both can recover without
gradient training, not an architecture ranking. See the
[completed role control](validation/PHASE2_REPORT.md) and the current
[claim-to-evidence map](validation/PAPER_CLAIM_EVIDENCE_MAP.md).

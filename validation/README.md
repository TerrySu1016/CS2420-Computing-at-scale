# Proposal C executable validation

The original preliminary scripts and 31 JSON records are preserved. This directory contains executable validation, pinned upstream source snapshots and append-only result ledgers. The first pilot is documented in [the phase 1 report](./VALIDATION_REPORT.md) and [its tables](./RESULT_TABLES.md). The follow-up is documented in [the phase 2 report](./PHASE2_REPORT.md) and [phase 2 tables](./PHASE2_RESULT_TABLES.md). See [the research plan](../ProposalC_Research_Plan.md) for the broader questions; execution prioritizes validation without assigning team roles.

## Completed main-result campaign

The [completed manuscript](../ProposalC_Paper_Main_Result.md),
[full confirmation report](MAIN_CONFIRMATION_REPORT.md) and
[claim-to-evidence map](PAPER_CLAIM_EVIDENCE_MAP.md) supersede the historical
stage summaries below. All 20 independent endpoints, 60 PPL evaluations,
60 full-task evaluations and 40 paired contrasts are complete. All 144
actual workload-cost ratios exceed one, but quality qualification differs
between the primary and prespecified secondary comparisons.

The 125M primary structural control fails one official-C4 point. Its
prespecified wider control and CC pass all quality/task gates, while CC
costs 0.91?1.16% more at prefill 128 / B=256. The 350M primary comparison
passes PPL criteria and costs 3.28?3.56% more; some task intervals remain
inconclusive. This is a scoped feasibility boundary, not a whole-chip
accelerator win or proof that all CC methods fail.

The [main launch](main_confirmation_launch.json),
[secondary-control extension](MAIN_QUALITY_MARGIN_CONTROL_EXTENSION.md) and
[decision protocol](FINAL_CONFIRMATION_DECISION_PROTOCOL.md) were fixed
before new construction and predictions. The
[completed active execution](results/main_campaign_continuation_v2_execution.json)
retains all 95 steps. The [original native failure](MAIN_NATIVE_FAILURE_CONTINUATION.md)
and [interpreter-routing correction](MAIN_TASK_ENVIRONMENT_CONTINUATION.md)
remain preserved; no result-based retuning occurred.

The [CPU evidence replay](results/main_artifact_reproduction.json) passed
all sixty raw identities, forty paired calculations and 144 cost ratios.
The [reproduction guide](ARTIFACT_REPRODUCTION.md) describes archive
verification/restoration and the distinction between stored-evidence replay
and a full clean-machine reproduction. Large text records and twenty
certified netlists are stored as gzip archives with exact original hashes.

The one-time dispatch and continuations refuse to overwrite evidence.
Do not restart them against this directory. All current model work completed
on the existing 6 GB GPU without rental.

## Historical stage summaries

**Current stage: the declared Phase 4 campaign is complete.** Start with [the consolidated report](./PHASE4_REPORT.md), [the Chinese discussion brief](../ProposalC_Phase4_Discussion_Brief_zh.md), or [the English working manuscript](../ProposalC_Paper_Draft.md). The campaign contains 129 new completed PPL evaluations plus 21 explicit references, 15 full downstream task evaluations and 20 primary hardware configurations. The [research position](../ProposalC_Phase4_Evidence_and_Paper_Plan.md) links the individual protocols and reports. OPT-125M has equal measured +5%/+10% frontier costs for the two primary methods; OPT-350M CC passes at 90% in all three development seeds, with the baseline falling back to dense on the limited tested grid. No full-chip acceleration or submission-ready paper is claimed.

Protocol snapshots retain their original execution chronology; the consolidated report gives the current completion status. Failed attempts, failed quality gates and explicit historical references remain distinct.

The course discussion deliverables are the [four-slide PDF](../discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and [editable PPTX copy](../discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx), with original photos and prior versions preserved.

The [phase 3 report](./PHASE3_REPORT.md) and [all phase 3 tables](./PHASE3_RESULT_TABLES.md) remain historical evidence: 40 full-model evaluations and 25 passing foundational tests. Its graph baseline lacks the own-method sensitivity allocation added in Phase 4, so its apparent CC advantage must not replace the newer fair comparison.

## Environment

The local validated setup uses Python 3.12, NVIDIA RTX 3060 Laptop 6 GB, PyTorch 2.3.1+cu121, Transformers 4.42.3 and NumPy 1.26.4. The existing global CPU-only PyTorch environment is preserved. Initial setup used a virtual environment with access to existing scientific packages. The requirements record the versions used; a separate clean install, including platform-specific wheels/build dependencies for inherited packages, has not been independently reproduced.

The validated environment already exists in this workspace; skip setup to use it. The original setup, from the project directory in PowerShell, was based on the existing scientific environment:

```powershell
python -m venv --system-site-packages .venv-validation
.\.venv-validation\Scripts\python.exe -m pip install -r requirements-validation.txt
.\.venv-validation\Scripts\python.exe -X utf8 validation/prepare_assets.py
.\.venv-validation\Scripts\python.exe -m pytest tests -q
```

Do not install a newer PyArrow unconstrained with NumPy 1.26: PyArrow 26 requires NumPy 2. The first setup attempt exposed that dependency mismatch; the environment now pins PyArrow 16.1.0. This was a setup failure, not a failed model experiment.

## Assets and provenance

[The asset manifest](./assets_manifest.json) records URLs, pinned revisions, sizes and SHA-256 hashes. Large public weights/data are stored under the ignored cache directory, while the small source snapshots are kept with their supplied license files. The local model loader uses `local_files_only=True` and does not execute remote model code. Compression has no optimizer or task-specific fine-tuning.

The C4 first training shard is sampled using the official loader's Python-random sequence: select a document uniformly, require more than 2,048 tokens, then select a valid starting offset. Calibration manifests record document indices, text hashes, offsets and a token-tensor hash. WikiText-2 test uses the official two-newline concatenation and full 2,048-token windows; the leftover tail is logged.

## G0: mathematical and representation checks

```powershell
.\.venv-validation\Scripts\python.exe -m pytest tests -q
.\.venv-validation\Scripts\python.exe -X utf8 validation/run_oracles.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/run_synthetic_mechanism.py
```

The tests cover feasible integer budgets, partition/capacity invariants, exact integer selector execution, non-divisible tiles, empty slots, serialization, independent augmented-design LS, a held-out correlated-feature reconstruction example, the Schur residual identity, scale invariance, fixed-mask OBS support, shared-support LS and the RIA extraction. SliceGPT's layer fusion and unsliced rotation are checked against unchanged logits on a small OPT architecture.

[The core](../ccpack/core.py) uses `[output,input]` weights and `[input,sample]` inputs. Its packed executor and scalar tile executor verify arithmetic; they are not performance kernels or a cycle-accurate model of the 2019 input network. NPZ files are portable reference artifacts, not a proposed on-chip bitstream.

The exact grouping oracle solves a fixed-size set-partition surrogate on 12/16 input channels and α=2/4. Its certified bounds do not establish optimal full-model quality. Storage/bandwidth examples in [the oracle output](./results/oracle_and_bounds.json) are explicitly analytical bounds, not hardware measurements.

[The synthetic mechanism study](./run_synthetic_mechanism.py) tests held-out LS reconstruction with controlled input correlations and an explicit distribution-shift counterexample. It illustrates when local recovery is possible; it does not establish which real architecture has those properties.

## G1: official OPT-125M reproduction

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_opt.py --methods dense wanda sparsegpt-original magnitude
```

[The wrapper](./run_opt.py) calls pinned official Wanda OPT and SparseGPT pruning functions. It replaces remote loading with the identical locally pinned calibration examples, adds provenance and uses direct full-model evaluation. It logs both FP32-logit token NLL and the original FP16-cross-entropy convention. All 72 block linear weight matrices are in scope; embeddings, LM head, biases and normalization parameters are untouched.

The official implementation files are not edited. An explicit `sparsegpt-wanda` option is also available to inspect that repository's variant; it is not required to establish the original SparseGPT reproduction. Passing G1 does not prove the proposed grouping method works.

## G2: development comparison

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_development.py
```

[The frozen development configuration](./g2_protocol.json) specifies seed 0, the same 128 C4 calibration sequences, ρ=0.5 and the **WikiText-2 validation split**. Its results are exploratory and distinct from G1's test-set reproduction. The runner invokes configurations sequentially on one GPU and writes separate UTF-8 logs. Result ledgers append rather than overwrite.

Comparators are contiguous one-of-two groups, a simple swap heuristic, official RIA reallocation using Wanda/RIA scores, and activation-ranked channel deletion with exact shared-support LS. RIA uses its full linear assignment path, not its faster block-restricted variant. [The adapter](../ccpack/torch_methods.py) extracts the official reallocation body and changes its hard-coded `cuda:7` to the supplied device; score/group/keep-mask invariants are tested. The swap heuristic is a development baseline, not a claimed new algorithm.

The initial grouped methods use the same fixed-mask SparseGPT-style OBS approximation. It is not exact row-wise LS. The channel baseline uses exact LS because its common support permits one factorization for all rows. The adaptive follow-ups add batched exact row-wise anchored LS, and retained ratio 0.875. All compensated methods use the same damping fraction. Scores are recomputed from compressed-prefix inputs; consequently, whole-network with/without-compensation comparisons can also change later masks. They are pipeline comparisons, not a fixed-global-mask causal intervention. RIA's native raw-score objective differs from the swap heuristic's squared-score objective; this is disclosed in the report.

For the recorded adaptive follow-up sequence (run only after the initial sequence has completed):

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_followup.py
```

This runs the configurations in [the follow-up protocol](./g2_exact_followup.json), same-split official unstructured baselines, and SliceGPT. To run the additional [RIA fairness follow-up](./ria_exact_followup.json):

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_g2.py --grouping ria_wanda --compensation exact_ls --rho 0.5
```

The [locked light-budget robustness check](./robustness_followup.json) reuses seed 0 and adds seeds 1 and 2:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_g2.py --grouping swap --compensation obs --rho 0.875 --seed 1
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_g2.py --grouping swap --compensation obs --rho 0.875 --seed 2
```

Do not run these GPU jobs simultaneously. These launchers append new results and do not silently skip or overwrite completed records. For a failed sequence, run only the missing configurations after inspecting its ledger/log, rather than restarting the whole sequence.

For SliceGPT after the other GPU jobs finish:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_slice.py
```

The pinned 2024 SliceGPT snapshot uses official fusion/rotation/slicing without recovery fine-tuning, batch-one C4 calibration, random final orientation and the common validation evaluation. This is a **common-data baseline**, not reproduction of its original calibration protocol. The actual model shapes, added shortcut matrices, embedding/head treatment and total parameter ratio are logged; a 50% residual-dimension reduction must not be interpreted as 50% end-to-end latency or memory.

The [additional control protocol](./slice_followup.json) checks full residual width 768 and a milder width of 672. Run it on an idle GPU after the other experiments:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_slice_controls.py
```

## Public-data vision exploration

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 validation/prepare_vision.py
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_vision.py
```

[The protocol](./vision_protocol.json) uses 2,000 public ImageNet-V2 images for calibration and 8,000 disjoint images for evaluation. It is not the standard ImageNet evaluation. Both model families use the same sampled images and preprocessing; numerical labels and duplicate-content checks protect the split. The ledger includes per-image outcomes and pruned operator coverage. The image dataset is not relicensed by the code repository's license.

## Summaries and integrity

### Phase 4: fair quality frontiers and implemented hardware costs

Start with the [evidence map](../ProposalC_Phase4_Evidence_and_Paper_Plan.md) and
[execution contract](./PHASE4_PLAN.md). This campaign is still running until each
declared matrix has a verified complete summary. The original reports and slide
copies are preserved; a completed early result does not imply that later jobs
have finished.

GPU ownership is serial. The existing one-off launchers retain completed results
and explicit historical references; inspect a retained failure before resuming.
Do not start a second copy while another process owns the same stage or GPU.
The main stage order is:

1. [Fair coarse grid](./run_phase4_curve_suite.py): 54 points, including 12 exact prior references.
2. [Initial OPT-350M](./run_phase4_second_model_suite.py): seven points, including its dense reference.
3. [Full downstream tasks](./run_phase4_lmeval_suite.py): five pipelines and fifteen full task evaluations.
4. [Alpha sweep](./run_phase4_alpha_suite.py): six points, including two exact alpha-2 references.
5. [Fine budget grid](./run_phase4_refinement_suite.py): 42 new points, then a frozen primary decision.
6. [Fresh confirmation](./run_phase4_confirmation_suite.py): a new dense reference and four compressed pipelines, using seeds 3/4.
7. [Mixed-candidate prototype](./run_phase4_hybrid_suite.py): nine points, including three exact graph references.
8. [OPT-350M extension](./run_opt350_refinement_suite.py): eighteen points, including two initial references.
9. [Component checks](./run_component_ablation_suite.py): nine points, including two exact references.

Run a needed launcher with `.\.venv-validation\Scripts\python.exe -X utf8 -u`
from the project root. Some launchers wait for their predecessor's completed
ledger rather than starting GPU work immediately. The downstream launcher uses
the separate pinned lm-eval environment internally. The
[metadata serialization amendment](./LMEVAL_EXECUTION_NOTES.md) records an execution
failure and its correction without counting it as another quality observation.

Reporting commands below require the corresponding complete matrices and do not
rerun language-model inference:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase4_curves.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase4_extensions.py second_model
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_lmeval.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase4_extensions.py alpha
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_refined_curves.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase4_extensions.py confirmation
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase4_extensions.py hybrid
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_development_extensions.py opt350
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_development_extensions.py components
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_fp_broadcast.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_payoff.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/audit_input_delivery.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_input_footprint.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_linear_storage.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/finalize_phase4.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/update_paper_results.py
```

The input-delivery audit reconstructs masks on CPU and accepts them only if they match the
evaluated mask hashes. It counts input demand under an isolated-group bank model,
not array cycles or DRAM traffic. It waits if the alpha sweep is incomplete.
Report regeneration does not alter frozen confirmation choices. Do not create new
choices after inspecting fresh outcomes and describe them as confirmed.

The footprint screen only derives counts from those verified masks. Its optional
dead-producer compaction is not implemented and is not inserted into measured
frontiers. Final consolidation and manuscript population require all declared
matrices; [execution notes](./PHASE4_EXECUTION_NOTES.md) distinguish reporting
corrections from changes to numerical experiments.

The hardware implementation/validation recipes are in the
[frontend protocol](../hardware/PROTOCOL.md),
[single-PE protocol](../hardware/FP_MAC_PROTOCOL.md), and
[integrated broadcast protocol](../hardware/FP_BROADCAST_PROTOCOL.md).
They preserve the original single-PE 5 ns failures separately from the later
integrated 10 ns study. Source snapshots, mapped netlists, constraints, oracle
vectors, tool/library identifiers and logs support each result. No full-chip,
power, silicon or measured end-to-end speed claim follows from these macros.

### Phase 3: moderate budgets and tile-aware allocation

The [phase 3 protocol](./phase3_protocol.json) freezes a 34-evaluation matrix: one dense reference; shared-input-channel pruning, uniform CC, family-based tile-aligned CC and sensitivity-based tile-aligned CC at 87.5% and 75% global value budgets over three calibration seeds; and SliceGPT widths 672, 576 and 512 over the same seeds. Vision is an appendix, and light LoRA is outside this core matrix.

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase3_suite.py
```

This launcher runs sequentially on the local GPU and skips completed configurations and preparation caches. On a runtime failure it stops; inspect the append-only ledger and named log before resuming. Preparation collects pristine-dense second moments and full RIA pair partitions once per seed. The partial-pair adaptation retains the cheapest pairs as combined groups and splits the remainder into singletons; it is not presented as a new grouping search algorithm. All CC and channel recipes share the same moments and anchored LS rule. This dense-trajectory convention differs from phase 2's compressed-prefix calibration.

After the original matrix finishes, run the [six-control graph-slicing addendum](./phase3_graph_addendum.json). It uses FFN widths 2,496 and 1,920 with attention dense, matching the global value budgets and providing a stronger structural baseline without runtime gathers. It was declared after early uniform seed-0 outcomes and before allocation/SliceGPT outcomes. It does not tune or change CC recipes.

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase3_graph_suite.py
```

The [new holdout manifest](./phase3_holdout.json) selects 64 documents disjoint by document index and text hash from calibration seeds 0/1/2 and the earlier mechanism sample. The first qualifying candidate was seed 38. Rejected candidate document sets were not evaluated with models. The holdout comes from the pinned C4 training shard and is not the official C4 validation benchmark. This round uses full WikiText-2 validation and this C4 sample; it does not revisit WikiText-2 test to select recipes.

Sensitivity uses 48 single-operator interventions, each evaluated on the first four calibration sequences against pristine-model predictive distributions. A declared quadratic KL proxy and exact finite budget solver allocate 128-column removal units. This proxy is an approximation, not a measured global optimum. The family and sensitivity allocations match the uniform recipes' total weight-value slots, weighted by output rows; per-layer retained fractions can differ.

After all runs finish, these commands verify and summarize existing records without GPU model reruns:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 validation/verify_phase3.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/account_phase3.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase3.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/finalize_phase3_report.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/check_integrity.py
```

The verifier requires all 40 configurations including the graph addendum, checks budgets, per-window losses, calibration/holdout identities, compact-channel and graph-sliced execution, packed execution, actual SliceGPT shapes and the 25-test result. The accounting includes selectors, maps, tile padding and the language head. Its alpha 2/4/8 selection-tree comparison is an explicit analytical interface study; it does not measure physical area, delay or end-to-end speed. Conditional paired document-bootstrap intervals and secondary rank correlations have their limitations stated in the generated tables. The [updated literature notes](./literature/phase3_hardware_prior_notes.md) identify direct prior work on hardware-aware allocation and tile sparsity.

A separate CPU-only resource-planning identity check can be reproduced with `python validation/check_dual_ls_identity.py`. It compares a removed-support quadratic update with independent augmented least squares in 90 small float64 cases. It neither changes the frozen GPU solver nor establishes model quality, FP32 stability or runtime gains.

### Phase 2: operator roles, frozen supports and stronger controls

The [initial role-screen protocol](./phase2_protocol.json) was followed by explicitly declared adaptive extensions: [grouping comparison](./phase2_fc2_followup.json), [affine controls](./phase2_affine_protocol.json), [matched work allocation](./phase2_allocation_control.json), [physically sliced channels](./phase2_channel_control.json), [frozen confirmation](./phase2_confirmation.json), [confirmation addendum](./phase2_confirmation_addendum.json), and [vision operator-role controls](./phase2_vision_protocol.json). The recipe is selected on validation, frozen before the new test evaluations, and the original 10% quality limit is retained.

These are the original stage launchers, in order. Read their ledgers before rerunning them; the first three append results and are not idempotent:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase2_diagnostics.py
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase2_fc2.py
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase2_controls.py
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase2_channel.py --seed 0 --eval-split validation
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_phase2_remaining.py
```

The final launcher skips completed confirmation, channel and vision combinations; it is suitable for resuming only after inspecting a failure. GPU work remains sequential. Saved FC2 states contain compressed weights and exact masks, plus biases for the two affine controls. State hashes bind held-out tests and fixed-support ablations to the selected runs. Local mechanism measurements use 16 additional C4 documents and verify both document-index and content-hash disjointness from calibration.

The channel control physically reduces every FFN hidden width from 3,072 to 2,304, slices the upstream projection and bias, and reconstructs the downstream projection with shared-support LS. Its actual matrix shapes produce the same 4,320 block-linear tiles as FC2-only CC. It has no selectors and reduces activation width, so matching tiles does not imply equal hardware cost.

After the experiments are complete, checks and summaries require no GPU model reruns:

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 validation/verify_phase2.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/account_phase2.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_phase2.py
```

The [phase 2 ledger verifier](./verify_phase2.py) checks saved-state hashes, exact budgets, calibration/evaluation identities, channel graph checks, identical vision masks, per-image results and the 21-test report. The [hardware accounting](./account_phase2.py) adds the vocabulary head and explicit selector/map bits; it is an analytical bound, not a timing benchmark. The summary figures are under [figures/phase2](./figures/phase2).

### Phase 1 summaries

```powershell
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_results.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/check_integrity.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/account_tiles.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/verify_results.py
```

The summarizer derives Markdown tables, JSON summaries and static PNG/PDF figures. Vision intervals use paired resampling within fixed classes and condition on the chosen calibration split. The integrity check compares historical inputs and pinned asset/source hashes. Tile accounting uses actual recorded OPT shapes and fixed array dimensions; it is a conditional work model, not a measured hardware result. Run the final ledger verifier after every recorded experiment is complete; it checks the expected matrix, budgets, shared evaluation tokens, distinct seed calibration, per-image correctness and the SliceGPT dense endpoint without rerunning models.

## Interpretation limits

- OPT-125M and a small number of pipeline seeds establish a pilot, not broad-model generality. Two vision checkpoints do not represent every CNN or Transformer.
- Packed slot count is not latency/area. Grouped methods may require all original activation channels, while channel deletion can reduce input delivery.
- A GPU running masked dense GEMMs does not measure a custom MX systolic array.
- The CNN/Transformer hypothesis still requires matched-task data, calibration and evaluation. No result here establishes Transformer superiority over CNNs.
- Hardware clock/area/routing and paper-scale quality claims remain gated by independent validation.

Do not overwrite the historical result file when running the old prototype. All new ledgers are under this directory's results subdirectory.

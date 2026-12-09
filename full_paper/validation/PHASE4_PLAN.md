# Phase 4: publication gates and execution order

Status: in progress. Target: an efficiency/hardware-aware ML workshop. A full conference submission remains conditional on stronger evidence. The completed [phase 3 evidence](./PHASE3_REPORT.md) remains unchanged.

## Execution boundaries

First complete hardware-cost evaluation using actual tools and establish fair allocation baselines; then assess benefits using matched-quality curves. Yosys area and OpenROAD timing/parasitic estimates are tool results under a specific process library and design assumptions. They are not silicon measurements and cannot be directly assigned to an unimplemented FP16 MAC. Results for seeds 0/1/2 have already been inspected and remain development evidence. Reserve previously unused seeds 3/4 for fresh confirmation, freezing the selected configurations and independent document sample before observing their quality. Historical seeds will not be relabeled as confirmation data.

## Ordered deliverables

1. Break-even against dense **and** coarse pruning, including unchanged work, clock, area and routing. Evaluate a registered input-selection/broadcast frontend at alpha 1/2/4/8, with alpha 1 as a baseline, using Yosys and OpenROAD plus a pinned open library. Preserve the interface, endpoint loads, constraints and tool/library hashes. Start with frontend isolation, then add a real MAC or leave full-MAC claims explicitly unresolved.
2. Give physically narrowed FFNs their own calibration-only sensitivity measurements and the same integer allocation solver as CC. Match total 128-by-128 block tiles. Sweep nominal retained budgets 95%, 90%, 87.5%, 85%, 80%, 75%; log realized integer budgets. Run existing development seeds 0/1/2. Reuse identical historical configurations by explicit ledger references instead of relabeling results as fresh measurements.
3. Compare each method's cheapest **measured** point satisfying +5% and +10% PPL limits. Keep nonmonotone points and failures. Do not claim an unmeasured threshold crossing from interpolation. Conditional paired document bootstrap intervals describe the fixed pipelines; they do not establish across-model or population-seed uncertainty.
4. Implement a cost-aware mixed candidate space only after the [HSP overlap decision](./literature/phase4_hsp_decision.md). Treat the allocation solver as an adaptation of known multiple-choice knapsack allocation. Include pure-method restrictions as ablations and charge provisioned selector hardware even when a selected layer uses channel pruning.
5. Add OPT-350M first, retaining the same task family to isolate scale. Benchmark solver memory and numerical equivalence before expanding exact row-wise compensation. A modern Qwen family is a subsequent generalization check, not a substitute for a failed OPT comparison.
6. Evaluate selected dense/CC/coarse/mixed models with a pinned lm-eval-harness and zero few-shot examples on PIQA, HellaSwag and ARC-Easy. Record task versions, prompts, model/tokenizer revisions, per-example outcomes and paired uncertainty. Avoid tuning the recipe on these task outcomes.
7. Finish the alpha 2/4/8 quality-cost sweep and targeted grouping, compensation, allocation and calibration-size ablations. Reserve new confirmation seeds and new C4 documents until development decisions are frozen. Retain SliceGPT's current conclusion as “under this common-data protocol” unless its recommended full protocol is reproduced.

INT8, light LoRA and a cycle simulator follow the required gates. Vision stays in supporting evidence. No GPU rental is authorized or currently needed; request a concrete resource allocation if measured memory/runtime requires one.

## Development curve contract, declared before new outcomes

For OPT-125M the dense block-linear reference is 5,184 tiles and the head is 2,358. Each nominal ratio maps to `12 * floor(5184 * ratio / 12)` tiles, so both graph-consistent FFN widths and CC can reach the same total integer cap.

The CC curve extends the frozen phase-3 family: allocate removals to FC2 until its half-density floor, then to Q/K/attention-output projections. The fixed allocation balances integer removal units in deterministic layer order. The adaptive allocation minimizes the same quadratic half-intervention KL proxy as phase 3. The coarse curve instead halves an entire FFN in each isolated sensitivity intervention, physically slicing FC1 and FC2 with exact shared-support LS; allocate its width removals from those own-method KL scores, in units of 128 hidden channels. Each sensitivity uses the same four calibration sequences. Identical solver rules do not make the eligible operator spaces identical, and that limitation remains visible.

Development uses the frozen phase-3 C4 holdout and WT validation. New confirmation evaluation will use a separately frozen C4 sample disjoint from calibration seeds 0 through 4 and every previously used C4 evaluation sample. Historical WT test is not a new holdout.

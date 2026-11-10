# Proposal C: completed Phase 4 evidence

## Overview

**The predefined experimental matrix is complete. Its results support a narrower research question, not a promise of publication or whole-system acceleration.** The central question is whether the work saved by column combining, after fair compensation and allocation, can pay for its input network.

- After giving the OPT-125M channel-pruning baseline the same per-layer sensitivity allocation, the earlier clear CC advantage at the 87.5% budget disappeared.
- Complete records cover a second model, fine budget grids, fresh-data confirmation, full downstream tasks, an alpha sweep, and component ablations. Both passes and failures are retained below.
- Of the 12 paired downstream intervals comparing CC with channel pruning, **12 include zero**. This does not establish equivalence.
- Under fixed allocation, alpha 4/8 performs worse than alpha 2 at both budgets on both PPL datasets: **True**. Larger groups also increase measured macro area.
- The 16-receiver floating-point broadcast macro adds approximately 4.34%/5.86%/10.16% area at alpha 2/4/8. All pass under the common 10 ns target; the earlier single-PE failures at 5 ns are retained.
- The local 6 GB GPU completed this validation, with no rental needed for these experiments. Full input delivery, additional larger-model families, INT8, and LoRA remain future work.

## 1. Completed matrix and reused evidence

| Stage | Completed rows | Exact references | New PPL evaluations |
|---|---:|---:|---:|
| Fair OPT-125M coarse grid | 54 | 12 | 42 |
| Initial OPT-350M | 7 | 0 | 7 |
| Alpha 2/4/8 | 6 | 2 | 4 |
| OPT-125M fine grid | 42 | 0 | 42 |
| Fresh OPT-125M check | 5 | 0 | 5 |
| Mixed-candidate prototype | 9 | 3 | 6 |
| OPT-350M robustness | 18 | 2 | 16 |
| Component checks | 9 | 2 | 7 |

Total: **150** complete PPL ledger rows, including **21** explicit references and **129** new PPL evaluations. References are not fresh replicates. Five additional downstream pipelines give fifteen full task evaluations. Reported primary hardware comprises twelve frontend, four single-PE and four integrated-broadcast configurations; additional test vectors are validation, not extra hardware samples.

There are 1 retained PPL execution failures and 1 retained downstream execution failures. Execution failures are distinct from completed models that fail a quality requirement.

Non-numerical report corrections and separate physical targets are recorded in [the execution notes](./PHASE4_EXECUTION_NOTES.md).

## 2. Fair matched-work quality

Both methods use their own sensitivity measurements, anchored LS and the same integer allocation rule. Their eligible operator spaces differ. Values below are mean WT PPL over three development calibration pipelines, at 87.5% block work.

| Model | Channel + LS | CC + LS | Matched block tiles |
|---|---:|---:|---:|
| OPT-125M | 30.0572 | 30.2255 | 4536 |
| OPT-350M | 26.2124 | 25.0818 | 16128 |

The initial 75% tests fail the +10% quality requirement in both models for both primary methods. A smaller loss at that budget is not a passing deployment point. See [OPT-350M robustness](./OPT350_REFINED_REPORT.md) and [all refined OPT-125M points](./REFINED_CURVES_REPORT.md).

## 3. Same quality and conditional hardware allowance

Every development seed must pass both PPL datasets. Select only measured points; dense fallback is allowed. The first allowance assumes equal clock and equal PE count. The equal-area column extrapolates the integrated alpha-2 macro ratio globally and assumes continuously divisible throughput. Neither is measured latency.

| Model | PPL limit | Channel tiles | CC tiles | Unchanged linear tiles | Fixed-PE extra-work allowance | Equal-area screening allowance |
|---|---:|---:|---:|---:|---:|---:|
| OPT-125M | +5% | 4608 | 4608 | 2358 | 0.0 | -289.44 |
| OPT-125M | +10% | 4404 | 4404 | 2358 | 0.0 | -280.97 |
| OPT-350M | +5% | 18432 | 18432 | 1636 | 0.0 | 0.00 |
| OPT-350M | +10% | 18432 | 16576 | 1636 | 1856.0 | 1022.16 |

Zero or negative allowance cannot pay positive additional work under that scenario. A positive allowance requires an actual input schedule before claiming payoff.

An entirely dense fallback uses the direct-input design in the separate-implementation screen. It is not charged for an unneeded CC network. Individual graph layers on a chip that needs CC elsewhere do not recover provisioned selector area.

Fresh OPT-125M point gates: **{'cc_sensitive': True, 'graph_sensitive': True}**. Both new calibration seeds must pass for each method. Individual interval crossings remain visible. The confirmed fixed-PE extra-work allowance is **0** tile units. A null value means a required gate failed; it must not be interpreted as zero cost. The OPT-350M extension is adaptive development, without fresh confirmation.

![Conditional quality/cost screen](./figures/phase4/payoff_screen.png)

[Full formulas and scenarios](./PAYOFF_REPORT.md) | [Fresh confirmation](./PHASE4_CONFIRMATION_REPORT.md)

## 4. What the input network costs

The integrated hardware measurement includes arithmetic, input registers and selection in one macro. It assumes alpha FP16 words arrive each cycle. It omits SRAM, gathering, banking, inter-column scheduling, CTS, detailed routing/DRC, power and silicon. The static mask audit checks input selections rather than coefficient-zero elimination or a reuse-optimized controller.

| Alpha | Budget | Selected original input dimensions | Mean words per group / 128-row service |
|---:|---:|---:|---:|
| 2 | 87.5% | 93.71% | 1.4983 |
| 4 | 87.5% | 94.42% | 1.4953 |
| 8 | 87.5% | 94.82% | 1.4930 |
| 2 | 75.0% | 96.40% | 1.6862 |
| 4 | 75.0% | 96.69% | 1.6789 |
| 8 | 75.0% | 96.67% | 1.6692 |

These are address-demand counts, not DRAM reads or array cycles. A chip provisioned with selectors pays their area even in layers that use channel pruning. Minimum compact selector metadata can decrease with larger alpha while logic area increases.

[Integrated hardware](./FP_BROADCAST_REPORT.md) | [Input-demand audit](./INPUT_DELIVERY_REPORT.md) | [Original single-PE timing failures](./FP_MAC_REPORT.md)

A further [static producer-footprint audit](./INPUT_FOOTPRINT_REPORT.md) shows that the executed CC graph retains FC1 outputs that no FC2 row selects. Ordinary dead-feature compaction could remove some producer tiles, but that graph was not implemented or quality-evaluated. Those hypothetical savings are not substituted into these frontiers. A null payoff result is conditional on the executed pipeline, not every possible CC compiler.

The [linear-weight encoding screen](./LINEAR_STORAGE_REPORT.md) separately counts FP16 values, singleton/pair flags, input maps and selectors at the same quality frontiers. It is a specified-format size calculation, not a serialized checkpoint or measured traffic. Compute-limited area screening and parameter-stream size must not be conflated into an unmeasured overall speedup.

## 5. Downstream, alpha and components

All full-task per-example outcomes, prompts and paired intervals are retained. The task study uses OPT-125M and one development calibration seed; it does not supply an OPT-350M task result or five-seed uncertainty.

![Paired task differences](./figures/phase4/downstream_paired.png)

| Alpha | Budget | WT PPL | C4 PPL |
|---:|---:|---:|---:|
| 2 | 87.5% | 29.9779 | 24.4822 |
| 4 | 87.5% | 32.2589 | 25.7295 |
| 8 | 87.5% | 34.6205 | 27.4244 |
| 2 | 75.0% | 35.6516 | 27.0022 |
| 4 | 75.0% | 44.0253 | 31.6236 |
| 8 | 75.0% | 57.4257 | 39.5341 |

The alpha sweep fixes operator allocation; it does not optimize a new allocation for each maximum group size. The following component study fixes alpha 2, OPT-125M seed 0 and 4,536 block tiles.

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

The no-LS mask exactly matches its compensated reference. Grouping comparisons share the 128-sequence allocation; smaller calibration sets rebuild the whole pipeline. This is not an equal-search-runtime or multi-seed grouping competition.

[Downstream report](./LMEVAL_REPORT.md) | [Alpha and encoding](./ALPHA_ABLATION_REPORT.md) | [Component details](./COMPONENT_ABLATIONS_REPORT.md)

## 6. Mixed prototype and novelty

HSP was read before this implementation. Generic mixed sparsity and the allocation solver are prior art. Expanded CC and mixed choices must be compared under the same candidate set; the primary staged CC recipe has a different candidate restriction.

| Budget | Mode | WT PPL | C4 PPL | Graph blocks | CC blocks |
|---:|---|---:|---:|---:|---:|
| 87.5% | graph | 29.8013 | 24.3980 | 12 | 0 |
| 87.5% | cc | 30.0331 | 24.3092 | 0 | 12 |
| 87.5% | hybrid | 29.7118 | 24.1755 | 1 | 11 |
| 85.0% | graph | 31.4955 | 25.0147 | 12 | 0 |
| 85.0% | cc | 30.9251 | 24.6804 | 0 | 12 |
| 85.0% | hybrid | 30.4977 | 24.5464 | 1 | 11 |
| 75.0% | graph | 39.6863 | 29.4217 | 12 | 0 |
| 75.0% | cc | 36.0926 | 27.0963 | 0 | 12 |
| 75.0% | hybrid | 34.8780 | 26.8520 | 3 | 9 |

The mixed prototype optimizes tile work. It is not a validated routing-aware allocator. Any quality improvement here is conditional on one development seed and does not establish method novelty or a hardware advantage.

[Hybrid controls](./HYBRID_REPORT.md) | [HSP overlap decision](./literature/phase4_hsp_decision.md) | [Primary-source boundaries](./literature/phase4_novelty_boundaries.md)

## 7. What is finished and what remains

| Requested item | Evidence / boundary |
|---|---|
| Hardware area/timing | Real frontend, single-PE and integrated broadcast tool flows completed; full chip/input schedule absent |
| Fair channel baseline | Own-method sensitivity, shared allocation rule and LS; graph-consistent FFN narrowing |
| Same-quality cost | Discrete all-seed/both-dataset frontiers, fresh primary check and conditional hardware bounds |
| Second model | OPT-350M initial and three-seed extension; 75% initial gate fails |
| Downstream tasks | Fifteen complete zero-shot task evaluations on five OPT-125M pipelines |
| Curves and statistics | Thirteen OPT-125M budgets, three development seeds, conditional paired intervals; fresh seeds only for frozen primary choices |
| Alpha and ablations | Declared matrices complete, one development seed for alpha/grouping/calibration/hybrid |
| SliceGPT | Prior official-code common-data results include transformations/head; recommended full paper protocol not reproduced |
| Hybrid contribution | Prototype and matching pure controls complete; real routing costs and novelty remain unresolved |
| INT8, LoRA, FPGA/cycle simulation | Not performed in this campaign |

The appropriate current deliverable is a workshop-oriented research draft and a discussion of the measured boundary. A stronger paper needs evidence that the proposed input schedule fits any positive cost allowance, plus broader model-family validation. Do not rent compute merely to seek a positive result.

The largest GPU allocation recorded among these PPL evaluations is 1962.2 MiB. This is allocated tensor memory in the recorded evaluations, not total device usage or a bound on every preprocessing step. The complete campaign ran on the local 6 GB GPU. Future larger-model rental should specify a model, memory/runtime estimate and cost cap first.

[Research position and next gates](../ProposalC_Phase4_Evidence_and_Paper_Plan.md) | [Working manuscript](../ProposalC_Paper_Draft.md) | [Reproduction entry points](./README.md)

No professor message, paid GPU rental or Canvas submission was performed.

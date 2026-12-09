# One-shot CC for Transformers: reopened mechanism experiments

Date: 2026-11-11 local time. These are new development experiments, not a revision of the completed independent main study.

## Current decision

Whole-model development usefulness gate passed: **False**. The fixed-row exception restriction failed. Overlapping four-input candidate chains passed the local screen and received the prespecified full-model follow-up. No novel-method claim, equal-area advantage, independent confirmation or paper main result has been established.

The current nested grouping must not be promoted as a main method: fixed contiguous 3:4 wins on OPT-350M WikiText validation. Both three-of-four variants improve over the old partial-pair CC. Retain them as stronger controls; the tested new grouping has not shown a consistent advantage over that established-format baseline.

## What changed

Original partial pair CC permits deletion from selected pairs while other inputs remain singletons. The new diagnostic groups one original pair with two original singletons and permits deleting any one of the four inputs in each output row. Three overlapping candidate lanes, (a,b), (b,c), (c,d), execute that support with maximum fan-in two. This is the established 3-of-4 retained format under a RIA-derived permutation, not a new generic sparsity format. All full-model compressed weights are constructed from calibration statistics with two LS fits and zero gradient updates.

For the full models, only FC2 is compressed, uniformly across every decoder block. 75% retained FC2 columns removes 8.333% of decoder static-linear MACs; it does not remove 25% of whole-model work. The reference evaluates sparse weights using dense GEMMs, not an accelerated GPU kernel.

## Full-model results

One calibration pipeline, existing development data. PPL is lower-is-better. WikiText-2 uses VALIDATION (122 full 2048-token windows); C4 uses the old 64-document project development sample, not official validation or fresh confirmation.

| Model | Dataset | Dense | Original pair CC | Nested chain | Fixed contiguous 3:4 | Chain vs original PPL |
|---|---|---:|---:|---:|---:|---:|
| opt-125m | wikitext_validation | 28.802830 | 28.744112 | 28.332533 | 28.441179 | -1.432% |
| opt-125m | c4_development | 23.269589 | 23.854075 | 23.398037 | 23.432678 | -1.912% |
| opt-350m | wikitext_validation | 22.788248 | 23.593969 | 22.887522 | 22.775218 | -2.994% |
| opt-350m | c4_development | 19.651758 | 20.561048 | 19.836007 | 19.856434 | -3.526% |

Declared gate: lower PPL than both original CC and fixed contiguous 3:4, and within +10% of dense, on both datasets in both models. All outcomes are retained; the gate was frozen before these PPL evaluations.

| Model | Dataset | Chain / dense | Chain / contiguous | Gate |
|---|---|---:|---:|---|
| opt-125m | wikitext_validation | 0.983672 | 0.996180 | Pass |
| opt-125m | c4_development | 1.005520 | 0.998522 | Pass |
| opt-350m | wikitext_validation | 1.004356 | 1.004931 | Fail |
| opt-350m | c4_development | 1.009376 | 0.998971 | Pass |

![Full-model development perplexity](validation/novelty_reopen/full_model_ppl.png)

## Earlier local gates

| Model | FC2 block | Exception candidate / independent NMSE | Shared-gap recovery | Chain / original two-fit CC NMSE |
|---|---:|---:|---:|---:|
| opt-125m | 0 | 1.664959 | 36.98% | 0.355066 |
| opt-125m | 5 | 1.600823 | 34.57% | 0.399050 |
| opt-125m | 11 | 1.597982 | 34.00% | 0.356083 |
| opt-350m | 0 | 1.706557 | 38.43% | 0.363112 |
| opt-350m | 11 | 1.651691 | 34.50% | 0.354565 |
| opt-350m | 23 | 1.558314 | 38.29% | 0.343166 |

The two local experiments use different retained-column budgets: 62.5% for exceptions and 75% for chains. Do not directly rank their absolute NMSE as if they used the same budget. Exceptions were allowed in two of eight rows; all six probes failed both the gap-recovery and 1.25x NMSE limits. The chain geometric-mean NMSE ratios were opt-125m: 0.369512, opt-350m: 0.353520.

## Novelty and hardware boundary

- VENOM already studies vector-level candidate sets and row-level choices. Tile-wise hybrid sparsity already includes exceptions. Thanos already protects important rows.
- Hubara et al., NeurIPS 2021, Supplement A.5 already explains the selector fan-in bound. The chain identity cannot be claimed as new.
- Three chain lanes can make active selections versus one paired lane plus two singletons in the original four-input comparison. Deletion metadata is two bits per row/block versus one original pair choice. Four unique inputs feed six lane endpoints, requiring actual reuse/fanout support. These logical counts do not measure whole-circuit area, nor imply three times the provisioned mux area when the platform already has muxes in every PE.
- Fixed contiguous 3:4 is one control. Same-format RIA/Pool--Yu permutation and strong coupled head/FFN controls are still needed. An improvement over the old pair implementation alone is not a novel pruning method or a matched-cost win.

The research target worth evaluating next is calibration-driven candidate-graph construction under measured input-delivery and metadata budgets. The current nested chain is a useful special-case probe, not yet a demonstrated general method. A defensible story would require showing that graph flexibility buys enough quality to compensate its actual cost at equal final model quality.

## Resources, verification and next gates

All experiments used the local RTX 3060 Laptop 6 GB. No GPU rental, recovery training or external submission occurred. Maximum recorded allocated GPU memory across all three studies: 1900.7 MiB. Physical circuit work is the immediate missing resource for a hardware-profitability claim.

Completed: 30 exception candidate evaluations, 24 chain candidate evaluations (78 local LS solves in total), eight full models and 16 full PPL evaluations. Seven targeted unit tests cover independent analytical solves, support constraints, greedy endpoints, exhaustive route cases and refit rollback. Eighteen real-layer packed-reference cases passed. Stored full-model NLL reproduces reported PPL. Frozen source/assets and endpoint hashes were checked; the old independent main-analysis hash is unchanged.

Before a paper main result: stronger same-format permutation controls; executable input layout and measured area/timing; quality-matched coupled structural controls; multiple calibration seeds and another architecture; then a new frozen confirmation dataset and downstream tasks. Do not reuse these development results as that confirmation.

## Reproduction and evidence

- [Row exception protocol](validation/novelty_reopen/PROTOCOL.md), [launch](validation/novelty_reopen/row_exception_launch.json), [raw result](validation/novelty_reopen/row_exception_result.json).
- [Chain local protocol](validation/novelty_reopen/CHAIN_PROTOCOL.md), [launch](validation/novelty_reopen/chain_launch.json), [raw result](validation/novelty_reopen/chain_result.json).
- [Whole-model protocol](validation/novelty_reopen/CHAIN_MODEL_PROTOCOL.md), [launch](validation/novelty_reopen/chain_models_launch.json), [raw result](validation/novelty_reopen/chain_models_result.json).
- [Resolved primary-source checks](validation/novelty_reopen/PRIOR_ART_UPDATE.md).
- [Concrete candidate-graph method hypothesis and next gates](validation/novelty_reopen/CANDIDATE_GRAPH_PLAN.md).
- [Row selection implementation](ccpack/row_exception.py), [chain implementation](ccpack/chain_cc.py).

Each runner takes `freeze` then `run` and intentionally refuses to overwrite existing launches/results. Restoring excluded model/calibration caches is necessary for fresh execution; all input identities are in the launches. The summary command audits existing results and redraws their figure without evaluating or selecting new models.

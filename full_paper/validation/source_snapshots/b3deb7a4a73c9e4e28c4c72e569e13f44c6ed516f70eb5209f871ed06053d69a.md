# Follow-up: physical FFN compaction and robustness of mixed choices

This adaptive development campaign follows the completed Phase 4 results. It is declared before its new outcomes. Earlier ledgers, choices, confirmation data and delivered slides remain frozen. No positive outcome is required for an experiment to be reported.

## Questions and fixed scope

1. Does the seed-0 mixed-candidate quality improvement over both pure restrictions persist for calibration seeds 1 and 2? Use the existing HSP-credited candidate generator, solver and sensitivities, with no algorithm retuning. Evaluate OPT-125M at nominal 87.5%, 85% and 75%. All three methods have the identical integer tile target and their own sensitivities. Exact historical graph and seed-0 results are references, not new replicates.
2. Does removing FC1 producers that are never selected by the packed FC2 mask reduce physically dimensioned work while preserving finite-precision quality? Apply the same deterministic pass to all 18 expanded-CC/mixed configurations (three seeds, three budgets, two methods). Physically slice FC1 rows/bias and FC2 columns. Reindex every input group and selector. Do not remove merely small activations or weights. This is established dead-feature elimination, not a standalone novelty claim.
3. Does the apparent OPT-350M cost margin survive a stronger mild-compression graph baseline? Add graph+LS at 91%, 92.5% and 95%, for seeds 0, 1 and 2. The existing 90%, 87.5%, 85% points and dense fallback are explicit references. Since the 90% CC point already passes the +10% gate, these milder graph points can challenge that cost frontier without evaluating dominated milder CC settings. They do not establish the continuous optimum.
4. Apply the physical compaction pass to OPT-350M CC at 90%, seeds 0, 1 and 2. Use the existing masks, anchored dual LS and calibration; no new compression tuning.

## Data, numerics and acceptance checks

Reuse the pinned checkpoints, calibration moments, group caches, WT validation and 64 development C4 documents. These are adaptive development results, not independent confirmation. Do not consult the 128 Phase 4 confirmation documents or seeds 3/4 to tune this follow-up. Primary quality gates require every listed calibration seed to be within +5% or +10% of dense on both datasets. Report all seeds, both datasets, failures and the complete declared grids.

A legal compaction preserves all selected entries and packed values exactly, maps selectors to the same original inputs, and partitions precisely the surviving input dimensions. Check independent packed execution against the compact dense map, and full versus compact FFNs on deterministic probes. Require FP32 relative L2 error <= 1e-5 and FP16 relative L2 error <= 0.002 on these probes; record absolute errors. Also compare model logits on one calibration sequence (relative L2 <= 0.002), and require each full PPL ratio (compact/original) to lie in [exp(-0.001), exp(0.001)]. A violation is a failed numerical-equivalence gate and must be investigated rather than silently loosened. Algebraic equivalence does not imply bitwise CUDA equivalence.

Synthetic tests must cover a removed pair member, retained pairs, singleton groups, no removable producers, malformed support and selector remapping. For real compressed layers, regenerate masks from pristine weights, check their hashes against the evaluated compression records, and count work from the resulting actual graph dimensions plus the packed group counts. Apply the same conservative dead-producer criterion to graph controls: a selected channel has allowed entries and is therefore not eliminated by this pass.

## Analysis and costs

Report paired C4 document PPL-ratio intervals (10,000 resamples), conditional on the fixed calibration pipelines. Across-seed averages and ranges are descriptive; three seeds do not justify a future-seed guarantee. Compare mixed against both pure restrictions, and compact against its own unmodified parent. No quality-superiority claim follows merely from a lower allocator proxy.

Count 128-square linear tiles including FC1 producer work and the unchanged language head (plus OPT-350M embedding projections). Recompute actual per-seed costs; do not extrapolate the old seed-0 96-tile estimate. At an all-seed quality gate, conservatively use the maximum per-seed cost of a chosen pipeline. Compare same quality before and after global alpha-2 macro area ratio 1.04335206251; selector area is not refunded on graph-selected layers. Report the allowable additional input-delivery cost. This is a screening calculation, not measured full-array speed, power or GPU speedup. Input scheduling, memory and non-linear operations remain explicit limitations.

The new deliverable will state which result is positive, what failed, and which remaining test could overturn the story. No manuscript, prior report or slide will be retroactively rewritten to hide a changed conclusion.

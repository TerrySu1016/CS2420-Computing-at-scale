# Cheap CC selection: completed follow-up

Finalist: **Batch from OBS** (`obs_parallel`). Seven full-model development alternatives, three follow-up builds, twelve fresh endpoint evaluations and two OPT-350M transfer runs completed. No gradient recovery was used. All methods are reported below.

## Development screen (OPT-125M, seed 0, 75% tile budget)

| Method | WT validation PPL | Development C4 PPL | Compression seconds |
|---|---:|---:|---:|
| Score + LS | 35.65284 | 27.00228 | 35.16 |
| Batch from score | 35.18824 | 26.69359 | 72.55 |
| OBS score + LS | 34.65748 | 26.31704 | 39.76 |
| Pair add/sub basis | 35.19832 | 26.89760 | 38.75 |
| Group SparseGPT + LS | 34.47598 | 26.33830 | 121.61 |
| OBS group placement | 35.24433 | 26.53490 | 37.14 |
| Batch from OBS | 34.31876 | 26.16196 | 71.86 |

The first five alternatives were frozen together. After observing the inexpensive OBS score's development advantage, two combinations were declared in a separate development extension: OBS-based pair/singleton placement and OBS-initialized batch exchange. No new-document result was used for either design or finalist selection. The same selection rule was applied across all seven alternatives: improve both datasets, use at most three times baseline compression-stage time, and minimize mean log-PPL.

## Fresh-document confirmation

| Budget | Score + LS | Expensive search | Finalist | Finalist / score ratio (97.5% CI) |
|---|---:|---:|---:|---|
| 87.5% | 24.90985 | 24.80252 | 24.54716 | 0.985440 [0.981708, 0.988532] |
| 75.0% | 27.56482 | 27.19430 | 26.70884 | 0.968947 [0.963982, 0.973316] |

Table PPLs are geometric means over the two fixed calibration pipelines. Intervals resample paired documents after averaging NLL differences over those pipelines; 20,000 bootstrap draws, seed 242083. Two budgets use two-sided 97.5% intervals for a Bonferroni family-wise 95% target. This does not estimate a population distribution of calibration seeds.

- 87.5%: seed PPL ratios [0.9868768908634807, 0.984004682949422]; positive criterion **True**. Retained expensive-search NLL gain 339.7%; compression multiplier vs baseline 1.89x; practical target **True**.
- 75.0%: seed PPL ratios [0.9685878487865006, 0.9693054714994013]; positive criterion **True**. Retained expensive-search NLL gain 233.1%; compression multiplier vs baseline 2.04x; practical target **True**.

The new 64 documents exclude 3523 known project document IDs and exact text hashes, including the previous LS-selection confirmation set. This is not a semantic-near-duplicate or pretraining-contamination audit.

## OPT-350M transfer (one fixed seed, exploratory)

At a 90% decoder tile budget, fresh C4 PPL changes from 21.11880 to 20.88274: ratio 0.988822, exploratory paired 95% interval [0.987125, 0.990428]. Compression-stage times are 67.29 and 130.26 seconds. Both use 16576 decoder linear tiles and 18212 including unchanged linear layers. This is one pipeline, a different budget and a different OPT architecture; it does not establish a scaling law.

![Quality and preprocessing cost](figures/cheap_selection/comparison.png)

## What changed and what did not

Inverse-diagonal OBS saliency estimates how hard a weight is to remove after the other inputs compensate: `w_j^2 / [(H + lambda I)^-1]_jj`. Its single-deletion interpretation is exact for the anchored quadratic; applying independent scores to many simultaneous deletions is a proxy. The finalist first fits the OBS-selected support with LS, then uses the compensated residual to propose all favorable pair exchanges simultaneously. It performs a second full-row LS fit and reverts any row whose anchored objective is worse. There are two support fits, rather than dozens of serial exact support exchanges per row. Neither the proposal nor the resulting support is a global optimum.

The conditional-group candidate also spends the existing pair budget on different RIA pairs. That is a matched-resource comparison, not a fixed-group survivor-only ablation. The OBS and batch candidates retain the original basis; all original-basis alternatives use the same layer counts, weight slots and declared selector/map/flag storage. Physical placement, routing, switching power and inference latency were not rerun. The pair add/sub candidate explicitly executes its activation transform and has additional operation/flag costs.

Times begin from cached calibration moments and RIA pairs. They exclude the original common calibration/group preparation and are single-run stage timings, not repeated latency benchmarks. The previous expensive-search timings are historical measurements on the same local GPU. The reference evaluations emulate sparse arithmetic with dense matrix operations and do not measure inference acceleration.

This result is useful algorithm selection and preprocessing progress. **It does not establish a new pruning algorithm.** OBS, SparseGPT, CBS, hard-thresholding/refitting, and structured OBS are prior art; transform-before-pruning also has direct prior art. No matched-quality channel-pruning superiority, +10% dense quality gate, downstream-task improvement or publication readiness follows from this experiment alone.

In fact, the 75% finalist's development WikiText PPL is 34.31876, versus the previously measured dense reference 28.802830: approximately 19.15% worse. Thus the +10% gate still **fails on WikiText**, even though the new method improves over both CC baselines. See the [prior dense reference](COMPACTION_FOLLOWUP_REPORT.md). The useful decision is to retain the cheaper OBS-initialized batch method as an improved CC baseline; the expensive exact search and new input-basis proposal are not the recommended default from this screen.

## Validation and reproducibility

Five targeted tests passed: independent rectangular-LS monotonicity/feasibility for batch proposals; orthogonal-transform and explicit-forward equivalence; the pinned SparseGPT contiguous 1:2 special-case match plus mixed-group feasibility; the diagonal-covariance conditional-group oracle; and an independent rectangular-LS check that inverse-diagonal saliency equals the exact single-deletion anchored cost. All completed sources, data and endpoints are hashed, all per-document NLLs reproduce recorded PPL, and declared counts match.

[Original screen protocol](CHEAP_SELECTION_PROTOCOL.md) | [Adaptive development extension](CONDITIONAL_PACKING_EXTENSION.md) | [Frozen finalist](cheap_finalist_launch.json) | [Statistics and audit](results/cheap_selection_summary.json) | [Novelty audit](literature/cheap_selection_novelty.md) | [Screen records](results/cheap_screen.jsonl) | [Extension records](results/conditional_extension.jsonl) | [Fresh results](results/cheap_confirmation.jsonl) | [Transfer results](results/cheap_transfer.jsonl)

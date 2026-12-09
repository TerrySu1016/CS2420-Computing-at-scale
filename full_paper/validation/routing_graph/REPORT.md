# Collision coding: stronger effects, novelty still unproven

This report separates a promising representation change from an unproven algorithmic contribution. All results are development evidence. No recovery training or gradient updates were used. All new runs used the local RTX 3060 Laptop GPU; no cloud GPU was started for this study.

Ordinary CC selects one input when two weights collide. The tested extension also permits a single coefficient to multiply the sum or difference of two inputs. Thus two effective weights may be tied to the same or opposite coefficient. It changes the representable weight set; it is not merely a different LS solver or 50% effective sparsity.

For each contiguous eight-input macro, the implementation searches all 105 perfect pairings. Each pair is scored using an isolated Hessian-weighted equality-constraint cost and permits `a*x_i`, `a*x_j`, `a*(x_i+x_j)`, or `a*(x_i-x_j)` independently per output row. A single global constrained LS solve then fits coefficients with the chosen directions fixed. The sum of isolated costs is a search proxy, not a globally optimal joint objective.

## Decisions

- Overlapping routing: promotion **False**. Roughly 10% lower layer error failed the predeclared 20% gate.
- Full four-code candidate: layer promotion **True**.
- Half of pairs enabled for sum/difference: quality gate **True**; same-format algorithm-effect gate **False**.
- FC2-only larger-model software eligibility: **True**.
- All-linear other-model software eligibility: **True**.
- A novel algorithm, matched-area advantage, and publication-quality result are **not established**.

## Six-layer screen

Three layers per model, seed-0 dense calibration moments, eight historical development documents. Values are geometric means of candidate/control NMSE; lower is better. Actual input sums/differences were rounded to FP16 before FP32 product accumulation.

| Model | Overlap / optimized 2:4 | Full code / stronger pruning control | Budgeted code / stronger pruning control | Joint / stronger same-format control |
|---|---:|---:|---:|---:|
| opt-125m | 0.8998 | 0.4161 | 0.7865 | 0.9596 |
| opt-350m | 0.9044 | 0.3804 | 0.7964 | 0.9577 |

The stronger pruning control is chosen per layer from optimized axis-only pair CC and exhaustive within-eight 2:4 partitions. The same-format controls use the identical two-rich-pair budget with staged pairing or fixed pairing. Most of the gain comes from the richer representation; the roughly 4% extra improvement from joint allocation did not pass the 5% algorithm-effect gate.

## Whole-model FC2-only pilot

All FC2 layers use half as many packed coefficients/MACs; other weights stay dense. PPL is measured on 16 windows per dataset. C4 is a historical, calibration-disjoint sample from the pinned training shard, not official C4 validation.

| Model | Dataset | Dense PPL | Optimized 2:4 + LS | Full coded + constrained LS | Coded / dense change |
|---|---|---:|---:|---:|---:|
| opt-125m | wikitext_validation | 25.378 | 25.787 | 24.894 | -1.91% |
| opt-125m | c4_historical_development | 24.989 | 26.099 | 25.308 | +1.28% |
| opt-350m | wikitext_validation | 20.061 | 21.417 | 20.330 | +1.34% |
| opt-350m | c4_historical_development | 21.380 | 22.911 | 21.778 | +1.86% |

Local reconstruction gains must not be presented as equal percentage improvements in PPL. The current comparison optimizes ordinary partitions only within eight inputs; global RIA/Pool-Yu and other compression baselines remain outstanding.

## All-block-linear OPT-125M stress test

All 72 block linear maps are compressed. Embeddings, the vocabulary head and attention matrix products are outside the compression scope. SparseGPT uses the pinned kernel with common dense-input moments; this is a protocol adaptation, not its complete recommended sequential pipeline. The mask-plus-LS control refits the original dense weights on SparseGPT-selected support.

| Method | WikiText validation PPL | Historical C4 PPL |
|---|---:|---:|
| dense | 25.378 | 24.989 |
| partition | 50.067 | 41.271 |
| sparsegpt_static | 59.077 | 46.808 |
| sparsegpt_mask_ls | 53.180 | 41.293 |
| sum_difference_four | 30.081 | 28.039 |

| Dataset | Strongest control | Absolute NLL gain | Excess-NLL reduction | Coded minus best NLL 95% interval | +10% PPL target |
|---|---|---:|---:|---|---|
| wikitext_validation | partition | 0.5095 | 75.0% | [-0.5462, -0.4782] | False |
| c4_historical_development | partition | 0.3866 | 77.0% | [-0.4274, -0.3493] | False |

Intervals resample the same 16 evaluation windows in pairs (10,000 draws, seed 421). They are descriptive development intervals, do not capture calibration-seed variation, and do not correct for adaptive research decisions.

## Hardware accounting

Per eight logical inputs, per output row unless stated otherwise:

| Representation | Coefficients / packed MACs | Candidate endpoints | Direct selector bits | 2:1 mux equivalents | Shared pre-adds per token |
|---|---:|---:|---:|---:|---:|
| Two ordinary 2:4 groups | 4 | 12 | 8 | 8 | 0 |
| Overlapping ring | 4 | 12 | 8 | 8 | 0 |
| Full four-code pairs | 4 | 16 | 8 | 12 | 8 |
| Two rich pairs, two ordinary pairs | 4 | 12 | 6 | 8 | 4 |

These are logical counts, not synthesized physical area or timing. Pre-adders, input permutations, fanout, mode storage, broadcast, and pipeline costs require a common measured circuit flow. The reference PyTorch module expands features and is intentionally not a speed benchmark. Dense INT8 and other codebook methods are relevant storage/area controls; half as many FP16 coefficients alone is not a general compression advantage over them.

## Novelty audit and remaining contribution

- [Overlapping-window sparsification (2023)](https://trea.com/information/sparsifying-vectors-for-neural-network-models-based-on-overlapping-windows/patentapplication/bf93a0a0-a6aa-42d3-a0ef-d6cc9ce1a246) already describes cyclic overlapping selection and multiplexers. Ring wiring alone is not our novelty.
- [VENOM (SC 2023)](https://spcl.inf.ethz.ch/Publications/.pdf/castro-sc23.pdf), section 3, combines shared input candidates with row-wise selection; candidate-set flexibility is prior art.
- [LUT-GEMM (ICLR 2024)](https://arxiv.org/html/2206.09557v4) uses precomputed input combinations for quantized arithmetic. Input-sum lookup is prior art.
- [HADVQ (2026)](https://arxiv.org/html/2611.22721v1), sections 2–3, separates magnitude and direction and uses structured directional coding. The mathematical shape/gain idea is prior art.
- [Scaled-codebook quantization (CVPR 2021)](https://faculty.ucmerced.edu/mcarreira-perpinan/papers/cvpr21.pdf) is additional codebook/scale optimization context, not an identical implementation.

The remaining candidate contribution would be a useful hardware-constrained collision-coding method for one-shot Transformer CC, supported by real cost measurements and strong matched-cost comparisons. At present the joint pairing/mode algorithm has not cleared its own effect-size gate. Do not rename LS, a fixed directional dictionary, or generic matching as a novel algorithm.

## Next decision

Use the software gates above to decide whether a bounded larger-model trial is justified. Before a paper claim, freeze one candidate; measure FP16 pre-add/mux hardware at common scope; compare official recommended pruning and relevant quantization methods; and confirm on new calibration seeds, reserved data, another model family and downstream tasks. A favorable larger model result cannot by itself establish algorithmic novelty.

## Reproduction and raw evidence

- [Completed artifact audit](artifact_audit.json): all 378 recorded checkpoint hashes verified; all 72 endpoints per stress-test method satisfy their encoded support or coefficient/direction constraints. This checks stored artifacts rather than repeating evaluation or measuring a circuit.
- Fifteen focused tests passed across incremental runs: routing (4), directional coding (5), budgeted coding (2), rounded coded forward (1), decision gates (2), and the SparseGPT support observer (1). The observer test checks bitwise weight agreement with the unmodified kernel and preserves selected zero-valued slots.
- [Routing protocol](PROTOCOL.md), [launch](launch.json), [raw results](result.json).
- [Four-code protocol](CODE_PROTOCOL.md), [launch](codes_launch.json), [raw results](codes_result.json).
- [Budget protocol](BUDGET_PROTOCOL.md), [launch](budget_launch.json), [raw results](budget_result.json).
- [FC2 whole-model protocol](WHOLE_MODEL_PROTOCOL.md), [launch](whole_launch.json), [completed continuation](whole_completed.json), [preserved failed attempt](whole_result.json).
- [All-linear protocol](ALL_LINEAR_PROTOCOL.md), [launch](all_linear_launch.json), [completed continuation](all_linear_completed.json), [mask audit correction](ALL_LINEAR_CONTINUATION.md), [preserved failed attempt](all_linear_result.json).
- Run each corresponding Python runner with `freeze`, then `run`, in the pinned validation environment. Existing outputs deliberately prevent accidental overwrites. Restore the source snapshots listed by each launch and the exact asset hashes when reproducing in a clean directory.
- Raw endpoints live at the paths recorded in the result files. New source snapshots were content-addressed before each experiment. Negative gates are retained.

![Development evidence](figures/evidence.png)

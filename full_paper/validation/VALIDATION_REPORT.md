# Proposal C — executed validation report

**Execution date:** 8 November 2026 (America/New_York).  
**Status:** local pilot completed: 34 successful model runs, 16 passing tests, eight certified small grouping oracles, 24 controlled synthetic conditions, and final ledger consistency checks. Paper-level mechanism and hardware claims remain unverified.  
**Evidence:** [derived tables](./RESULT_TABLES.md), [machine-readable summary](./results/summary.json), [reproduction instructions](./README.md).

**Later evidence:** this report preserves the first pilot. The [phase 2 report](./PHASE2_REPORT.md) adds operator-role allocation, three-seed frozen-recipe confirmation, physically sliced channel controls, fixed-support recovery measurements and a narrower CNN/ViT comparison.

## Overview

**No additional GPU rental or purchase is currently needed.** The local RTX 3060 Laptop 6 GB completed this validation; the recorded peak PyTorch allocation was 1,877.6 MiB. The global CPU environment was preserved, and no paid remote GPU was used. The original code and 31 historical records are unchanged.

- **G1 passed:** OPT-125M test PPL for dense / Wanda / SparseGPT is **27.6559 / 39.0026 / 36.9019**, close to the corresponding paper values. Wanda losing to magnitude pruning on the small character model is no longer grounds for declaring the pretrained-model implementation incorrect.
- **The current grouping method did not beat the key prior method.** On the same validation set, at half the columns with exact compensation, RIA/Wanda gives **77.9642**, our swap grouping **80.8619**, and fixed grouping **91.1192**; the original model gives **28.8028**. The gain over fixed grouping is insufficient to establish algorithmic novelty, and quality loss remains large.
- **Mild compression provides only fragile feasibility evidence.** At 87.5% retained columns, PPL increases are **9.91%, 10.82%, 8.38%** across three seeds; only 2/3 fall within the predefined 10% gate. The threshold was not relaxed to declare success.
- **Transformer superiority to CNNs cannot be assumed.** On the same public ImageNet-V2 subset and fixed two-column grouping protocol, ConvNeXt loses **13.24 pp** and DeiT **23.33 pp**. This is limited to two checkpoints and the current protocol; a cross-architecture mechanism for optimized grouping remains unverified.
- **Mathematics and synthetic data support a conditional explanation for recovery without retraining.** When retained inputs predict removed contributions, analytical compensation can reduce unseen-sample error; changing evaluation correlations can make compensation fail. This mechanism also applies to CNNs and is not yet a causal explanation for real Transformers.
- **Hardware benefits have not been established.** With actual OPT shapes, a 128-column array, and equal time per tile, 87.5% retained columns yields only about **1.043x** ideal tile-work benefit before routing overhead. These results do not support the original **1.2x** end-to-end target or establish a publication-ready conclusion.

All methods, failed quality gates, protocol differences, raw records, statistical scope, and commands are retained below and in the supporting files. This round completed local feasibility validation; larger models, real-model causal interventions, and hardware validation remain future work.

## 1. What was executed

This is an execution report for the first feasibility gates, not a claim that the full research program or a publishable paper is complete. The original 31 preliminary records are preserved. New results use pretrained checkpoints, pinned data, isolated dependencies, source hashes, append-only ledgers and separate calibration/evaluation data.

The execution includes:

1. Exact-budget partitioning and packed arithmetic checks, independent compensation checks, eight small certified grouping oracles, and transparent storage/input-delivery accounting.
2. Official OPT-125M dense/Wanda/SparseGPT/magnitude reproduction at 50% unstructured weight sparsity.
3. Same-harness development comparisons of fixed groups, a swap heuristic, RIA reallocation, compensated channel deletion, and SliceGPT; exact row-wise LS and light-compression follow-ups.
4. An exploratory matched-task ConvNeXt-B/DeiT-B comparison on a disjoint public ImageNet-V2 partition, with dense and three no-retraining pruning methods.

No pretraining, gradient recovery, paid GPU rental, cloud job, synthesis, FPGA run or custom accelerator performance benchmark was performed. GPU jobs ran sequentially. Compression wall times include their CPU work; they are not isolated GPU-kernel benchmarks.

## 2. Environment and provenance

The machine has an NVIDIA RTX 3060 Laptop GPU with 6,144 MiB VRAM, approximately 32 GB host RAM, and Windows. A separate validation environment uses Python 3.12, PyTorch 2.3.1+cu121, Transformers 4.42.3, NumPy 1.26.4, SciPy 1.13.1, Datasets 2.20.0, Accelerate 0.31.0, PyArrow 16.1.0, torchvision 0.18.1+cu121 and timm 0.9.16. TF32 is disabled. Language-model weights are FP16; calibration moments and compensation arithmetic are FP32. Vision evaluation is FP32. The global CPU-only PyTorch installation remains available.

| Asset | Pinned revision / evidence |
|---|---|
| OPT-125M | `27dcfa74d334bc871f3234de431e71c6eeba5dd6` |
| WikiText-2 | `b08601e04326c79dfdd32d625aee71d232d685c3` |
| C4 | `1588ec454efa1a09f29cd18ddd04fe05fc8653a2` |
| SparseGPT upstream | `147d2159dc4f3e9f73e47b32c04d7b3708f44436` |
| Wanda upstream | `8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6` |
| RIA upstream | `7bc55b06924659ea977f7804b773ce3ef0d55c2f` |
| SliceGPT upstream, 2024 snapshot | `6b12cdee6ad51791d7c776b3a046bc408b9e77e9` |
| Vision checkpoints and public images | [vision asset manifest](./vision_assets_manifest.json) |

[The main manifest](./assets_manifest.json) and [SliceGPT manifest](./slice_assets_manifest.json) contain file URLs, sizes and hashes. Official source files are preserved with their license files. The RIA adapter extracts the pinned reallocation body and replaces its hard-coded `cuda:7` with the actual device. Its resulting mask is checked against our independent packing rule. The SliceGPT snapshot is run in the common environment, rather than its exact original dependency versions; a function-preservation test covers the OPT adapter's fusion and full-dimensional rotation.

Setup exposed two non-model failures: an incompatible automatic PyArrow upgrade, fixed by pinning 16.1.0, and a public archive named `.tar.gz` that is actually a plain tar file, handled by format detection. Neither is counted as a quality experiment. The GPU-enabled environment is local and disposable; no existing model experiment was overwritten.

## 3. G0: correctness and exact small-instance checks

Sixteen tests cover 374 feasible integer budget/capacity cases, channel partition invariants, one-survivor-per-row/group constraints, exact integer packed execution, an independent scalar tiled executor, padding, empty slots, serialization and floating-point agreement. Packed arithmetic equals the corresponding **compressed** dense operator; it does not equal the original dense model after pruning.

Compensation is checked against an independent augmented-design least-squares solve, including differing supports between rows. The fixed-mask OBS implementation agrees bit-for-bit with the error-propagation body of pinned SparseGPT when given the same mask in a small CPU case. The full-dimensional SliceGPT adapter preserves tiny-OPT logits within FP32 tolerance. Vision tests check numerical class labels and disjoint reproducible splits.

The exact grouping oracle certifies all eight instances with 12/16 input columns, group capacities 2/4 and two seeds. The swap heuristic never exceeds the certified optimum; it sometimes reaches it and sometimes leaves a positive gap. This is a diagonal-score surrogate on small synthetic matrices. It establishes neither optimal grouping of an LLM nor an optimal perplexity result. See [oracle records](./results/oracle_and_bounds.json).

The initial planned 16/24-column oracle range was reduced to 12/16 for this executable pilot. This bounded result is explicitly smaller than the proposed paper-scale oracle study.

## 4. G1: official OPT-125M reproduction

Calibration uses 128 sequences of 2,048 tokens, sampled from the first C4 training shard with the official Python-random document/offset procedure and seed 0. Calibration token hash:

`7013d868a2a189b79d7a055d75ee1b9d31cea987db61a03dd83b26ac9b4ad8e8`.

Evaluation uses WikiText-2 **test**, concatenated with two newlines, 140 non-overlapping full windows of length 2,048, and 286,580 scored next-token positions. The final 925 tokens are excluded by the full-window convention. The wrapper logs both FP32 cross-entropy and the upstream FP16 cross-entropy convention. All 72 transformer-block linear weight matrices are pruned; embeddings, LM head, biases and normalization parameters are excluded.

G1 matches the published dense/Wanda/SparseGPT values closely, with the exact numbers in [the result tables](./RESULT_TABLES.md). The magnitude anchor comes from SparseGPT Table 1, while Wanda uses Appendix B Table 10. The different magnitude value in Wanda's appendix is not used as the same-protocol anchor. Matching the appropriate protocol matters more than forcing a desired method ranking.

This resolves the immediate concern raised by the toy model: under the reproduced OPT-125M protocol, activation-aware Wanda substantially outperforms the official magnitude baseline, and SparseGPT improves further. It does not imply Wanda must win under every architecture, sparsity allocation or dataset.

Raw evidence: [G1 ledger](./results/opt125m_g1.jsonl). Relevant sources: [SparseGPT](https://arxiv.org/abs/2301.00774), [Wanda](https://arxiv.org/abs/2306.11695).

## 5. G2: development quality, grouping and compensation

All custom configurations use the same pretrained OPT-125M, C4 calibration tokens and WikiText-2 **validation** split. Validation has 122 full windows and 249,734 scored positions; 1,193 tail tokens are excluded. Its dense perplexity differs from G1's test-set value. G2 was used for development decisions and is not an untouched final evaluation.

The initial [configuration](./g2_protocol.json) fixes one seed and a retained-column ratio of 0.5. The [adaptive follow-up](./g2_exact_followup.json) explicitly records why exact LS and a retained ratio of 0.875 were added after observing poor quality. Further declared checks give [RIA the same exact compensation](./ria_exact_followup.json) and test the light-compression recipe with [two additional pipeline seeds](./robustness_followup.json). No new configuration was selected on the G1 test values.

For a matrix with `n` input channels, the budget is `G = ceil(rho*n)`. Groups cover all input channels exactly once, and each output row retains one entry per group. At `rho=0.5` the groups are pairs. At `rho=0.875` they are a mixture of singleton and pair groups. The direct construction does not force a preliminary 50% sparsity mask, so it can test the high-retention regime that the old prototype missed. This pilot tests direct one-per-group selection, not a complete sweep of the old conflict-threshold/prepruning algorithm.

The swap heuristic starts from contiguous groups and attempts `4*n` capacity-preserving swaps, accepting increases in squared-Wanda retained energy. RIA uses its official full linear-assignment reallocation path. RIA/Wanda uses raw Wanda scores in its native grouping objective, whereas the swap search uses squared scores. Survivor rankings agree for fixed groups, but search objectives differ. This comparison is between implemented methods; it is not a pure search-algorithm intervention holding the objective fixed. The second RIA variant uses its relative-importance/activation score.

Our independent per-matrix, full-assignment configuration differs from the RIA deployment setting documented in [the audit](../ProposalC_Literature_and_Evidence_Audit.md). Its wall time characterizes this adaptation, not an optimized fused RIA system. The audit also identifies prior grouping/reconstruction work, so that combination alone is insufficient novelty.

For each block, all linear-layer input second moments are collected using the already compressed prefix. Later-block masks therefore can differ between compensation variants. Whole-model comparisons are pipeline comparisons, not a fixed-global-mask causal ablation.

### 5.1 Compensation objectives

Let `H = XX^T/T` be the **uncentered second moment** of calibration inputs. For original row `w` and retained support `K`, anchored ridge compensation minimizes

```text
E[(w^T x - v^T x)^2] + lambda * ||v_K - w_K||_2^2,
v_D = 0,  lambda = 0.01 * mean(diag(H)).

(H_KK + lambda I) v_K = H_K,: w + lambda w_K.
```

The channel-deletion baseline uses one common support and an exact shared factorization. The grouped exact-LS method solves each row's distinct system in batches of eight. Both are exact minimizers of this *regularized local objective* up to numerical error before FP16 rounding. Neither is the global language-model loss minimizer. The fixed-mask OBS method is a scalable sequential approximation; it is not renamed as exact LS.

Analytic compensation changes surviving weights but does not use gradient descent, labels, a training optimizer or recovery fine-tuning. The appropriate description is **calibration-based post-training compression without gradient retraining**, not data-free compression or unchanged weights.

### 5.2 Comparators and decisions

At 50% retained columns, matching compensation gives:

| Group/support method | Fixed-mask OBS PPL | Exact anchored LS PPL |
|---|---:|---:|
| Fixed contiguous pairs | 133.9188 | 91.1192 |
| Swap heuristic | 117.6469 | 80.8619 |
| RIA reallocation / Wanda score | 107.5342 | 77.9642 |
| RIA reallocation / RIA score | 119.3002 | Not run |
| Activation-ranked channel deletion | Not run | 810.5145 |

The dense validation PPL is **28.8028**; fixed pairs without compensation give **193.2987**. Grouping and compensation each matter in these pipeline comparisons. However, the closest implemented prior, RIA/Wanda, beats the swap heuristic under both matched compensation choices. This does not establish an improved grouping algorithm. The swap heuristic took 119.7 seconds with exact LS versus 467.1 seconds for the full-assignment RIA adaptation on this machine; this is an observed preprocessing trade-off, not a novel algorithm or a benchmark of optimized RIA deployment.

Even the best tested pair-group result, **77.9642**, is approximately **2.71×** dense perplexity and misses the pre-existing 10% quality tolerance by a wide margin. Same-split unstructured Wanda/SparseGPT give **40.8632 / 38.3663** at approximately 50% weight sparsity; the grouping constraint has a substantial quality cost at this aggressive budget on OPT-125M.

At 87.5% retained columns, seed-0 PPL is **34.3630** for fixed groups plus OBS, **31.6576** for swaps plus OBS, and **41.6075** for channel deletion plus exact LS. The selected swap point increases PPL by **9.91%**, narrowly inside the 10% threshold. Same-split unstructured Wanda/SparseGPT at 12.5% sparsity give **28.6816 / 29.1083**. These are quality references, not equal-format hardware points.

The unchanged light-budget recipe was then checked with two additional pipeline seeds:

| Seed | PPL | Increase vs dense | Within the 10% development threshold? |
|---:|---:|---:|---|
| 0 | 31.6576 | 9.9115% | Yes |
| 1 | 31.9196 | 10.8212% | No |
| 2 | 31.2162 | 8.3791% | Yes |

The range is **8.38%–10.82%** relative PPL increase, with **2/3** runs inside the threshold. This is evidence of a narrow, seed-sensitive development point, not stable satisfaction of the quality budget. The seeds change both calibration sampling and swap proposals; the source of variation is not isolated. We retain the threshold and all runs, and do not claim a confidence interval or untouched final-test result from this check.

![Grouped development results](./figures/opt125m_development.png)

The same-split official Wanda/SparseGPT evaluations are quality references at matched weight sparsity. They do not satisfy the same packed-group constraint and must not be plotted as equal hardware-cost points.

Only two uniform per-layer retained-column ratios are screened here. These results do not characterize an optimal global layer-budget allocation, a complete starting-density/group-capacity sweep, quantization, or larger modern models. A failure of the tested recipes is not a theorem that column combining cannot work anywhere.

SliceGPT uses its official OPT fusion/rotation/slicing path, 128 batch-one C4 calibration sequences, random final orientation and no recovery fine-tuning. This is a common-data baseline, not a reproduction of its original calibration protocol. The [additional control protocol](./slice_followup.json) was added after observing poor quality at width 384:

| Residual width | Role | PPL | Total parameters / original |
|---:|---|---:|---:|
| 768 | Rotation without slicing; real FP16 checkpoint control | 28.8054 | 1.4214 |
| 672 | Mild slicing | 35.4574 | 1.2729 |
| 384 | Half residual width | 361.7838 | 0.8476 |

The unsliced endpoint differs from dense PPL by about **0.0091%**, passing the declared 1% control tolerance. This rules out a gross full-rotation discrepancy as the explanation for the poor sliced values; it is not independent verification of every slicing operation or reproduction of the original paper's results.

The total parameter counts include independently stored embedding/head weights after rotation and added shortcut matrices. At width 672 this representation has **159,415,552** parameters versus **125,239,296** originally. Residual-width retention is therefore not total parameter retention, memory reduction or end-to-end latency. The ledger records every two-dimensional parameter shape before/after transformation. These sampled SliceGPT choices do not establish its best tuned frontier, and their cost cannot be equated to a packed-slot ratio.

Raw evidence: [G2 ledger](./results/opt125m_g2_dev.jsonl), [unstructured development ledger](./results/opt125m_unstructured_dev.jsonl), [SliceGPT ledger](./results/opt125m_slice_dev.jsonl). The practical screening tolerance from the plan remains a maximum **10% relative PPL increase**, rather than a threshold relaxed after seeing results.

## 6. G3 pilot: does the Transformer actually tolerate pruning better?

The public author-linked ImageNet-V2 MatchedFrequency dataset contains 10,000 images in 1,000 numerical class folders. A fixed seed selects two images per class for calibration and eight for evaluation: 2,000/8,000 images, with no path overlap and no exact file-content duplicates across splits. Class labels are parsed numerically; alphabetical folder ordering is not used as a label mapping.

The models are pretrained ConvNeXt-B and DeiT-B. Both receive bicubic resize to 256, center crop to 224 and ImageNet normalization. Pruning covers block linear layers and equivalent ungrouped 1×1 convolutions, excluding classifiers and other spatial/depthwise convolutions. The eligible parameter fraction is reported separately for each architecture. This is a comparison of shared operator families, not identical percentages of every model operation.

Each model has dense, per-output magnitude 50%, per-output Wanda 50%, and contiguous one-of-two CC runs. Every pruning run reloads the same dense weights. Activation second moments are collected once from the dense model; evaluation images are excluded. Class labels are used to form a balanced split, but not in the pruning objective or activation statistics. No run uses compensation or weight retraining. The per-output allocation is a shared experimental choice; Wanda's vision appendix reports different allocation behavior, so this is not a reproduction of that appendix or a claim of the strongest possible CNN/ViT pruning baseline.

The visual CC comparison uses fixed groups. Optimized grouping and compensation are not yet compared across these two vision architectures. Thus this pilot tests baseline no-retraining tolerance and the fixed-group constraint, not the complete optimized-CC architecture hypothesis.

| Model | Dense accuracy | Magnitude 50% | Wanda-style 50% | Fixed one-of-two |
|---|---:|---:|---:|---:|
| ConvNeXt-B | 73.9000% | 71.4375% | 71.5125% | 60.6625% |
| DeiT-B | 70.9250% | 64.0625% | 66.3000% | 47.6000% |

Eligible weights account for 94.541% of ConvNeXt's 88,591,464 parameters and 98.114% of DeiT's 86,567,656 parameters. The eligible module counts are 72 and 48, respectively. Equal sparsity of the selected operator families is therefore not exactly equal whole-model parameter reduction or equal MAC/latency reduction.

Relative to each model's own dense accuracy, fixed grouping loses **13.2375 pp** for ConvNeXt and **23.3250 pp** for DeiT. The paired difference in losses, DeiT minus ConvNeXt, is **10.0875 pp**, with conditional 95% interval **[8.9744, 11.2128] pp**. The corresponding differences are **4.4000 pp [3.5375, 5.2750]** for magnitude and **2.2375 pp [1.4875, 3.0125]** for Wanda-style pruning.

Thus DeiT loses more accuracy under all three tested rules. These observations do not support assuming superior Transformer tolerance in this setting. They also do not prove a universal CNN advantage: architecture, training recipe, coverage and calibration remain confounded, and optimized grouping was not tested here. All tested 50%-sparse vision methods miss the plan's strict one-percentage-point quality-loss tolerance.

![Matched-task exploratory accuracy drops](./figures/vision_accuracy_drop.png)

Uncertainty estimates preserve each image's paired dense/pruned and CNN/DeiT outcomes and resample eight images within every fixed class, for 2,000 replicates. Intervals condition on this calibration split and these checkpoints. They do not cover calibration-seed variability, training-recipe differences or all CNNs/Transformers. The dataset and split are not the standard ImageNet validation benchmark.

Raw evidence: [vision ledger](./results/vision_exploratory.jsonl), [split manifest](./vision_split_manifest.json), [protocol](./vision_protocol.json). Source: [ImageNet-V2 authors' repository](https://github.com/modestyachts/ImageNetV2). Original images retain their source licenses; this project does not relicense them under the repository's code license.

### 6.1 What would explain no-retraining tolerance?

For a fixed row support and unregularized LS, when the retained second-moment submatrix is invertible, the minimum reconstruction error is

```text
w_D^T (H_DD - H_DK H_KK^{-1} H_KD) w_D.
```

This gives a precise candidate explanation: deleting low-impact directions is cheap, and correlations allow retained inputs to reconstruct part of the deleted contribution. Calibration-based grouping can reduce within-group conflicts among important weights. The mechanism applies to a linear operator in either a CNN or Transformer; the architecture name alone does not establish the required conditional redundancy.

The tests also verify that the squared-Wanda proxy is unchanged by function-preserving diagonal rescaling, `X' = D X`, `W' = W D^-1`. Large activation amplitudes by themselves are therefore insufficient as a causal explanation. This statement concerns the proxy, not invariance of isotropically damped ridge under arbitrary changes of feature coordinates.

The algebra and a synthetic held-out reconstruction case are verified here. A further [controlled synthetic study](./results/synthetic_mechanism.json) holds weights, deletion support and random draws fixed while varying retained/deleted feature correlation across 0, 0.5, 0.9 and 0.99. It uses 256 calibration samples, 4,096 separate evaluation samples, three seeds, and matched versus sign-flipped evaluation correlations: 24 cases. Measured held-out error agrees with the analytic population prediction within the declared simulation tolerance. The fitted model's population error respects the analytic optimum lower bound.

With matched distributions, mean compensated NMSE falls from 0.5614 at correlation 0 to 0.01148 at correlation 0.99. With correlation sign flipped only during evaluation, the latter rises to 2.1482. This is an explicit sufficient-condition/failure-mode illustration for local reconstruction, not evidence that a real Transformer has those statistics or that all distribution shifts reverse feature correlations.

![Synthetic correlation and distribution-shift experiment](./figures/synthetic_mechanism.png)

Real-model held-out conditional-residual prediction, fixed-support interventions, multiple checkpoints and training-recipe controls are still required for a defensible mechanistic paper. Calibration NMSE, this synthetic construction, a single pair of vision models, or a pruning score plot cannot close that gap. The experiments are allowed to reject the premise that the Transformer is more robust in the tested setting.

## 7. G4/G5: hardware accounting and paper readiness

The packed executor verifies selector semantics. It is neither a cycle-accurate implementation of the original MX network nor a fast sparse GPU kernel. Pruned-model evaluation runs masked dense operations, so those timings cannot demonstrate an MX-array speedup.

For an illustrative 768×768 FP16 matrix with pair groups, the value-slot ratio is 0.5, but including a one-bit selector, one-bit valid flag and a ten-bit-per-input group map raises the unaligned payload ratio to approximately **0.5633**. All 768 distinct activation words can still be needed. At an assumed ingress width of 128 words/cycle, the input-delivery lower bound remains six cycles. These are arithmetic examples, not a measured layout or a complete schedule. Alignment, biases, scale factors, residual traffic, mux delay and area are excluded.

At retained ratio 0.875, an illustrative uniform one-bit-selector/one-bit-valid representation would already use about `0.875*18/16 + 768*10/(768*768*16) = 0.9852` of the original weight payload before alignment and group-size metadata. A more specialized format can omit singleton selectors or guaranteed-valid flags, but requires an explicit implementation. Modest quality loss at light compression would therefore not automatically establish a useful hardware benefit.

[Actual-shape tile accounting](./results/tile_accounting.json) makes this trade-off more concrete. Holding array height at 128 and assuming equal time per padded tile gives the following *conditional ideal work ratios*, before routing/clock/other-operator overhead:

| Retained columns | Array columns | Packed / dense tile count | Ideal tile-work speedup |
|---|---:|---:|---:|
| 50% | 128 | 2,592 / 5,184 | 2.000× |
| 87.5% | 32 | 18,144 / 20,736 | 1.143× |
| 87.5% | 64 | 9,360 / 10,368 | 1.108× |
| 87.5% | 128 | 4,968 / 5,184 | 1.043× |
| 87.5% | 256 | 2,520 / 2,592 | 1.029× |

With proportional unrounded slot work, retaining 87.5% already limits the ideal factor to 1.143×. Padding can further reduce it: many 768-input OPT matrices still occupy six 128-column tiles after shrinking to 672 packed columns. Under this model, the light-compression point cannot meet the plan's 1.2× end-to-end target even before overhead. This is not a universal bound on every possible microarchitecture; it is a reason to demand an explicit schedule and quality–cost operating point before an acceleration claim.

The original 2019 design forwards multiple inputs through modified MX cells and uses bit-serial arithmetic. A claim about today's FP16 Transformer must specify precision, input routing, scheduling, fanout and technology. The group count alone is insufficient.

The following remain outside the completed local validation: final hardware contract/RTL, schedule verification, matched-area clock/traffic measurements, a modern larger-model study, multiple seeds for every decisive comparison, untouched final evaluation and an independent reproduction. The light-budget seed check does not replace this broader evidence. No publication, firstness or end-to-end acceleration claim follows from this pilot.

## 8. Gate decisions and resources

| Gate | Evidence and decision |
|---|---|
| G0 — correctness/provenance | Passed locally: 16 tests, 374 budget cases, eight certified small oracles, packed-reference checks and pinned input/source integrity. Independent clean-environment reproduction remains future work. |
| G1 — official baseline reproduction | Passed for OPT-125M under the recorded protocol; dense/Wanda/SparseGPT anchors are closely matched. |
| G2 — novelty and useful feasibility | Not established. RIA beats the current swap heuristic with either matched compensation; the tested pair-group budgets have large quality loss, and the light point lacks stable quality margin or the target modeled speedup. |
| G3 — professor's mechanism question | Pilot completed, mechanism not proved. The tested DeiT loses more accuracy than ConvNeXt; synthetic reconstruction verifies a conditional explanation, but optimized cross-architecture grouping and real-model causal diagnostics remain open. |
| G4 — reproducible quality–cost conclusion | Not passed for a paper claim. Only one light recipe has three pipeline seeds; the development set was used for selection, and deployment costs are not matched. |
| G5 — hardware/paper readiness | Not passed: no validated MX schedule, RTL area/clock result, modern-model generalization or independent artifact reproduction. |

**No additional GPU is needed for this completed local pilot.** Model experiments use the existing 6 GB RTX 3060; the recorded OPT grouping runs peak at **1,877.6 MiB of PyTorch-allocated device memory**. This is an allocator metric, not total board memory including driver/display state. The global CPU environment is preserved, and no paid compute was used.

The final ledgers contain **4 G1 runs, 15 grouped/channel development runs, 4 same-split unstructured baselines, 3 SliceGPT runs including its control, and 8 vision runs**. All 34 completed without a runtime failure. The summed logged compression/calibration/evaluation phases total approximately **69.2 minutes** on this machine. This is phase wall time, not isolated GPU busy time, and excludes setup, downloads, model loading and file-hash preparation. Quality failures are reported as research outcomes rather than hidden as execution failures.

All recorded expectations were checked by the [final verifier](./verify_results.py): method/configuration coverage, 72-layer budgets, shared validation tokens, distinct calibration hashes across seeds, balanced and paired vision labels, per-image prediction/correctness consistency, finite outputs, and the SliceGPT full-dimensional endpoint. [The consistency record](./results/consistency.json) also freezes the final source hashes; earlier wrapper hashes differ where logging and CLI controls were added during development.

The next resource decision should follow a revised scientific target. A stable 24–48 GB GPU can support larger-model pilots and reduce engineering friction, but a device-hour request must be based on a measured selected workload. Exact per-row compensation scales much worse than shared-support LS and needs its own timing/memory budget. No 70B run or multi-GPU training is justified by this initial task.

The unresolved professor discussion can now use concrete evidence: whether a routing-constrained, quality-aware operating region is the target; which MX design and numerical precision are inherited; and whether a negative or mixed CNN/Transformer result changes the desired claim. These are technical inputs to hardware validation, not substitutes for running the available software experiments.

## 9. Reproduction and evidence navigation

Run commands are in [the validation README](./README.md). [Requirements](../requirements-validation.txt) pin the local stack. [The summarizer](./summarize_results.py) derives tables, conditional intervals and figures from the raw ledgers. Failed model attempts, if any, remain in the ledgers; setup failures remain in logs. [The integrity record](./results/integrity.json) verifies historical inputs and pinned sources.

Vector figures for reuse: [OPT development PDF](./figures/opt125m_development.pdf), [vision comparison PDF](./figures/vision_accuracy_drop.pdf), and [synthetic mechanism PDF](./figures/synthetic_mechanism.pdf). Their exploratory scope and conditioning should remain attached when used in a report or presentation.

The earlier [research plan](../ProposalC_Research_Plan.md) and [literature audit](../ProposalC_Literature_and_Evidence_Audit.md) provide the broader protocol and novelty map. This report updates their execution status; it does not convert unverified literature details into verified claims.

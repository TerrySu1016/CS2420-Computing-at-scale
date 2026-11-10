# Proposal C: Literature and Evidence Audit

**Audit date:** 2026-11-08.  
**Hardware-allocation extension:** [primary-source notes from 9 November 2026](./validation/literature/phase3_hardware_prior_notes.md), covering HSP, PATCH, SASP and tile-wise sparsity. These extend the novelty review without changing earlier verification levels.  
**Execution plan:** [ProposalC_Research_Plan.md](./ProposalC_Research_Plan.md).  
**Subsequent experiments:** [executed validation report](./validation/VALIDATION_REPORT.md), with pinned official source, raw ledgers and measured local GPU costs.  
**Scope:** primary-source checks, source-code inspection, recalculation of existing records and one synthetic algorithm check. This is not a reproduction of the original model experiment, a completed systematic review, or evidence of an implemented accelerator.

## 0. Summary

1. **Do not treat Transformer superiority or mandatory CNN retraining as established facts.** The Wanda appendix already reports pruning without retraining on ConvNeXt and DeiT; using retraining in 2019 does not establish that retraining is necessary.
2. **Pool & Yu is not the only close algorithmic baseline.** RIA already uses activation-related scoring and gradient-free channel reallocation; PermLLM learns N:M permutations for LLMs. Each proposed contribution needs a separate novelty check.
3. **The original paper answers the hardware input question.** The 2019 design uses MX cells that select and forward multiple inputs, with bit-serial arithmetic. This is not an ordinary array with free input bandwidth. Confirm with the professor which design and constraints this project should inherit.
4. **The 31 records require further corrections.** Utilization on the CC Pareto frontier is 50.15%-86.60%; the range over all CC configurations is 30.69%-99.16%. The 3.95 versus 4.10 comparison does not isolate grouping.
5. **Revise the execution plan.** Column count is not monotone in gamma, so bisection has no guarantee. Distinguish the two damping objectives in the compensation formulas. The original scripts and data are not yet sufficient for reproduction from scratch.

## 1. Verification levels

- **Text checked:** the relevant primary-paper sections were read. This does not mean every statement in the paper was independently reproduced or the accessed version is the final proceedings version.
- **Code checked:** an official repository/readme or specific implementation was inspected. Code behavior is evidence about that implementation, not a substitute for every claim in the paper.
- **Abstract checked:** title/abstract and publication metadata were inspected; detailed method, baselines and quantitative claims remain to be checked.
- **Search lead / pending:** do not cite as established support until the exact source is retrieved and read.

The original dossier's checkmarks are not inherited as verification. Searches were bounded to material accessible on this date; an unsuccessful keyword search does not establish firstness.

## 2. Primary sources and their consequences

### L1. Original column combining

**H. T. Kung, Bradley McDanel, Sai Qian Zhang. _Packing Sparse Convolutional Neural Networks for Efficient Systolic Array Implementations: Column Combining Under Joint Optimization._ ASPLOS 2019.**

- [Paper record](https://arxiv.org/abs/1811.04770); [accessed primary text, v1](https://arxiv.org/pdf/1811.04770v1).
- **Status:** relevant algorithm, architecture and evaluation sections checked. The accessed PDF identifies itself as a preliminary version for ASPLOS 2019; reconcile final proceedings details before final bibliography/quotation. Architecture page 6 was also rendered and visually inspected.
- The method alternates pruning, combining and retraining. Its conflict criterion counts group conflicts relative to matrix rows; this differs from the prototype's incoming-column-relative criterion.
- Section 4.2 and Figures 7–11 describe MX cells selecting from multiple input streams and forwarding streams along the array. With eight streams, bit-serial input delivery is eight bits per cycle; representing all eight 8-bit streams in parallel would require 64 input bits per cycle. Bit-serial throughput and interleaving must be accounted for.
- The evaluated CNN designs include shift plus pointwise replacements for spatial convolution, and substantial retraining. The historical result is not a clean test of ordinary pretrained CNNs versus pretrained LLMs.
- Cross-layer row/channel reordering is part of the execution design. General Transformer branches, residual joins and multiple consumers impose additional permutation constraints.

**Use in our paper:** credit the packing constraint and MX execution mechanism; test what changes for post-training compression, Transformer graphs and different arithmetic. Do not claim to invent the multiplexer or infer that CNNs cannot work without retraining.

### L2. SparseGPT

**Elias Frantar, Dan Alistarh. _SparseGPT: Massive Language Models Can Be Accurately Pruned in One-Shot._ ICML 2023.**

- [Paper](https://arxiv.org/abs/2301.00774); [accessed v3](https://arxiv.org/pdf/2301.00774v3); [official implementation](https://github.com/IST-DASLab/sparsegpt).
- **Status:** relevant method, calibration, evaluation, Table 1 and appendix material checked.
- Uses calibration-based second-order reconstruction with updates to surviving weights; it is not data-free and not “no weight changes.” Its scalable procedure is not an independent exact least-squares solve for every possible output support.
- The paper uses 128 sequences of 2,048 tokens sampled from C4 training data for its stated main calibration protocol. Damping and processing order are part of reproduction.
- Table 1, OPT-125M, 50% unstructured sparsity: dense WikiText-2 perplexity 27.66; magnitude 193; AdaPrune 58.66; SparseGPT 36.85. OPT-1.3B dense 14.62 and SparseGPT 17.46 illustrate that size matters in the reported setting.
- Easier pruning in larger models is an empirical observation, not a proof that Transformer architecture alone causes robustness.

**Use:** official baseline and a practical compensation reference. Reproduce its own protocol before harmonizing comparisons.

### L3. Wanda, including the vision appendix

**Mingjie Sun, Zhuang Liu, Anna Bair, J. Zico Kolter. _A Simple and Effective Pruning Approach for Large Language Models._ ICLR 2024.**

- [Paper](https://arxiv.org/abs/2306.11695); [accessed v3](https://arxiv.org/pdf/2306.11695v3); [official implementation](https://github.com/locuslab/wanda).
- **Status:** relevant main text and Appendices A/B checked.
- Uses `|w| × input-channel L2 norm`, commonly with comparisons within an output row. No weight reconstruction update is needed for its basic pruning rule.
- Appendix A studies **ConvNeXt-B and DeiT-B** on ImageNet, pruning linear layers or equivalent 1×1 convolutions, using 4,096 training images for calibration without retraining. The dense accuracies reported are 83.8% and 81.8%. This directly rules out using “CNNs necessarily need retraining” as our premise.
- Vision allocation behavior differs from the LLM observations: layerwise allocation is slightly better than per-output allocation for the examined image classifiers, and Wanda helps at high sparsity. Do not assume the same allocation is best across architectures.
- Appendix B Table 10, OPT-125M at 50% unstructured sparsity: dense 27.66, Wanda 38.96, SparseGPT 37.07; the magnitude row is approximately 7,000. This is not the magnitude baseline of SparseGPT Table 1. Matching sparsity allocation and evaluation matters.

**Use:** scoring reference, reproduction anchor and direct motivation for the matched-task ConvNeXt/DeiT study. Do not use “Wanda must beat magnitude” as an implementation acceptance test.

### L4. Channel permutations before LLM-specific work

**Jeff Pool, Chong Yu. _Channel Permutations for N:M Sparsity._ NeurIPS 2021.**

- [Proceedings record](https://proceedings.neurips.cc/paper/2021/hash/6e8404c3b93a9527c8db241a1846599a-Abstract.html); [accessible public full-text copy](https://openreview.net/references/pdf?id=gF6-11ktup).
- **Status:** relevant Sections 2–5 checked in the public full-text copy. Direct proceedings retrieval was unavailable during this audit.
- Optimizes permutations to retain important weight magnitudes, with stronger search and ways to escape local minima. The discussion allows other sparsity ratios and quality metrics; replacing magnitude with another metric alone is not a safe novelty claim.
- Their notation makes N the number of **zeros**, unlike our retained-count notation. This matters for asymmetric patterns such as one retained weight in four.
- Permutations can be absorbed into surrounding layers only when graph constraints permit: multiple consumers, joins and associated biases/normalization parameters must be consistent.
- Main accuracy experiments include pruning and fine-tuning. Section 5 also discusses converting an existing unstructured pattern to a structured pattern without further pruning/fine-tuning when a suitable permutation exists. That does not establish accuracy of the original unstructured pruning step.

**Use:** core conceptual and algorithmic prior art. “Permuted 1:α sparsity” is a connection to acknowledge, not itself a new concept.

### L5. RIA: closest mandatory no-gradient baseline

**Yingtao Zhang et al. _Plug-and-Play: An Efficient Post-training Pruning Method for Large Language Models._ ICLR 2024.**

- [Conference/OpenReview record](https://openreview.net/forum?id=Tr0lPx9woF).
- [Proceedings record](https://proceedings.iclr.cc/paper_files/paper/2024/hash/db6ccc979860d7a233ecaf588bb23512-Abstract-Conference.html).
- [Official repository](https://github.com/biomedical-cybernetics/Relative-importance-and-activation-pruning).
- [Inspected implementation at commit 7bc55b0](https://github.com/biomedical-cybernetics/Relative-importance-and-activation-pruning/blob/7bc55b06924659ea977f7804b773ce3ef0d55c2f/lib/prune.py).
- **Status:** official readme and relevant code checked; the final proceedings PDF title, abstract and introduction were subsequently accessible through indexed text, but complete method/evaluation retrieval still timed out. Full final-paper detail remains pending. Do not mark the full paper read. [Final proceedings PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/db6ccc979860d7a233ecaf588bb23512-Paper-Conference.pdf).

The implementation already combines activation-related saliency with heuristic channel reallocation and linear assignment, without learning permutation parameters by gradient descent. Both Wanda-style and RIA-style criteria are supported. The inspected RIA score is proportional to

```
(|W| / column_sum(|W|) + |W| / row_sum(|W|)) * activation_scale^a
```

where broadcasting and the exact activation accumulator must follow the implementation; handle zero sums explicitly when adapting it.

Implementation details that affect our comparison:

1. `prune_n` counts the smallest weights to **remove** in a group, not the number retained. Our keep-one-of-four experiment needs three removed weights and a mask-count assertion.
2. Channel reallocation includes importance-based assignment and `linear_sum_assignment` updates. It must be a direct baseline before calling activation-aware no-gradient grouping novel.
3. The inspected code contains `permutation_device = "cuda:7"`. Make device selection configurable when reproducing it; preserve algorithm behavior.
4. A `reconstruction` option appears in the unstructured branch; do not assume the structured channel-reallocation path already performs the same compensation as our proposed method.
5. The readme distinguishes direct N:M acceleration from the permutation path. Its accuracy result is not automatically a measured MX-array speedup; run the resulting masks/groups in the common executor for our execution comparison.

**Use:** mandatory accuracy/grouping baseline; finish the final-paper reading before locking experimental details and writing the related-work section.

**Subsequent text check:** the authors' [Preprints.org v2, posted 27 May 2024](https://www.preprints.org/manuscript/202310.1487) was accessible. Relevant Sections 3–5 and Appendices C/E/G were read. This is explicitly a preprint version, not verified identity with the final proceedings PDF. It specifies activation exponent 0.5, heuristic allocation followed by linear assignment, and 128 C4 sequences of 2,048 tokens. Appendix E already examines weight reconstruction with Wanda/RIA; its benefit depends on calibration/evaluation distributions. Appendix G discusses shared Q/K/V permutations, residual-boundary reordering and a community-restricted faster search. Our pilot applies the official reallocation body independently per matrix and uses full assignment, so it is a common-harness quality comparison rather than reproduction of that optimized execution pipeline. Combining grouping and reconstruction is not an unoccupied novelty claim.

### L6. PermLLM: learned permutation is already an LLM topic

**Lancheng Zou, Shuo Yin, Zehua Pei, Tsung-Yi Ho, Farzan Farnia, Bei Yu. _PermLLM: Learnable Channel Permutation for N:M Sparse Large Language Models._ NeurIPS 2025.**

- [Paper](https://arxiv.org/abs/2510.10136); [accessed v1](https://arxiv.org/pdf/2510.10136v1); [conference record](https://openreview.net/forum?id=V13dSX1wAs).
- [Official repository](https://github.com/lanchengzou/PermLLM); repository head inspected at `b321b35f949c07386b332f1f586e9f04a3f064f7`.
- **Status:** relevant method/evaluation text and official readme checked; reconcile the accessed arXiv version with camera-ready material before final citation.
- Learns soft permutations using Sinkhorn normalization and hardening/assignment machinery; uses gradient optimization of permutation parameters while keeping pretrained model weights fixed.
- Its alignment objective uses dense versus sparse output similarity, including a cosine-based loss; do not describe it as our exact least-squares estimator.
- Uses existing scores including Wanda/RIA and compares channel-permutation alternatives. A proposed LLM grouping method must account for this prior work.
- The reported study includes several LLaMA/Llama, Qwen and OPT models and uses a 128 × 1,024 C4 calibration setting. Its stated roughly 2.5-hour 7B compression example uses four A100 GPUs; that is a published setting, not our measured runtime or a promise that every run needs four GPUs.
- A fast permutation kernel is not by itself an end-to-end inference speedup; separate kernel, model and preprocessing costs.

**Use:** strong paper-level reference with explicit optimization/data/compute budgets. “We do not fine-tune pretrained weights” is not a sufficient distinction; strict no-gradient preprocessing is a narrower distinction, already requiring comparison with RIA.

### L7. SliceGPT: a different graph and deployment baseline

**Saleh Ashkboos, Maximilian L. Croci, Marcelo Gennari do Nascimento, Torsten Hoefler, James Hensman. _SliceGPT: Compress Large Language Models by Deleting Rows and Columns._ ICLR 2024.**

- [Paper](https://arxiv.org/abs/2401.15024); [accessed v2](https://arxiv.org/pdf/2401.15024v2); [official implementation](https://github.com/microsoft/TransformerCompression).
- **Status:** relevant computational-invariance, method and evaluation sections checked; official supported-model information inspected.
- Uses transformations/rotations and slicing to reduce actual matrix dimensions. RMSNorm invariance and LayerNorm conversion are part of the method, not an arbitrary independent per-layer permutation.
- Deletes rows and columns across a coordinated graph. Its global slicing percentage cannot be equated to our input-column ratio. Account for real tensor shapes, embeddings/heads and affected operations.
- Separate the core post-training result from optional recovery fine-tuning. Use no-recovery-fine-tuning in the primary class, with any recovery experiment reported separately.
- OPT is a supported reproduction target. A Qwen adapter was not established by the inspected support list and must be validated before use.

**Use:** strong dense-deployment baseline, alongside compensated channel deletion and screened structured methods. “Strongest possible baseline” remains an empirical question.

## 3. Additional literature: screened versus still pending

| Source | Current status | Why it matters / next check |
| --- | --- | --- |
| [Optimal Brain Compression: A Framework for Accurate Post-Training Quantization and Pruning](https://arxiv.org/abs/2208.11580) | Abstract checked; detailed reading pending | Post-training reconstruction and vision prior; reinforces that no-retraining compression is not exclusive to LLMs |
| [Fluctuation-based Adaptive Structured Pruning for Large Language Models](https://arxiv.org/abs/2312.11983) | Abstract/metadata checked | FLAP: structured pruning, adaptive budget and compensation; read paper/code before baseline implementation |
| [Systolic Arrays and Structured Pruning Co-design for Efficient Transformers in Edge Systems](https://arxiv.org/abs/2411.10285) | Title/abstract checked | Direct Transformer/systolic co-design overlap; examine model scope, block constraints and hardware validation |
| [FASP: Fast and Accurate Structured Pruning of Large Language Models](https://arxiv.org/abs/2501.09412) | Title/abstract checked | Linked row/column pruning and restoration; screen as a stronger contemporary structured baseline |
| [Correlation-Aware Structured Pruning for Large Language Models](https://arxiv.org/abs/2609.22131) | Title/abstract checked; recent preprint | Check overlap with covariance-based objectives and allocation; do not infer novelty from an older bibliography |
| Sparse-TPU, FlexTPU, Mentha, Lin et al. CANDAR 2023, Tile-Wise Sparsity | Historical dossier entries; not reverified in this audit | Obtain exact bibliographic records and read collision/routing semantics; do not inherit the original checkmarks or complexity claim |
| OWL, LLM.int8(), SCALE-Sim, native 2:4 hardware documentation | Follow-up reading required for final technical claims | Layer allocation, outliers, mapping validation and supported execution patterns |
| “SpeedSparse” search result | Unresolved search lead | Verify exact authors/title/version and dense-GEMM packing scope before citing or positioning against it |

Before the paper phase: follow backward and forward citations from L1/L4/L5/L6 and the Transformer systolic co-design paper; search “channel reallocation,” “channel permutation,” “semi-structured pruning,” “structured sparsity,” “sparse packing” and “mux systolic,” not only “column combining.” Record queries, date, inclusion/exclusion reasons and exact versions. Ask the professor about unpublished overlap.

## 4. Audit of the preliminary experiment

### 4.1 What was and was not rerun

Inspected [cc_prelim.py](./cc_prelim.py), [train_char_transformer.py](./train_char_transformer.py), [the dossier](./ProposalC_Research_Dossier.md) and [cc_results.jsonl](./cc_results.jsonl). Parsed all 31 JSON rows and recalculated dominance/utilization summaries. Executed only the isolated NumPy `column_combine` function on synthetic inputs for the monotonicity check below.

No toy checkpoint was loaded or retrained, no recorded bpc was independently remeasured, and no new model-quality result was generated.

The preliminary model has 820,864 reported parameters and a single recorded training/calibration setting. The scripts depend on hard-coded `/home/claude/expB/...` paths and datasets/checkpoints absent from the workspace. The training script includes a drafter and other Proposal B stages and eagerly reads unrelated inputs. The documented `base` command is not a clean, portable minimal recipe as supplied.

The pruning script produces masked dense matrices and a computed group count. It does not establish a serialized packed checkpoint, a packed arithmetic kernel or accelerator speedup.

### 4.2 Correct frontier, recomputed from raw JSON

A point is dominated if another CC point has no larger `array_cells_used` and no worse bpc, with at least one strict improvement. The following are the seven nondominated **CC** points; this is not the joint frontier including all structured baselines.

| Method | Initial density | γ | ρ | Final density | U | bpc |
| --- | --- | --- | --- | --- | --- | --- |
| cc-mag | 0.25 | 1.0 | 0.125000 | 0.108247 | 86.5977% | 4.522717 |
| cc-mag | 0.25 | 0.5 | 0.262858 | 0.184147 | 70.0556% | 3.950355 |
| cc-mag | 0.25 | 0.25 | 0.448568 | 0.224958 | 50.1502% | 3.662472 |
| cc-mag | 0.5 | 0.5 | 0.527832 | 0.397404 | 75.2898% | 3.176046 |
| cc-wanda | 0.5 | 0.5 | 0.608887 | 0.442628 | 72.6947% | 3.129569 |
| cc-wanda | 0.5 | 0.25 | 0.858236 | 0.495527 | 57.7378% | 2.865043 |
| cc-wanda | 0.5 | 0.1 | 0.928060 | 0.499747 | 53.8486% | 2.853481 |

- Frontier utilization: **50.1502%–86.5977%**.
- All 16 CC configurations: **30.6903%–99.1628%**.
- The 99.1628% point has ρ=0.125 and bpc=5.106 approximately; it is dominated by bpc=4.522717 at the same ρ.
- Dense bpc is 2.696543. Near 93% columns, the structured row has ρ≈0.929036 and bpc≈2.758757, better than CC's 2.853481 at ρ≈0.928060.

Thus the original correction “50–99% on the frontier” still needs correction. Also, “every budget wins” is false at the lightest budget even after taking the best CC configuration.

### 4.3 Why 3.95 versus 4.10 is not a grouping ablation

| Attribute | Recorded CC point | Recorded fixed N:M point |
| --- | --- | --- |
| bpc | 3.950355 | 4.099964 |
| Score | Magnitude | Wanda |
| Maximum group size | 8 | 4 |
| Final density | 18.4147% | 25% |
| Recorded ρ | 0.262858 | 1.0, because executed as an unpacked masked matrix |
| Hypothetical packed ρ | Already counted by prototype | 0.25 for a compatible 1:4 selector implementation, not executed/measured |
| Compensation | None | None |

This is an exploratory comparison of configurations, not evidence isolating optimized groups. The future control must hold the group-size vector, score, density/support count, compensation and execution model fixed.

### 4.4 Budget matching and data separation

- The structured baseline uses the CC-Wanda run's aggregate ρ to choose a common layerwise fraction. It does not reproduce every layer's CC group count.
- Comparisons using a CC-magnitude point can have a different ρ from that structured run. The dossier itself lists approximately 0.263 versus 0.274 and 0.449 versus 0.460.
- There is no structured compensation; the baseline is weak at aggressive budgets.
- Calibration and evaluation sample the same held-out data pool with different seeds. Disjoint examples/windows are not enforced. Actual overlap cannot be determined without the missing data, so the supported finding is **a leakage risk**, not a measured overlap rate.
- A best-of-grid result on the same evaluation set is exploratory model selection; new locked evaluation is needed for confirmatory claims.

## 5. Algorithm and mathematical corrections

### 5.1 γ is not monotone in the current greedy implementation

The following reproduces the synthetic check without importing the training/data pipeline:

```python
import ast
from pathlib import Path
import numpy as np

tree = ast.parse(Path("cc_prelim.py").read_text(encoding="utf-8"))
fn = next(n for n in tree.body
          if isinstance(n, ast.FunctionDef) and n.name == "column_combine")
ns = {"np": np}
exec(compile(ast.Module(body=[fn], type_ignores=[]), "<isolated>", "exec"), ns)

rng = np.random.default_rng(42)
mask = rng.random((16, 12)) < rng.uniform(0.15, 0.65)
scores = rng.random((16, 12))
gammas = [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]
counts = [ns["column_combine"](mask, scores, 4, g, True)[1]
          for g in gammas]
print(counts)
# [5, 5, 5, 6, 5, 5, 5, 5, 5, 5, 4]
```

Increasing γ from 0.2 to 0.3 increases the number of groups. Relaxing feasibility changes greedy choices, so a nested optimum argument does not establish monotonicity of this algorithm. Binary search cannot guarantee an exact target. The new plan uses an explicit group count and capacity-preserving updates instead.

### 5.2 Conflict definitions differ

The historical paper limits aggregate group conflict pruning relative to the number of rows. The prototype limits incremental overlap relative to the incoming column's nonzero count. Both are legitimate design choices, but they are different algorithms. Call the current method “Kung-inspired” unless reproducing the original definition and workflow.

### 5.3 A score is not automatically the reconstruction objective

With `H = XX^T/T`, diagonal reconstruction loss uses deleted `w²H_cc`. Wanda's `|w|sqrt(H_cc)` ranks individual survivors equivalently, but the prototype sums **unsquared** lost scores when assigning groups. The grouping objectives differ even though the winner of one collision is the same. Theory and implementation must use the same definition.

### 5.4 Damping conventions must be explicit

For retained support K:

```
Ridge toward zero:
  (H_KK + lambda I) v = H_K,: w

Penalty toward original retained weights:
  (H_KK + lambda I) v = H_K,: w + lambda w_K
```

The original dossier's main expression and damped-H-on-both-sides pseudocode imply different regularizers. Neither is universally wrong, but they cannot be called the same estimator. The new plan selects the anchored version for its exact small-instance solver and separately benchmarks scalable approximations.

### 5.5 Occupancy and column count do not prove hardware benefit

For a simple independent binary mask with density d and groups of size α, keeping one entry whenever a group is nonempty gives expected occupancy `1-(1-d)^α` and retained density `[1-(1-d)^α]/α`. Occupancy can approach one while many original nonzeros are discarded. This is a counting illustration, not a model of task accuracy.

Similarly, ρ counts unrounded packed slots. It does not include mux area, selection bits, the input network, tile padding or clock changes. A fixed accelerator still contains the same PEs even if fewer weight tiles are scheduled. Separate representation, scheduling and fabricated-area claims.

## 6. Evidence preservation and next verification tasks

Original code/data SHA-256 values at audit time:

| File | SHA-256 |
| --- | --- |
| [cc_prelim.py](./cc_prelim.py) | `37fe168af751bb12c18465750d416ebbc0c30f4030f47e89054d8131576eccfc` |
| [train_char_transformer.py](./train_char_transformer.py) | `321150b4f05b647ddf50b4c10351e03f2fec56d624bf34fbfdc933eab489d4f5` |
| [cc_results.jsonl](./cc_results.jsonl) | `4e32cf35fdd342aac7ee0a667c8639f66b0b881599986f73b517f31ce159154f` |

The historical dossier was annotated/corrected during planning; its pre-audit hash was `bde81e1122edabf20260ed2fbced66781a98f1d75a9d57180076ec6e9bc32323`. The original code and raw results remain unchanged.

Subsequent execution status and remaining gaps:

- Recover or explicitly retire the missing toy checkpoint/data; do not claim reproduction from the JSON alone.
- Official revisions/data are now pinned and the OPT-125M baseline reproduction was executed; see [the validation report](./validation/VALIDATION_REPORT.md). RIA's relevant author-preprint sections were read, while reconciliation with the final proceedings version remains pending.
- Resolve newer structured/packing prior art and professor-group overlap before using any “first” claim.
- Record a target arithmetic/input-delivery contract; compare quality at the precision used for hardware estimates.
- The executable pilot now uses a protocol-based Wanda gate, exact group counts, compensated channel deletion and common-harness RIA/SliceGPT baselines. RIA with exact compensation gives 77.9642 development PPL versus 80.8619 for the swap heuristic at the same half-column budget; existing work remains the decisive novelty comparator.

No cloud compute was purchased and no professor/team message was sent. New model results belong to the separately recorded execution report and ledgers; they are not reconstructions of the historical 31 toy-model records.

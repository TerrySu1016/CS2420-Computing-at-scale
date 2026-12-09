# Ordinary one-shot CC: matched vision comparison

Declared before this campaign's outcome evaluation, 2026-11-22.

## Question and scope

Can ordinary column combining preserve a Transformer checkpoint's accuracy without
gradient training? Under a matched evaluation and arithmetic budget, how does its
accuracy loss compare with a CNN checkpoint? This is a feasibility and empirical
comparison, not a claim to invent least squares, Wanda scoring, or column combining.

Use the pinned ImageNet-1K pretrained ConvNeXt-Base and DeiT-Base checkpoints in
the existing vision assets manifest. Both are approximately 86--89M parameters.
Only MLP contraction projections (`mlp.fc2`) are eligible. Attention, embeddings,
spatial convolutions, normalization, classifier and residual paths remain dense.
Different depths, training recipes, activations and token resolutions remain
confounders: two checkpoints cannot establish a causal architecture-wide law.

## Data and arithmetic

Reuse the archived ImageNet-V2 MatchedFrequency split: the 2,000-image calibration
pool and disjoint 8,000-image evaluation partition. This evaluation partition has
been inspected in earlier project stages; the campaign is a controlled development
extension, NOT a fresh confirmation set. Numerical folder names are labels.
Validate the archived image hashes and checkpoint hashes before running.

Seeds 61 and 73 each choose one of the two calibration images in every class
(1,000 images). The same images are used for both architectures and all methods.
The draws can overlap; report the intersection. Each layer samples 32 spatial/token
positions per image, making its covariance sample count 32,000 in both models.
Calibration labels are not used. Common resize 256 / crop 224 / bicubic / ImageNet
normalization. FP32 weights, moments and inference; TF32 disabled; evaluation mode.

Count static multiply-accumulates from every Linear and Conv2d using actual tensor
shapes at 224x224, plus DeiT attention QK and AV products. Report excluded
elementwise/softmax/normalization work. This is arithmetic work, NOT runtime,
area, energy, or an accelerator speedup. No selector, routing or memory cost is
hidden inside a speedup claim.

## Frozen configurations

Whole-model static MAC saving targets: **5% and 10%**. Allocate a uniform removal
fraction across FC2 input widths, rounding removed columns to the nearest even
integer. Report actual savings. Within each model, the channel baseline receives
EXACTLY the same MAC savings as CC, including its producer FC1 savings. Across
models report the residual rounding mismatch; flag >0.05 percentage points.

For width d and even removal count m, split inputs into fixed contiguous pairs.
Score each weight by `abs(w) * sqrt(E[x^2])` (Wanda). Rank candidate pairs by the
sum across rows of the squared smaller score; merge the m least-cost pairs. In
each merged pair, each output row retains its larger-score weight. Unmerged
columns are singleton groups. Thus there are d-m physical columns, fan-in at most
two, and exactly one slot per output row per physical column. This is ordinary
static input selection, with no additive input codebook or learned pre-transform.

Methods, all reset from identical dense weights:

1. Dense reference (once per architecture).
2. `cc_wanda`: the mask above, surviving weights unchanged.
3. `cc_wanda_ls`: IDENTICAL groups and masks, one anchored LS fit per layer.
4. `channel_wanda_ls`: delete m/2 shared FC2 input channels by the summed squared
   Wanda score, with the same anchored LS fit. Credit deletion of corresponding
   FC1 output rows and bias entries. The FC1 and FC2 channel MAC costs are equal
   for these MLPs, so the total saved work equals CC's m-column FC2 saving.

LS minimizes `(q-w) H (q-w)^T + lambda ||q-w||^2` under the fixed zero constraints,
with lambda = 0.01 * mean(diag(H)). Biases unchanged. A standard inverse/Schur
identity may evaluate the same solution using the smaller deleted support; check
it numerically against the direct retained-support solution. This computational
identity is not a novelty claim. No sequential student recapture, backpropagation,
optimizer, fine-tuning, LoRA, or label-guided selection. Model parameters have
`requires_grad=False`; the campaign runs under `torch.no_grad()`.

Audit exact packability and a packed selector reference multiplication for every
CC layer. Audit a physically narrowed FC1/GELU/FC2 block against the masked channel
baseline. Save masks, groups and compressed FC2 weights in an external local cache
with artifact hashes; save compact raw outcomes and source hashes in the repo.

Total: 2 dense + 2 models x 2 seeds x 2 budgets x 3 methods = **26 endpoints**.
Failures are recorded, not silently replaced by different settings. No hyperparameter
selection or early success stopping uses evaluation outcomes.

## Interpretation and statistics

The pragmatic feasibility criterion is at most **2 percentage points** top-1
accuracy loss from dense at a stated budget, for both calibration seeds. This
threshold is declared for this feasibility question; it does not replace or relax
the failed, different algorithm-novelty gates from previous campaigns.

Report absolute accuracy, dense-relative accuracy loss, relative error increase,
MAC/weight savings, effective FC2 retention, offline time and zero gradient steps.
For CC vs channels use paired correctness on identical images. For CNN vs
Transformer compare `(dense_Transformer - CC_Transformer) - (dense_CNN - CC_CNN)`;
negative favors Transformer. Bootstrap 1,000 class clusters, preserving the eight
paired images in each class, 10,000 replicates, fixed analysis seed 20261122.
Intervals are descriptive 95% intervals, conditional on these checkpoints, this
reused evaluation split and the two calibration draws; no multiple-comparison
adjusted discovery or population equivalence claim. Report each seed and the
mean across both, and include both budgets and the no-LS ablation.

CNN success does not contradict Transformer feasibility. A small or uncertain
architecture difference must be reported as such. A successful paper narrative is
an accurately scoped transfer/evaluation result with conventional methods; it is
not automatically a novel-method or measured-hardware-speedup paper.

## Prior evidence (not new results)

- [Earlier role-only pilot](../phase2_vision_protocol.json): same operator role,
  one calibration draw, unequal whole-model savings.
- [OPT-1.3B two-seed replication](../results/gcp_replication_20261121k/REPORT.md):
  established CC + LS already passes a no-retraining language-model quality gate.
- [Pinned model and dataset assets](../vision_assets_manifest.json).

## Run

From the repository root:

```powershell
.\.venv-validation\Scripts\python.exe validation/vision_cc_20261122/run.py --cache C:/Users/86138/AppData/Local/cc-research-cache/vision-cc-20261122
.\.venv-validation\Scripts\python.exe validation/vision_cc_20261122/summarize.py
```

The runner resumes completed identities only when protocol, code, split and asset
hashes agree. Large files go to C: because the workspace drive has little free space.

# Teacher-distribution recovery after the unique-data screen

Declared 2026-11-10 after the CC 4M development checkpoint, before any result
under this protocol. The unique-data CC checkpoints were WT 33.2671 / C4
25.3597 at 1M and WT 33.6245 / C4 25.3270 at 4M. That is a trigger for a
different recovery objective, not a reason to alter or truncate that study.
Its three original 10M trajectories must still finish.

## Hypothesis and prior art

End-to-end imitation of the original model may recover its predictive behavior
more reliably than optimizing the likelihood of a small substitute corpus.
The previous local/block reconstruction screen is not this end-to-end test.
Knowledge distillation after pruning is established prior art, including
[Compact Language Models via Pruning and Knowledge Distillation, NeurIPS 2024](https://papers.nips.cc/paper_files/paper/2024/hash/4822991365c962105b1b95b1107d30e5-Abstract-Conference.html)
and [Self-Data Distillation, MLSys 2025](https://proceedings.mlsys.org/paper_files/paper/2025/hash/af2d9fb5bcee19ef2dfa70d843520c97-Abstract-Conference.html).
The primary proceedings abstracts establish overlap; their full algorithms
are not claimed reproduced here. This is a stronger recovery baseline, not
a new distillation method or proof of the proposed explanation.

## Fixed comparison

- OPT-125M, compression seed 0, the same original CC and two graph initializers
  as the unique-data study. Do not warm-start from a CE-trained endpoint.
- Four trajectories: CC with teacher KL, graph-fine with teacher KL,
  graph-KL-allocation with teacher KL, and CC with no-dropout CE as an objective
  control. The allocation label `graph_kl` refers to its old allocator;
  the new teacher objective applies equally to both graph baselines.
- Exactly the first 1,048,576 and 4,194,304 input tokens from the already
  frozen unique recovery stream. 256 and 1,024 updates, batch size 8 via
  microbatch 2 and accumulation 4, length 512. Training seed 242065.
- Teacher is the original dense FP16 OPT-125M in eval mode, entirely frozen.
  Minimize mean tokenwise forward KL `KL(p_teacher || p_student)`, temperature
  1, all vocabulary entries, every next-token prediction position. No CE is
  added in the KL arms. The CE control uses the realized next token.
- Disable all student dropout, including OPT functional dropout attributes,
  while retaining train mode for non-reentrant gradient checkpointing.
  A tiny real-OPT test must verify deterministic forward passes and near-zero
  self-distillation loss before training a compressed candidate.
- All retained decoder linear weights train; all other parameters stay frozen,
  as in the prior experiment. AdamW LR 1e-5, 16-update warmup, weight decay 0,
  clip norm 1, FP32 trainable parameters, FP16 forward autocast/deployment.
- Same deployment-view preservation checks, source/data/endpoint hashes,
  fixed-mask checks and zero-skipped-update requirement as the previous study.
- GPU preflight uses eight training updates and no evaluation labels or PPL.
  If microbatch 2 exceeds memory, preserve that failure and amend the resource
  protocol before any quality measurement. Do not silently change batching.

## Decisions

Every arm finishes both budgets. Promote the earliest endpoint at which CC
with KL is within +10% of dense on both development datasets, beats both
equally recovered graph baselines on both, and improves geometric-mean PPL
by at least 2% against the stronger graph baseline at the same budget.
Report the no-dropout CE control even if it is better; use it to distinguish
the objective from removing dropout. Do not present mixed changes relative
to the earlier CE experiment as a clean causal ablation.

The new 256-document confirmation remains sealed. Any passing development
recipe still requires independent pipelines, a second model, fair SliceGPT
recovery, downstream evaluation and matched-quality hardware accounting.
The existing array-schedule boundary is binding: fewer tiles alone do not
establish a hardware win. The teacher adds preprocessing compute, which is
measured and must be reported; its weights are not deployed for inference.

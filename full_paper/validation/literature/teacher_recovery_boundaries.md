# Recovery prior-art boundary, checked 2026-11-10

These notes record primary-paper checks; they are not reproduction claims.

## Compact Language Models via Pruning and Knowledge Distillation

[NeurIPS 2024 paper, Sections 2.2, 2.3, 3 and 4.3](https://papers.nips.cc/paper_files/paper/2024/file/4822991365c962105b1b95b1107d30e5-Paper-Conference.pdf).
The method prunes several structural axes, including attention heads and MLP
width, searches architectures with limited retraining, and recovers using the
original model as teacher. Section 4.3 directly compares distillation with
ordinary retraining under matched compute, studies loss choices, and supports
logit KL alone for their width-pruned models. Therefore teacher-guided recovery,
head/FFN allocation and recovery-aware architecture selection are established
ideas. Our forward-KL screen tests a useful recovery component in a different
packing experiment; it is not a novel distillation method or a Minitron
reproduction. Teacher forward time must be included in preprocessing cost.

## Self-Data Distillation for Recovering Quality in Pruned LLMs

[MLSys 2025 paper, Sections 2.1, 2.2 and 3.2](https://proceedings.mlsys.org/paper_files/paper/2025/file/af2d9fb5bcee19ef2dfa70d843520c97-Paper-Conference.pdf).
This work removes consecutive layers and uses the original model to rewrite
task responses, with a conditional answer-preservation rule, before supervised
fine-tuning on the resulting targets. Its ablations include LoRA recovery of
pruned instruction models. That is distinct from our online all-vocabulary
soft-logit KL on unlabelled C4 contexts. Both use the original model to guide
recovery, so neither the broad idea nor a generic forgetting explanation is
ours to claim. Our CE curves alone do not establish distribution shift as the
cause of deteriorating WikiText perplexity.

## What would remain a contribution

The defensible target is a reproducible quality/cost boundary for physically
executable column combining against strong compact architectures, with equal
recovery and an explicit input-service contract. A method contribution would
need a demonstrably new, independently validated choice tied to those hardware
constraints. A collection of LS, OBS, RIA and distillation components is not
itself evidence of algorithmic novelty. Positive development PPL is insufficient
without fresh confirmation, a second model and stronger baseline recovery.

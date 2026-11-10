# Proposal C: Discussion brief

## Current research question

A model contains many weights. Channel pruning removes an entire input path. Column combining instead lets different outputs retain the most useful parts of that path and packs the retained weights into fewer physical positions. This is more flexible, but requires selectors and delivery of each original input to the correct position.

The main question is now: **at the same model-quality requirement, can the computation saved by column combining cover the input-network cost?** Demonstrating that columns can be packed or that fewer weights remain is insufficient to answer this question.

## Changes from the original proposal

The original proposal emphasized transferring column combining from CNNs to Transformers, ideally without retraining. With pretrained-model experiments and hardware-tool results now available, the focus has shifted to fair comparisons and conditions for benefit. Grouping uses existing methods; LS compensation, per-layer allocation, and hybrid pruning also have prior work and cannot simply be claimed as our inventions.

Previously, CC used per-layer allocation while the channel-pruning baseline did not. After correcting this imbalance, the earlier clear advantage on OPT-125M disappeared. This is an important baseline correction, not a consequence of insufficient GPU memory.

## Useful experimental progress

- **A boundary has been confirmed on fresh data.** At the +10% PPL gate on OPT-125M, both main methods require 4,404 tiles. Both new calibration seeds pass on fresh C4 data, but CC saves no additional work to pay for the input network.
- **The second model is complete.** At the same 87.5% compute budget, mean WT PPL over three OPT-350M development seeds is 26.21 for channel pruning and 25.08 for CC. Requiring all three seeds on both datasets to pass +10%, minimum tile counts are 18,432 and 16,576, respectively. These remain development results without independent fresh-data confirmation.
- **The hybrid shows a preliminary signal.** At the 85% budget with one development seed, WT PPL is 31.50 for channel pruning, 30.93 for pure CC, and 30.50 for the hybrid. The hybrid outperforms matched pure methods at all three tested budgets, but multiple seeds and actual input costs still need validation; 75% remains unacceptable.
- **Hardware overhead has been synthesized.** A macro with 16 floating-point receivers and up to 2/4/8 input choices adds approximately 4.34%/5.86%/10.16% area. These are open-source-tool results for a specific macro, not whole-chip acceleration. The new 10 ns design passes its checks; the earlier single-PE failures at 5 ns are retained.
- **Downstream tasks show no clear winner.** Across three full tasks and two accuracy metrics, paired intervals for CC versus channel pruning all include zero. This does not establish equivalence.

PPL measures uncertainty when predicting the next token; lower is better. A 10% PPL increase is not a 10% accuracy loss. The +5%/+10% thresholds here are predefined comparison gates, not universal product acceptance standards.

Three seeds changed the early 350M conclusion: 87.5% CC fails the WT gate on the third seed, whereas 90% CC passes on all three seeds and both datasets. At 90%, channel pruning fails WT for one seed.

The minimum tile counts for 350M are selected only from the tested 90%, 87.5%, and 85% budgets and the uncompressed model. Falling back to the uncompressed model means none of those compressed candidates passed every gate; it does not rule out milder compression between 90% and 100%.

## Answers to the two questions from the professor

**Why can recovery work without gradient retraining?** We use a small amount of unlabeled text and LS to adjust retained weights so they compensate for removed contributions. In the fixed-mask comparison at the 87.5% budget, PPL improves from 31.67 to 29.98. This explains part of the recovery; it does not imply data-free compression, unchanged weights, or success at every budget. Zero-shot task evaluation is separate: it provides no task demonstrations in the prompt.

**Are Transformers easier than CNNs?** This has not been established. In a ConvNeXt pilot, adding LS with the same mask improves accuracy from 70.16% to 72.19%, so gradient-free recovery is not exclusive to Transformers. Retraining in an older CNN paper does not prove CNNs require it. The current vision comparisons remove different parameter fractions and have too few repetitions to attribute the overall difference to architecture. The missing requirement is fair evidence; buying a larger GPU alone cannot resolve it.

## GPU requirements

**No rental was needed for this round.** The local 6 GB GPU completed the validation above. Layerwise processing and reusable calibration caches allow both OPT models to run. More GPU memory does not automatically improve pruning quality. Before testing larger modern models, choose the model and estimate memory and runtime, then decide whether to rent and set a spending limit.

## Hardware details to confirm with the professor

The original MX design already handles multiple inputs. Confirm which precision, input bandwidth, and bit-serial or parallel delivery scheme to inherit. Our FP16/FP32 macro assumes inputs are already available; full fetching, broadcasting, and array scheduling are not implemented. Their costs must fit within the measured margin before CC can be described as worthwhile.

The current evidence supports a workshop-oriented research draft and discussion materials, not a guaranteed submission-ready full paper. The largest remaining needs are complete input delivery, repeated validation of the hybrid, and additional model families. Overlap with HSP and other prior work must remain explicit in the novelty discussion.

The four-slide presentation allocates approximately 4 minutes to speaking and 2 minutes to discussion. See the [full report](./validation/PHASE4_REPORT.md) for evidence and the [research draft](./ProposalC_Paper_Draft.md) for technical writing.

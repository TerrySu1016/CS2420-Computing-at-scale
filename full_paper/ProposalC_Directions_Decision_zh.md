# Proposal C: Selecting a direction after testing all four

**Retain direction C: column combining or a hybrid method with a small, fixed recovery-training budget. Fresh text confirmed a quality advantage over a strong channel-pruning baseline.**
Retaining this direction means focusing the next round of research on it. Acceptable quality at the 75% budget, fully training-free compression, and measured hardware acceleration remain unproven.

## Work completed

All four directions were tested in actual experiments, producing 39 full-model development evaluation records, followed by confirmation of 6 frozen models on 64 fresh held-out documents. Eight hardware circuits passed functional validation, and 7 completed routed-cost measurements. All failures and unfavorable results are retained; earlier slides and reports were not overwritten.

| Direction | Result in plain language | Decision |
|---|---|---|
| A: Share one selection across several rows | Total hardware-area savings were small, while model quality dropped substantially. Clustering similar rows did not recover the loss. | Pause as the main method; retain as a boundary experiment. |
| B: Use a larger model | The 1.3B runs completed locally. The quality advantage did not clearly grow, and additional computational savings did not cover the measured selection overhead. | Retain as a scale comparison. |
| C: Recover under the same training budget | Even after allowing channel pruning more computation to offset packing overhead, the CC/hybrid quality advantage survived fresh-text confirmation. | Most promising direction to continue. |
| D: Choose a hybrid using hardware cost | After fully accounting for selector costs, the allocator chose pure channel pruning at all three budgets. | No additional CC benefit under the current setup. |

## Results for direction C

PPL measures the difficulty of predicting text; lower is better. All three compression methods below use the same approximately 1 million tokens and the same number of training updates. The strong channel-pruning baseline is allowed additional computation to offset the hardware overhead of CC.

The 75% budget refers to static linear tiles inside Transformer blocks. Including the vocabulary output layer, total static linear work is approximately 82.8% of the original. This does not imply a 25% reduction in total model runtime.

| Method | WT development text | C4 development text | Fresh C4 text |
|---|---:|---:|---:|
| Strong channel pruning + recovery | 34.32 | 27.03 | 33.59 |
| Pure CC + recovery | 33.97 | 25.84 | 32.52 |
| Hybrid + recovery | 33.18 | 25.79 | 32.33 |

On fresh text, the frozen hybrid reduces PPL by **3.75%** relative to strong channel pruning; the paired 95% interval for the PPL ratio is **[0.9561, 0.9687]**. This quantifies document-sampling uncertainty conditional on this calibration and training run. Replication across seeds and models remains untested.

**The main limitation: the best method still fails the original gate requiring PPL to remain within 10% of the dense model on both development datasets.** We therefore cannot claim that only CC is usable at the 75% budget. The supported claim is that it retains better quality under the same recovery budget.
The fresh-text result also fails that gate: hybrid PPL is **10.02%** above the original model. Rounding this down does not constitute a pass; the upper endpoint of the paired interval also exceeds 10%.
Channel pruning recovered more quality during training but did not catch up. We cannot claim that CC recovers faster. Repeating the same data four times did not clearly solve the problem; this was not 4 million fresh training tokens.

## Relationship to the original idea

The original idea aimed to show that Transformers are particularly suitable for training-free column combining. Training-free compression, greater suitability for Transformers, and real acceleration each still require evidence. Direction C explicitly permits limited training. It still addresses whether fine-grained CC is worthwhile compared with whole-channel removal, but recovery-training results must not be described as zero-shot compression.
The hybrid in C retains the earlier tile allocation and then trains. D selects methods again using global hardware area and performs no recovery training. Thus a useful hybrid in C and a pure-channel-pruning choice in D are not contradictory.
The novelty claim for A must also be narrow: VENOM and Tile-Wise Sparsity already study shared structure and granularity tradeoffs. Selection granularity cannot simply be presented as a previously unexplored control.

## GPU resources and next steps

**This round completed on the local 6 GB GPU, including the 1.3B model, with no rental costs.** Next, focus on C using more diverse fresh training data, multiple calibration/training seeds, another model, and downstream tasks. Do not keep repeating a small training set merely until favorable numbers appear.
A 24 GB GPU would be more suitable for a broader OPT-350M recovery comparison. Fix the token budget, controls, and rental spending limit before arranging it. No compute purchase or rental commitment has been made.
This screening made concrete progress: it ruled out two overly optimistic hypotheses, measured hardware constraints, and tested the most promising quality finding on independent text. It is not yet a fully validated paper demonstrating success on every objective.

[Research decision and follow-up validation conditions](ProposalC_Directions_Research_Decision.md) | [All development results](validation/DIRECTIONS_SCREEN_REPORT.md) | [Fresh-text confirmation](validation/DIRECTIONS_CONFIRMATION_REPORT.md) | [Matched hardware-budget comparison](validation/DIRECTION_C_COST_REPORT.md)

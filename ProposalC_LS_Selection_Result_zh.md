# CC: Choosing survivors using post-compensation error

Conclusion: both budgets passed the predefined fresh-text comparison, with consistent improvement across both calibration seeds. The improvement must be considered alongside its magnitude and offline processing cost.

Eight full-model experiments are complete: OPT-125M, two tile budgets, two calibration seeds, and two selection methods. Both methods use identical groups, budgets, and LS compensation, with no recovery training.

The new method tries replacing the retained input within a group, computes the error after refitting the entire output row, and accepts the replacement only if error decreases. It checks at most 64 groups per output row; this is a bounded search, not a global optimum.

| Retained decoder linear tiles | Relative PPL change on fresh held-out text | Adjusted confidence interval | Both seeds improve and interval passes |
|---|---:|---|---|
| 87.5% | -0.43% | [-0.59%, -0.31%] | Yes |
| 75.0% | -1.29% | [-1.47%, -1.13%] | Yes |

Negative values mean lower PPL and better quality. The intervals use paired resampling of 64 fresh documents and adjustment for the two budgets. They do not characterize all future seeds or other models.

This comparison tests whether selection based on post-compensation error improves on scoring followed by compensation. It does not independently establish novelty, superiority to channel pruning at matched cost, satisfaction of all original quality gates, or measured hardware acceleration.

The cost is slower offline compression; inference uses the same number of weight slots and selectors. No GPU was rented. The times below start from cached calibration statistics and groups and exclude the initial preparation shared by both methods.

- 87.5% budget: the original method averages 19 seconds, and the new method 5.5 minutes.
- 75.0% budget: the original method averages 35 seconds, and the new method 12.9 minutes.

[Full report](validation/LS_SELECTION_REPORT.md) | [Raw results](validation/results/ls_selection.jsonl) | [Experimental protocol](validation/LS_SELECTION_PROTOCOL.md) | [Figure](validation/figures/ls_selection/comparison.pdf)

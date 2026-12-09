# LS-aware CC survivor-selection experiment

Question: does choosing each pair's survivor using the *post-compensation*
whole-row error improve a fixed CC representation over score selection + LS?

This is a prospective, bounded OPT-125M comparison. Nothing in this experiment
establishes algorithmic novelty: constrained LS, inverse-Hessian pruning and
coordinate exchange are established ideas.

## Fixed comparison

- Two decoder linear tile-work budgets: 87.5% and 75% (4536 and 3888 of 5184).
  Including the unchanged vocabulary head, these are 6894 and 6246 of 7542
  static linear tiles. These are not latency measurements.
- Calibration seeds 0 and 1, the cached dense-prefix activations of 128 C4
  sequences each. Existing RIA pairs and sensitivity-based layer allocations
  are frozen identically between methods. No regrouping or reallocation.
- `score_ls`: existing Wanda-score survivor choice, then exact anchored LS.
- `select_ls`: initialize from the same mask, shortlist 64 pairs per output
  row with a cheap fixed-other-coefficients score, then consider them in that
  frozen order. For each proposal compute the exact minimum anchored LS loss
  before/after swapping that pair, conditional on all other group choices.
  Refit all retained coefficients implicitly via Schur updates. One pass.
- Acceptance requires a relative anchored-loss reduction of at least 1e-6.
  Damping is 0.01 times mean input second-moment diagonal, for both methods.
  Each completed pass is independently refactored. Numerical regressions are
  rolled back per output row and counted. Final weights use the same exact
  dual LS solver and FP16 deployment precision in both arms.
- Shortlist truncation makes this a bounded heuristic, not exhaustive or
  globally optimal support selection. Unregularized reconstruction loss,
  regularized loss and language-model quality are separately measured.
- No gradient training, labels, recovery updates, graph slicing or producer
  compaction. Both arms retain identical groups, weight slots and selector
  storage. Static selector *values* change but selector hardware size does not.
- Local RTX 3060 Laptop 6 GB, serial jobs, batch 32 rows. Resource choice was
  selected from a real-layer runtime pilot, not task-quality outcomes.

## Outcomes and decision

All eight configurations run: two methods x two budgets x two seeds. WikiText-2
validation and the previously used 64-document C4 set remain development
evidence. A new 64-document C4 sample is reserved before full-model evaluation,
excluding known calibration, recovery and prior evaluation document IDs and
exact full-text hashes. This is not a semantic-near-duplicate or pretraining
exclusion audit. Use one independent 2048-token window per document.

Primary comparison: per-budget paired fresh-document NLL differences averaged
over the two fixed calibration pipelines. Report exp(mean NLL difference),
per-seed PPL ratios and 20,000 paired document bootstrap resamples. Use
two-sided 97.5% intervals for the two budgets (Bonferroni family-wise 95%
target). A positive budget requires its interval upper endpoint below 1 and
both seed point ratios below 1. Every declared budget and failure is reported;
there is no stopping at the best seed or choosing a different search setting.

Also report calibration loss, changed selections, offline compression time,
memory and unchanged representation costs. Bootstrap uncertainty is
conditional on these pipelines and sampled C4 documents; it does not cover
future seeds, model families, novelty or physical speedup. A positive local
comparison does not establish dominance over SparseGPT, strong structured
pruning, or a usable overall compression/quality frontier.

Run:

```powershell
.\.venv-validation\Scripts\python.exe -m pytest tests/test_ls_selection.py tests/test_dual_ls.py -q
.\.venv-validation\Scripts\python.exe -X utf8 validation/prepare_ls_selection.py
.\.venv-validation\Scripts\python.exe -X utf8 -u validation/run_ls_selection_suite.py
.\.venv-validation\Scripts\python.exe -X utf8 validation/summarize_ls_selection.py
```

The launch manifest freezes source/asset hashes and literal allocations.
Result ledgers append; prior research, reports and slides are preserved.

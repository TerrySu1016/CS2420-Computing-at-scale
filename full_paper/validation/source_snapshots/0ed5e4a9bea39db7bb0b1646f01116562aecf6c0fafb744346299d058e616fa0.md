# SliceGPT upstream-default calibration control

Declared 2026-11-10 before this experiment. This control addresses the earlier
use of a common C4 calibration protocol instead of the upstream CLI defaults.
It is not a claimed reproduction of every published SliceGPT table.

Use the pinned upstream revision in [slice_revision.json](slice_revision.json)
and its unmodified `data_utils.prepare_dataloader`: WikiText-2 **train**, seed
42, 128 samples, maximum length 2048, fixed-length concatenation, batch 16,
random final orientation, FP16. The vendored CLI declares these defaults.
Use local pinned data/model assets, with no validation/test calibration.

Evaluate two fixed residual widths: 768 (function-preservation control) and
512 (the largest previously measured 128-column execution step below the CC
area-adjusted linear-work budget). Include residual shortcut matrices, output
head, and any additional projection in the cost inventory. The 512 choice
comes from shape accounting, not a new quality search.

The unsliced 768 control must stay within 1% of original dense PPL on both
existing development datasets. If it fails, diagnose before interpreting the
512 result. Use unchanged 2048-token full-window evaluation. Retain all
results and an initial sliced checkpoint for possible *equal-budget* recovery.
No training occurs in this calibration-control experiment. A recovered CC
endpoint must not be advertised as beating an unrecovered SliceGPT fairly.

This control cannot by itself complete the paper baseline requirement: a
recovery comparison must also assign SliceGPT the same data, targets and
updates, and disclose its trainable shortcuts and transformed architecture.

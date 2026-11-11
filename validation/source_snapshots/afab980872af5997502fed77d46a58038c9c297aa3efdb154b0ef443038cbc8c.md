# Matched-text context-length recovery control

Declared 2026-11-10 after the CC teacher-KL trajectory reached WT 32.14610
and C4 25.20595 at 4M input tokens, still failing the +10% WT gate. The
existing four-arm teacher study and stronger head/Slice controls must finish.
This follow-up tests a different limitation, not a new compression algorithm.

## Data and causal comparison

Reserve 2,048 new C4 documents with a 2,048-token window each, seed 242130,
excluding every known recovery, calibration and evaluation document ID and
exact text hash, including the unopened confirmation and calibration seeds
5/6/7. Save one ordered tensor. The long-context arm consumes each full window;
the short-context arm consumes its four consecutive 512-token segments.
Both arms therefore see exactly the same token values in the same order.
The new corpus differs from earlier runs, so use the new short-context control
when attributing an effect to context length.

Each update consumes two full documents, 4,096 input tokens. To match actual
prediction targets, the long arm excludes losses at the three internal
512-token boundaries (logit positions 511, 1023, 1535). Its remaining targets
are exactly those scored by the four short segments: 2 x 4 x 511 = 4,088
targets per update. Long-context attention and absolute positions remain
different by design. Both teacher and student use the selected context.

Use all-vocabulary forward KL at temperature 1, computed in token chunks to
bound temporary memory. Verify objective and gradient agreement with the
un-chunked formula on deterministic test tensors. This is ordinary distillation.

## Fixed pilot and branching rule

- OPT-125M, original cheap-OBS/LS CC initializer and compression seed 0.
- Two trajectories, contexts 512 and 2048, each finishing 256 and 1024 updates
  (1M and 4M input tokens). Do not initialize from a previously recovered model.
- Retained decoder linear weights only, fixed masks; no dropout; AdamW LR
  1e-5, 16-update warmup, weight decay zero, clip norm 1, FP32 trainable
  parameters and FP16 deployment. Training seed 242065. Same initialization
  and frozen-parameter/mask/update checks as the teacher study.
- Short context: microbatch 2, accumulation 4. Long context: microbatch 1,
  accumulation 2. The examples, input tokens and prediction targets per update
  are identical; attention FLOPs and measured training time are not identical.
- Run an eight-update long-context resource probe without any PPL evaluation
  before freezing the pilot launch. Preserve a memory failure and amend the
  resource protocol before changing optimizer placement or microbatching.
- Choose the earliest endpoint where either pilot is within +10% of the fixed
  dense reference on **both** development sets. If both contexts pass there,
  choose the lower geometric-mean PPL. A >=1% geometric-mean improvement of
  long over short is the separate descriptive context-effect criterion.
- Only a quality-passing pilot triggers matching-context recovery of all
  four controls: graph-fine, graph-KL allocation, coupled head/FFN and SliceGPT.
  Use the same text, targets and update budget. No baseline-superiority claim
  is permitted before those controls finish. If neither pilot passes, close
  this bounded context test without calling all recovery methods impossible.

The original +2% improvement against the strongest graph control and the
independent main-result gates remain unchanged. No fresh confirmation is
opened by this pilot. Hardware schedule and input-service costs do not shrink
merely because recovery improves PPL. Report teacher and training costs.

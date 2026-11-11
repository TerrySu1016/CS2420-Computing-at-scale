# Equal recovery for the coupled head/FFN baseline

Declared 2026-11-10 before the head/FFN baseline and teacher-recovery outcomes.
The stronger graph baseline must receive the same teacher recovery as CC.

- Use the immutable endpoint produced by [the head/FFN protocol](HEAD_FFN_BASELINE_PROTOCOL.md).
- Restore physically compact linear operators and per-layer attention head
  counts, including their cached-decoding behavior. The original model supplies
  unchanged parameters outside decoder blocks; hash these assets.
- Invoke the exact [teacher-recovery engine](run_teacher_recovery.py) with
  a separate launch, ledger and initializer. Its optimizer, no-dropout setting,
  teacher, training seed, unique data, 1M/4M checkpoints, precision, gradient
  accumulation and evaluation are unchanged. All remaining decoder linear
  weights are trainable; no pruned coordinate can regrow.
- Finish both checkpoints. The new baseline can invalidate an apparent CC
  advantage. Include it alongside both existing FFN baselines in every main
  claim; do not select which comparator to report after seeing its quality.
- A pure-CE candidate cannot be promoted using KL-trained controls as an
  equal-objective comparison. Additional matched CE graph runs would be needed.
- The 256-document confirmation remains unopened. This is still development.

The generic recovery loop accepts configurations only from its frozen launch;
the adapter changes the initializer and output paths, not the training loop.
Actual head counts affect QK/AV computation and KV capacity as well as static
linear work. A paper-level hardware comparison must include these differences.

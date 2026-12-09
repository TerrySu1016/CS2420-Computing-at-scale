# Distinguish token scoring, prefill and decode

Declared 2026-11-10 after the OPT-350M static-linear schedule frontier, before
this workload calculation. Prior schedule tables apply the vocabulary head to
every streamed token, which matches all-token language-model scoring. In
generation prefill, only the final prompt position needs the vocabulary head.
Decode also includes attention to an existing KV cache. These are different
workloads; do not label all-token scoring as optimized generation prefill.

Use the same existing three-seed +5%/+10% quality constraints and measured
grid. Examine prompt lengths 128/2048 and one-token decode with total attended
KV lengths 128/2048, at input bandwidth 64/128/256 words per cycle.

- Prefill: apply decoder linears to the entire prompt, apply the vocabulary
  head once, then include QK and AV matrix work for every layer and head.
- Decode: apply linears/head once and include QK and AV against the stated
  total key/value length, including the current token.
- Use the identical scalar-cycle, serial preload and ideal input-store
  contract for attention products. Keys are stationary weights for QK;
  transposed values are stationary weights for AV. Both are dynamic FP16
  operands loaded under the same word-rate contract.
- Prefill uses full square attention matrix products followed by causal
  masking. This is an explicitly unfused mapping, not an optimal triangular
  or FlashAttention implementation. Report that limitation.
- Count remaining heads and KV bytes. The current 350M FFN graph controls
  retain all heads; a head-pruned comparator would have additional savings.

Softmax, masking, normalization, activation, residual/bias work, SRAM ports,
memory banks and off-chip transfers are not implemented. The result is a
matrix-work execution estimate, not a full inference latency measurement.
With equal head counts, omitted common work would further dilute any positive
relative matrix-work saving. Small connected-macro area/clock measurements
still do not measure memory-system overhead or full-array cost.

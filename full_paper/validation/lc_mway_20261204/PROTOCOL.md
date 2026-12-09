# LC maximum group-size study (December 4, 2026)

Declared before observing any new group-size quality result.

## Question and representation

Does one-shot LC benefit from maximum group sizes 4 or 8 compared with the
existing fixed-scale two-column format, at identical allocated tile counts?

For a group of size g, offer g original inputs and all 2^(g-1) signed sums
whose first sign is positive. An arbitrary signed sum and its negation need
only one stream because the stored coefficient can change sign. Thus there
are 4, 12, and 136 candidates for sizes 2, 4, and 8. Singleton inputs pass
through unchanged. Partial groups of intermediate size are allowed to meet
the exact column budget. This is a specified higher-dimensional extension,
not a claim to have optimized every possible LC dictionary.

Every cell stores one FP16 coefficient and a direction code. All mixing
coefficients are fixed to +/-1; compare against c=1 LC, not against the
separately optimized shared-scale variant. Mixed streams are shared across
output rows. The encoded evaluator uses left-associated prefix sum/difference
generation with FP16 rounding at every addition and FP32 MAC accumulation.
At g=2 this is the original four-stream arithmetic.

## Fixed comparison protocol

- Start with OPT-125M, seed 0, 75% decoder-block tile retention, g=2/4/8.
- Follow with 87.5% retention on the same seed for all three settings.
- Reuse the dense calibration moments, original data, 128-column per-layer
  allocation, and existing size-specific RIA partitions where provenance
  matches. Otherwise run the existing RIA partitioner. Use partial_mway to
  select groups at the fixed budget. Larger groups are not assigned a new
  layer allocation advantage. Different group builders remain a confound
  and are explicitly recorded; this is not a pure representation-only test.
- Fit each LC representation with joint anchored LS. Score a candidate d
  using K=(G[group,group])^-1, G=(H+lambda I)^-1, and the optimal isolated
  group cost w'Kw-(w'Kd)^2/(d'Kd). Keep the standard damping 0.01 mean diag H.
- Use the existing two-column implementation exactly for the g=2 control.
- Also fit ordinary CC+LS within the exact same g=4/8 groups as a matched
  local control. Revert an output row to its CC fit only if the quantized
  LC calibration objective is worse. Record all fallback counts.
- Evaluate every configuration on all 122 WikiText-2 validation windows and
  all 64 document-disjoint C4 development sequences, with explicit encoded
  arithmetic. Keep raw per-window NLL and source/data/partition hashes.
  Expanded-weight evaluation is a separately labeled diagnostic.
- The gate remains <=10% PPL increase versus dense on both corpora. There is
  no gradient-based recovery or tuning on held-out losses. Never omit a
  completed unfavorable setting.

## Advancement and statistical scope

The seed-0 sweep is development screening. Expand a larger group to seeds
1/2 and OPT-350M only if it passes both quality gates and either improves
both corpus PPL values at the same budget, or motivates a cheaper dictionary
with a clear arithmetic/storage tradeoff. A result within bootstrap noise
is inconclusive. This criterion does not claim independent confirmation:
the existing evaluation pools remain reused development data.

Use paired block-bootstrap intervals (WikiText blocks of four, C4 documents,
5,000 resamples) for contrasts with g=2, conditional on the calibration seed.
Report both the total group-size histogram and realized compressed width.

## Cost boundary and resource limits

Record coefficient bits, minimum direction bits, input-index bits, candidate
counts, and prefix-precompute additions. An instantiated full prefix bank
needs 2^g-2 adds per group/token and g-1 dependent stages; codes need
ceil(log2(g+2^(g-1))) bits. These are analytical implementation counts,
not synthesized areas, measured energy, or array speedups. Existing g=2
array timings cannot be reused as g=4/8 hardware measurements. GPU runtime
is only an evaluation cost; it is not the target systolic-array performance.

Local RTX 3060 6GB is the initial execution device. GCP may be used after
credentials are restored; do not provision duplicate jobs. New large outputs
and caches go to C:/CCResearch/lc_mway_20261204 because D: is full. Preserve
all earlier papers, release ZIPs, and result ledgers.

# Whole-model development pilot for collision coding

Frozen after the full four-code candidate passed the six-layer gate. Its
rounded-forward NMSE ratios were 0.4161 and 0.3804 on OPT-125M and OPT-350M.
This pilot tests transmission of that local signal to language-model quality.
It does not establish novelty or physical efficiency.

## Fixed experiment

- OPT-125M and OPT-350M, all FC2 projections at four conceptual packed
  coefficients/MACs per eight inputs. All other model parameters stay dense.
- Dense baseline, exhaustive within-eight optimized 2:4 + one LS, and full
  four-code collision representation + one constrained LS.
- Reuse all seed-0 dense-input cached moments (128 x 2048), eta .01, FP32 fits
  and FP16 coefficients. No sequential calibration updates or gradient steps.
- Reuse prior endpoints for the six local probes only after matching source,
  model and moment identities. Fit the other layers exactly once per method.
- Coded forward explicitly constructs input sums/differences, rounds them to
  FP16, accumulates products in FP32 and casts the output to the original
  activation dtype. Bias is preserved. The PyTorch reference is NOT a fast
  compressed implementation; do not report its runtime as an inference speedup.
- Evaluation: first 16 full 2048-token WikiText-2 validation windows and first
  16 historical seed-38 C4 development documents. C4 is sampled from the pinned
  training shard; it is not official validation or a fresh confirmation set.
  Identical token hashes and window boundaries for all methods and models.
- Report FP32 cross-entropy, per-window NLL, PPL, all endpoint hashes, preparation
  time and paired bootstrap intervals (10,000 paired windows, seed 421).

## Fixed decisions

For a later larger-model SOFTWARE pilot, the coded method must on BOTH models
and BOTH datasets reduce the 2:4 control's excess NLL over dense by at least
30%, improve absolute mean NLL by at least .02 nats, and have PPL no more than
20% above dense. These are screening thresholds, not publication standards.
Also report separately whether it meets the project's tighter +10% PPL target.
No scale-law claim follows from two models or one calibration seed.

The baseline exhausts partitions only within eight inputs. Global RIA/Pool-Yu
permutation, official SparseGPT/ALPS, and applicable shape/gain/LUT compression
controls remain required before claiming method superiority. The candidate
has 16 lane-input endpoints versus the control's 12, and eight shared pre-adds
per eight inputs. Equal packed MACs and stored coefficients are not equal area.

The parallel budgeted layer screen is a separate experiment. Its outcome will
not change this pilot's algorithms or thresholds. No confirmation data, recovery
training, or cloud GPU is used by this pilot.

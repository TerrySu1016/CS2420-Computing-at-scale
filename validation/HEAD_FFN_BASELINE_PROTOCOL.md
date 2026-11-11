# Stronger graph baseline: coupled head and FFN removal

Declared 2026-11-10 before any full-model result from this baseline.
The current two graph controls prune coupled FFN channels. CC at 75% can also
alter attention projections, so a graph baseline with a head-pruning option
is a necessary additional challenge. This is established structural pruning
and resource allocation, not a proposed novel algorithm.

## Construction

- OPT-125M, the existing compression-calibration seed 0. Use its original
  128 x 2048 C4 moments and RIA data; no new evaluation text enters the design.
- Reuse the frozen per-layer FFN candidate table used for the stronger KL
  allocator, including its literal measured whole-model calibration KL.
  Verify the calibration and scoring-token hashes before reusing it.
- In each attention module, rank its twelve 64-dimensional heads by the sum
  of `out_proj_weight^2 * diag(H_out_input)` over the head's input columns.
  Construct nested alternatives removing 2, 4 or 6 least-scored heads.
- Delete corresponding Q/K/V rows and output-projection input columns. Fit
  the remaining output-projection weights by the same anchored row LS used
  in the other structural baselines. Retain original head dimension/scaling;
  update the actual module head count and width. Do not zero rows while
  continuing to charge a physically smaller module.
- Measure each single-block head intervention's `KL(dense || intervention)`
  on the same four calibration sequences as the cached FFN candidate table.
  Add its score to each candidate FFN score within that block. This additive
  proxy does not model their interaction; assess the assembled model separately.
- Dynamic programming chooses head count and FFN width per block under at
  most 4,008 decoder static-linear tiles, with 2,358 unchanged head tiles.
  Every original pure-FFN candidate remains feasible. Being no worse on this
  calibration proxy does not imply no worse held-out PPL.
- Save the assembled endpoint and evaluate the two existing development sets.
  Any later recovery comparison must use the same objective, data and updates
  as CC. A zero-training head baseline is not an equal-recovery comparator.

## Hardware and interpretation

Removing two heads saves 24 static-linear tiles per block on the 128-square
grid. Removing 256 FFN channels also saves 24 tiles. Count actual shapes and
the unchanged vocabulary head. Report the remaining heads per block, because
QK/AV computation and KV storage also shrink; the static-linear proxy omits
those additional savings and therefore is not complete hardware matching.

The construction test must match a separately masked dense-head reference for
full-sequence inference and cached next-token decoding. Preserve original
sources and candidate tables. The new result may invalidate the apparent
packing advantage; do not weaken or hide this comparator if that occurs.

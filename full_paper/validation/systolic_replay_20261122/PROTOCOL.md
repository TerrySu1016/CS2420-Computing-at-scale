# Systolic replay of ordinary Transformer column combining

This extension connects the completed DeiT experiment to a finite-bandwidth,
weight-stationary array model. It tests execution and conditional cycle counts;
it does not add training or assert a fabricated-device speedup.

## Fixed evidence and comparisons

Use the completed DeiT-Base dense endpoint and all eight compensated endpoints:
seeds 61 and 73, original whole-model static-MAC saving targets 5% and 10%,
ordinary pair CC plus LS and coupled channel pruning plus LS. Read the saved
weights, masks, groups, calibration activation samples and operator shapes.
Verify their recorded SHA256 identities. Do not search or change masks.

Compare all twelve FC1 and FC2 pairs. Credit channel pruning with smaller FC1
output dimensions and smaller FC2 input dimensions. CC changes FC2 only.
Attention, patch embedding, the classifier, nonlinearities and normalization
are outside the timing total. The budget labels refer to the original complete
model MAC accounting; the new cycle ratios refer only to the FFN projections.

## Array and cost contract

- One 128 by 128 array, stationary weights, one modeled MAC per PE per clock.
  Activations move vertically and partial sums horizontally, one hop per clock.
  Dense/channel mode has one candidate; CC mode supports two candidates and a
  static, independently programmable selector per PE. Equal PE count and an
  assumed equal clock do not mean equal silicon area or achieved frequency.
- Full 128 by 128 edge tiles are padded, including their weights and pipeline
  fill/drain. Padding inputs are generated as zeros, without external reads.
- Sweep 64, 128 and 256 activation words per clock for EVERY method. These are
  ideal independently banked on-chip input-service limits, not HBM bandwidth.
  No free reduction of CC input demand is assumed: both candidate values are
  supplied, including when all rows happen to choose the same value.
- Give every method separate 128-word partial-sum read and write interfaces.
  Fixed periodic token issue uses the smallest integer initiation interval
  whose explicit activation AND partial-sum calendars fit those interfaces.
  No aperiodic issue optimization, gather conflicts or inter-tile overlap.
- Model FP32 payloads. Cold execution transports each padded tile's weights
  and metadata through a 128-word, 32-bit configuration port, then spends 128
  clocks installing the stationary configuration, then executes the tile.
  Those three phases do not overlap. CC metadata includes one selector bit
  per physical PE, group arity flags, and explicit original-input indices.
  Channel weights are compacted offline; FC1 already emits compact channels,
  so the FC2 runtime does not gather the removed coordinates.
- Evaluate batch sizes 1 and 8: respectively 197 and 1576 tokens per layer.
  Reload weights for every row/column tile and every layer within each batch.
  Report cold cycles, compute cycles, payload and input/partial word counts.
- Account for matrix tile boundaries and all FC1/FC2 dimensions. Do not turn
  Python wall-clock time into accelerator latency or choose a clock frequency
  without physical timing evidence. Area, energy, real SRAM conflicts, DRAM,
  host traffic and end-to-end model runtime remain unmeasured.

## Verification

1. Test cost calendars against an independent event counter, including tails,
   port bottlenecks and the fact that CC still supplies both inputs.
2. Replay the first eight output rows and an eight-column window of
   every saved compressed FC2 layer in the existing clocked link simulator,
   on its four saved activation samples. Compare to an independent FP64 dot
   product of the exact saved FP32 values. This is a mapping check, not FP32
   bitwise arithmetic or an accuracy reassessment. CC starts its window at the
   first merged group (clamped to the last eight-column window); dense and
   channel controls use their first eight physical columns. This deterministic
   rule exercises a two-candidate column without tuning for quality or speed.
3. Replay the complete first FC2 projection of seed 61 at the 10% CC endpoint
   on four saved samples, through multiple row/column tiles and partial sums.
4. Drive the existing 8 by 4 FP16/FP32 HardFloat RTL with the first eight rows
   and the same eight-column window (two chained tiles) of layer zero for dense and
   every compressed endpoint. Check every result and forwarded word against
   the independent integer FMA oracle with Icarus Verilog. FP16 conversion is
   only an RTL smoke test; the FP32 classification results do not establish
   the classification accuracy of a converted model.

Preserve all outcomes, source identities, tool versions and logs. A passing
functional replay establishes executable mapping. Cycle improvement is only
conditional on this contract; a slowdown is a valid result. The RTL smoke test
does not validate the full 128 by 128 array's timing or memory implementation.

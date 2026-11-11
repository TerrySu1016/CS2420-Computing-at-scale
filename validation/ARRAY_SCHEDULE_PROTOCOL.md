# Executable weight-stationary schedule boundary

Declared before the cost sweep, 2026-11-10. This is a logical cycle/indexing
simulation and a serialized-service model, not measured processor performance.

The dataflow follows the weight-stationary orientation described by Kung,
McDanel and Zhang, ASPLOS 2019: weights are fixed, input candidate streams move
vertically, and partial sums move horizontally. Their implementation uses
bit-serial arithmetic; this study instead assumes one logical scalar MAC/link
advance per cycle. No bit-serial speed or area number is transferred to FP16.
[Primary paper](https://bradmcdanel.com/wp-content/uploads/2019/04/2019-asplos-kung-mcdanel-zhang.pdf).

## Contract

- 128 output rows by 128 physical columns. CC groups, selections, and weights
  come from the frozen cheap OBS seed-0 initializer; recovery cannot change
  this schedule because the mask/group assignment remains fixed.
- All candidates for a physical column arrive together. Group size is 1 or 2
  for the actual model; tests also exercise group size 4. Each PE chooses its
  own input and transmits every candidate upward, independently of that choice.
- Sample n is injected at physical column c at time n*II+c. An input advances
  one row and a partial sum advances one column per cycle. The simulator checks
  token identity at every multiply and the independent sparse-matmul result.
- A centralized ideal input store can supply arbitrary addresses, with no bank
  conflicts. It has B 16-bit words/cycle, swept at B=64/128/256. Choose the
  smallest *constant* II satisfying the exact finite-stream input calendar.
  This is a feasible periodic schedule, not proof of globally minimal cycles.
- Token stream lengths: 1, 16, 128, and 2048. Explicit fill/drain is included.
  Padding columns, nonlinear operations and dynamic attention are not claimed
  to be represented by a static-linear tile count.
- Weight service is 128 16-bit words/cycle. Charge tightly encoded selection
  and map bits on the same preload interface; arbitrary singleton permutations
  also require a map. Values and metadata load before execution in the main
  serial-preload scenario. Report an ideal double-buffer overlap bound too;
  its extra buffer area is unmeasured.
- No cross-tile activation caching or broadcast, no model-layer fusion, and no
  overlap of different matrices in the serial scenario. Apply these assumptions
  equally to graph, CC and dense. Actual activation-reuse systems may differ.
- Include the full vocabulary-head matrix; exclude embedding lookup and
  nonlinear/dynamic-attention work consistently. Report *linear schedule*
  cycles only, not end-to-end latency, throughput, power or energy.
- The prior 1.02105924 macro area ratio is a sensitivity parameter, not a full
  array area estimate. Candidate-lane pipeline registers, store ports, mapping,
  clock trees and routing still require a physical implementation.

## Comparisons and validation

Evaluate dense, the 75% cheap CC assignment, and both area-budget graph
allocations frozen in the diverse-recovery launch. All 72 decoder linear
operators and the vocabulary head must be represented. Inspect exact read
calendars rather than dividing aggregate input words by bandwidth.

First validate tiny randomized direct/mixed-group cases against independent
matrix multiplication, including short streams and limited bandwidth. Then
run the clocked simulator on deterministic 8-row/16-group subtiles of the
actual first-layer Q, K, output and FC2 weights. The full cost sweep uses the
same schedule equations; it does not simulate every full-model floating-point
operation. Preserve cases where additional input traffic removes the benefit.

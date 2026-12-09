# What the measured execution boundary does and does not establish

This is an interpretation of completed records, not a new experiment or a
change to a quality gate. The primary scalar hardware comparison used here is
cell-area times modeled cycles at a fixed clock period. Keep its two factors
visible; it is not a directly measured equal-area throughput or energy result.

## Quality must define the feasible set first

For method m, construction/recovery recipe r and dataset d, let Q(m,r,d) be
perplexity relative to the matched original dense model. A development recipe
is eligible only if every required dataset and every prescribed seed satisfies
Q <= 1.10. The baseline is the least-cost eligible structural recipe, with the
original dense model as a fallback. A superior score against an ineligible or
unnecessarily expensive baseline does not answer the main question.

For a new recovered recipe, the structural family includes equally recovered
FFN-only allocations, coupled head/FFN pruning and an eligible upstream
SliceGPT implementation. A head-pruned model changes dynamic attention and KV
storage, not just its linear projection shapes. OPT-350M uses post-LN and
512-wide embedding projections; OPT-125M uses pre-LN and 768-wide embeddings.
The comparison therefore tests transfer to a second model, not a causal
intervention on parameter count alone.

## The break-even equation

Decode length labels in the cost records are the total attended K/V length,
including the current token. They are not a cache of that length plus one.
The head/packing screen protocol used the imprecise word "existing"; its
explicit 128-length numerical convention and all costs remain unchanged.

For one specified workload and execution contract, define:

```
A0, C0 = direct baseline area and cycles
A1, C1 = CC platform area and cycles
epsilon = A1 / A0 - 1
J1 / J0 = (A1 / A0) * (C1 / C0)
CC has smaller area-times-cycles exactly when epsilon < C0 / C1 - 1.
```

With unequal clocks, multiply by t1/t0 and report both timing constraints.
The current repaired macros use the same 10 ns target. Their positive setup
slacks do not establish a separately optimized maximum clock frequency.

The corrected old OPT-350M development frontier gives at most 3.338% allowable
extra area across the tested K=1 workloads, taking the minimum allowance over
the three paired seeds. The repaired connected macro adds 3.8666%. Thus this
specific cross-scale sensitivity comparison fails the scalar cost test. It
does **not** say that neither design is ever useful: a designer with a strict
latency target and spare area might make a different tradeoff. It also does
not price power, memory or whole-chip integration.

An area-times-cycles gain is not automatically the same percentage of
equal-area throughput. The latter requires a realizable number of engines,
memory bandwidth and a scheduler that sustains their parallel use. Fractional
replication of a small macro is not a measured chip configuration.

Unmodeled common work has a quantifiable allowance. If both methods add the
same N cycles and a=A1/A0>1, the apparent gain survives only when:

```
N < (C0 - a*C1) / (a - 1).
```

A nonpositive right-hand side means no nonnegative common overhead can rescue
that scalar comparison. For a positive case, report this allowance rather
than silently assigning normalization, activation and softmax zero cost.
If structural pruning also reduces those operators, its additional benefit
must be counted; equal N is then an optimistic sensitivity for CC. This
equation does not substitute for implementing or measuring those operators.

## Why fewer packed columns need not reduce input work

For row tile r and packed group g, let U(r,g) be the original input columns
selected by at least one deployed nonzero weight in that tile. Under the
current service contract, without cross-row-tile multicast, each token needs
at least the sum of |U(r,g)| candidate words. Changing the numerical value of
a surviving nonzero weight does not remove its input requirement.

If W is serialized weight/metadata preload, L is that live input-word count,
B is the input words per clock and T is the number of tokens, then an
optimistic lower bound under **serial preload and execution** is:

```
C >= W + ceil(T * L / B).
```

This omits arithmetic and fill/drain latency and can only make CC look better.
The numerical audit further lower-bounds W using stored weight values alone,
omitting metadata and per-tile rounding as additional optimistic concessions.
All four audited CC teacher/CE endpoints have L=963,836 for the fixed layouts.
At T=2048, B=128, their audited lower bound is 16,220,672 linear-kernel cycles,
already above a feasible structural schedule of 15,468,996 cycles. This is a
fixed-layout service exclusion, not a same-quality whole-model theorem.

Overlap of preload and execution, input multicast, caching a group map across
row tiles, token-dependent zero compression or a different arithmetic/dataflow
contract changes the premises and needs a new executable model and costed
hardware. The current bound must not be applied to those designs unchanged.
In particular, OPT uses ReLU, so activation-zero suppression is conceivable;
it was not measured by counting weight-support occupancy. Dense and structural
baselines would need the same suppression option.

## What the new implementation studies isolate

- **Row-cluster broadcast:** preserve every row's independent survivor while
  sharing candidate propagation. This changes register placement, fanout and
  fill latency, not quality. Both direct and CC platforms receive K=4/8.
- **Candidate predecode:** share deterministic format conversion before each
  row's independent selector. This changes circuit sharing, not the number of
  candidates. The existing bank result is prior project evidence, not a new
  algorithm or a substitute for connected CTS/routing results.
- **Support sharing:** force adjacent rows to choose the same survivor. This
  changes the feasible weight mask and can lose quality. Its earlier poor
  results cannot be assigned to the lossless broadcast experiment.
- **Recovery:** change retained weights with a fixed mask. This can improve
  quality but must be charged as preprocessing and compared under equal data,
  objectives and updates. It is not no-retraining compression.

The first two studies may lower the measured area factor without changing
PPL. They still need the strongest eligible direct design as the denominator.
An 8-by-4 result used with a 128-by-128 schedule remains a scaling sensitivity,
even after timing closure; global-array routing has not been measured.

## Evidence

- [Corrected execution costs](STRONG_CONTROL_SCHEDULE_REPORT.md)
- [Connected area and timing](CONNECTED_TILE_REPORT.md)
- [Actual recovered-weight input recount](results/recovered_input_bound.json)
- [Shared-support occupancy](SELECTION_OCCUPANCY_REPORT.md)
- [Exact-cost head/packing screen](HEAD_PACKING_SCREEN_REPORT.md)
- [Main-result evidence gates](PAPER_MAIN_RESULT_GATES.md)

These equations are standard resource accounting and lower-bound reasoning.
The possible paper contribution is a reproducible, measured boundary for the
specified CC execution family, not ownership of the underlying algebra.

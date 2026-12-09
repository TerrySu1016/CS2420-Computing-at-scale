# A scheduler-independent bound within the declared service model

This is a constrained statement about the tested OPT-125M initializer and
the [array-schedule contract](ARRAY_SCHEDULE_PROTOCOL.md). It does not prove
that column combining is generally unprofitable, nor compare models at equal
quality. The two compared fixed layouts have different model quality.

## Statement

For each output-row tile, let U be the number of distinct input columns with
at least one nonzero deployed weight. Sum U over all row tiles and all modeled
linear matrices. Under the declared interface, each token must deliver those
inputs to the array, including for a packed representation. If input bandwidth
is B words/cycle, the input-service time is at least `ceil(T * U / B)` for T
tokens. This follows from counting required distinct words; it does not assume
a constant initiation interval, column order or a particular greedy scheduler.

The bound permits suppressing every unused candidate input. For the frozen
initializer, 1,540 of the 165,888 row-tile paired-group instances have a dead
candidate. The exact nonzero-weight audit leaves **U = 963,836 words/token**.
Thus dead-candidate suppression removes only about 0.16% of aggregate input
delivery; it cannot justify omitting all of the second input streams.

For the fixed packed-value format there are **102,309,888 stored weight
values**, including the vocabulary head. With serial weight loading at 128
16-bit words/cycle, an optimistic total lower bound is:

`ceil(T * 963836 / B) + ceil(102309888 / 128)`.

This drops all selection/map metadata, fill/drain, per-tile rounding and
arithmetic overhead. Weight and activation delivery are serial phases by
contract. If prefetching/overlap or another format is allowed, this particular
sum is no longer the relevant lower bound; input service alone still applies
unless the input-reuse/broadcast contract also changes.

## Numerical consequence

At T=2,048 and B=128, even this optimistic CC bound is **16,220,672 cycles**.
The graph control's constructed serial tile schedule is **15,468,996 cycles**.
Consequently, improving only CC's periodic input-admission schedule cannot
make this fixed layout faster in this specified model. At B=64 the same
bound exceeds the corresponding graph schedule too. At B=256 it does not;
the bound therefore does not exclude a speed advantage there.

These are logical linear-tile schedules. The concrete graph comparison shares
the schedule model's omissions: bias/nonlinear work, dynamic attention,
inter-tile partial-sum merge service, output buffering, banking and physical
timing are not measured. Untimed partial-sum handling is an assumption, not
an implemented complete-array interface. Actual full-matrix execution needs
that interface and its cost. The result must not be quoted as a physical
whole-model impossibility proof.

The live-input count is audited on the original FP16 initializer, not assumed
unchanged after gradient recovery. A final recovered endpoint must be checked
again before applying its exact numerical bound. Structural masks/groups stay
fixed; actual nonzero weights could in principle change.

## Reproduction

[Independent counting script](check_input_service_bound.py),
[audited per-matrix counts and bounds](results/input_service_bound.json), and
[the constructed periodic schedules](results/array_schedule.json).
The original snapshot and dense weight file are hashed. This bound does not
use model-quality labels or the sealed confirmation documents.

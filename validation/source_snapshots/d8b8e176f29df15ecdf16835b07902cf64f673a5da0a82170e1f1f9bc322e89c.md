# Input-recoding control for the selector-area screen

Declared before synthesizing this control and before any B/C/D quality results.
The strict shared-selector A pilot already showed a substantial quality loss.
Inspecting the circuit identified a separate implementation confound: the old
alpha>1 PE selects raw FP16 data and then recodes/widens the selected activation
separately per receiver. Its area penalty can include duplicated conversion
logic, not just the independent selector and its wires.

Test a raw-input register bank followed by one FP16-to-recoded-FP32 converter
per input lane, then independent per-row recoded-input selectors. Keep weights,
partial sums, arithmetic, rounding, reset and two-register latency identical.
For a deterministic conversion f, f(x[selector]) equals f(x)[selector] for
every raw bit pattern. This moves conversion across selection; it neither
shares the selector nor changes the model mask. It is a circuit implementation
control, not a newly discovered algebraic identity or sparse format.

Two 32-receiver cases: alpha=1 and alpha=2, both k=1. Use the same 2,112-cycle
directed/random vectors with independent selectors and the independent FMA
reference in both RTL and mapped-cell simulation. Verify the same flop counts.
Use Nangate45 and the same 10 ns target and exact floorplan dimensions as all
six original shared-selection cases. Do not resize this control to favor it.
Synthesis may overlap the numerical queue; mapped compilation uses one CPU job.

Report all eight raw areas and timing/electrical outcomes, including failures.
When selecting a cost profile, compare absolute cell areas on the common
floorplan. Use the least-area timing/electrically valid direct-input control
as the common denominator, so optimizing the baseline is allowed too. For
k=1, both valid independent-selection implementations are candidates. Larger
k retains the originally measured shared-selector implementation. All area
provisioning is global; masks and selector-bit accounting do not change.

These are placement/global-route screening results, not measured model speed,
energy or a memory schedule. Wider recoded internal wires may erase logic
savings, which is why physical measurement is required. Record the result
before deciding whether this is useful for D or the final hardware comparison.

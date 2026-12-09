# Common arithmetic mapping extension

Declared before any integrated physical area or timing result is available.
Historical 32-PE flattened synthesis took approximately 19 minutes per design;
the new design has 48 PEs and adds memories/control. To avoid mapping the same
HardFloat arithmetic 96 times, map one identical combinational FP16/FP32 FMA
module at the same 10 ns target and reuse its technology-mapped gates in both
dense and CC designs. Input selectors, all registers, activation/psum banks,
controllers and interconnect remain outside that shared arithmetic boundary.

The FMA module has exactly the same HardFloat conversion/FMA/rounding sequence
as the functional RTL. Only its module boundary changes. Synthesize all other
logic with that boundary blackboxed, replace the black box with the saved
mapped FMA, flatten, and assert that no unresolved cells remain. This prevents
cross-boundary arithmetic optimization for both designs; it is not a claim of
globally optimal synthesis. Physical placement/CTS/routing sees every gate.
Mapped-netlist simulation must pass every original 72-case vector.

The first driver retains all RTL logs and is interrupted when RTL finishes,
before any completed integrated synthesis result. Its interruption is retained
as an execution event, not a hardware failure. The continuation verifies and
reuses completed RTL evidence rather than re-running it. The original eight
smoke cases, first compile failure, and subsequent 72-case RTL run are retained.
No workload, cycle definition, array dimensions, target clock, die-sizing rule,
technology library, physical constraints or quality endpoint changes.

Physical attempts may run concurrently in separate directories, with two
OpenROAD threads per design. Host runtime is not a performance measurement.
Mapped-netlist compilation uses four CPU workers and an unoptimized C++ build;
the circuit's logical clock schedule is unchanged by simulator build flags.

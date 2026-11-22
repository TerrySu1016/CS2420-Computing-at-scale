# Mapped-simulator compiler continuation

The explicit-driver attempt preserves its own bounded C++ compilation result.
If its 128-row mapped-simulator compilation exceeds the 900-second limit,
continue only after that attempt records failure. Compile the generated mapped
simulator with make `OPT_FAST=-O0 OPT_SLOW=-O0` instead of the default C++
optimization. This affects simulator build/runtime, not synthesized gates,
the circuit, oracle vectors, clock, physical flow or experiment outcomes.

Archive the prior runner under its content hash. Preserve the failed attempt.
Reuse the three completed 16-row records after checking mapped/physical netlist,
vector and mapped-log hashes. Reuse a completed 128-row synthesis when available,
but repeat its RTL and mapped simulation with the same 768 vectors. Start
previously unattempted cases normally. Retain the per-command 900-second limit;
incomplete simulation still cannot pass a functional gate.

This is an execution continuation, not a relaxation of scientific criteria.

# Final-netlist functional check for the chain frontend

Declared 2026-11-21 after all 128-row synthesized netlists passed, while the
physical flow was still completing. This checks each final OpenROAD netlist,
including inserted repair buffers, against the same independent 300-cycle
deletion oracle. Check all six designs: 16/128 rows and direct/flags/index.
No design or synthesis constraint is changed based on its area outcome.

Use the already generated Nangate45 cell models, pinned physical-netlist
hashes, and the same testbench generator. Verilator `--binary --timing` builds
with two jobs, output splitting and C++ `-O0` to avoid lengthy optimization of
the simulation program. Compiler settings affect verification time only;
they do not change synthesis, layout, hardware timing or test vectors.
Require the explicit `PASS 300 cycles` marker, not only a zero return code.

Save source, input and log hashes, testbenches, compile logs and pass/fail for
every design. Retain any failed check. This is zero-delay functional simulation
of final connectivity, not SDF timing, CTS, hold closure or an exhaustive proof.
Keep those limitations in the report even if every functional check passes.

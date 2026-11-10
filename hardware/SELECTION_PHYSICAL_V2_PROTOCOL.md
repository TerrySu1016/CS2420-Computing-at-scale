# Signal-route-only refinement of the eight selection controls

Declared before any completed physical result from the eight new 32-receiver
circuits. The first original direct-input placement reached global routing,
reported the unbuffered ideal clock's 2,577 terminals, and continued for many
minutes without a completed route or timing/area result. This does not establish
the exact runtime bottleneck or a hardware failure. Its partial log is retained.

The declared experiment already excludes clock-tree synthesis and uses an ideal
clock. Make that boundary explicit in routing too: skip only the unbuffered
`clk` net. Before routing, assert that the only net exceeding the chosen fanout
cutoff of 2,500 terminals is exactly `clk`. Apply the same cutoff to incremental
routing and verify the invariant again after data-path repair.

All eight circuits use this identical flow. Keep the same 146 by 4,424 um
rectangle, 10 ns clock, uncertainty, input/output delays, driving/load cells,
placement settings, data-path slew/capacitance repair, routing layers and
congestion settings. Reuse the already validated, unchanged mapped netlists.
No circuit, sparse mask, model-quality result or quality threshold changes.

Clock buffering, physical clock wires, skew and their area/congestion effects
are now explicitly unmeasured, as are CTS, hold closure, detailed route, power,
SRAM, array-level input delivery and actual model speedup. This is a data-path
macro screen with ideal clock assumptions, not a complete chip PPA result.

The original first physical invocation is recorded as a cancelled execution
refinement, not an unfavorable measured result. The new physical launch pins
the driver, generated flow, this protocol, both logic launches and all eight
mapped-netlist hashes before running the first physical case.

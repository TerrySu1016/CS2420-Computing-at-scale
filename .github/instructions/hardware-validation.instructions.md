---
description: Preserve trustworthy hardware simulation evidence and diagnose vector-driver failures.
applyTo: 'hardware/**'
---

When driving a DUT from `$fscanf`, read vector fields into temporary variables
and explicitly assign DUT inputs before the active clock edge (for example,
`$fscanf(fd, "%h", next_rst); rst = next_rst; #5; clk = 1;`). In the collision
frontend study, direct reads into DUT inputs passed RTL simulation but failed
the Verilator mapped test at a repeated reset; explicit assignments passed
the identical 768-cycle vectors and mapped netlist. Retain both failing and
corrected records, including completion markers, before using physical costs;
this observation is not a general claim that every direct-read driver fails.
See the [recorded continuation](../../hardware/COLLISION_FRONTEND_CONTINUATION.md).

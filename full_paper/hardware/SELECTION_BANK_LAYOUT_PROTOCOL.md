# Common wider bank layout after the tall direct baseline failed

The 32-receiver direct-input control failed global routing with GRT-0116
(congestion) in the 146 by 4,424 um reference rectangle. This was a completed
route-feasibility failure, not a valid area/timing measurement. The failed
record and log are retained. No packed-circuit physical result was available
when this change was declared, and D model-quality evaluation had not begun.

Use a common aspect-eight bank rectangle for all eight unchanged mapped
circuits. With the same nominal 25% synthesis-area density rule, its dimensions
are 284 by 2,216 um. Cells remain free to move; no per-PE fences impose a
physical systolic column. This is a wider receiver-bank macro experiment.
It does not prove that the failed tall column or a complete array can route.

All electrical, clock, placement, routing-layer, congestion-iteration and
repair settings remain those of the frozen signal-route-only flow. The only
physical change is the common rectangle's dimensions. Keep the 10 ns target,
and assert that only the ideal clock net is skipped by routing. Physical
clock wires, clock-tree cost, hold closure, detailed route/DRC, power, SRAM,
gather scheduling and full-array performance remain unmeasured.

Run up to two independent cases concurrently, each retaining two OpenROAD
threads. Pin the shared flow, rectangle, executor, this protocol, original
logic launches and mapped-netlist hashes before the first new physical case.
Every feasible area comparison uses the strongest valid direct baseline from
the same wider rectangle; no result from the failed tall layout is substituted.

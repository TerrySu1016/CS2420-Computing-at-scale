# Input frontend measurement protocol

This experiment isolates registered input broadcast and lane selection. A 16-bit word can carry an FP16 bit pattern; the circuit does **not** implement floating-point multiplication or accumulation. Results cannot alone establish full-PE overhead, system frequency or acceleration.

- Alpha = 1 (direct broadcast baseline), 2, 4, 8; receivers = 1, 16, 128.
- Identical registered interface, synchronous reset and per-receiver enable. Independent enables preserve receiver state and prevent synthesis from collapsing baseline receiver registers. Alpha > 1 adds a registered selector per receiver and alpha registered source words. All selector inputs remain dynamic.
- Every configuration runs 300-cycle RTL and mapped-cell simulations with deterministic random data/enables, all selector lanes and periodic resets. Check mapped FF count against the interface/state formula.
- Yosys synthesis and ABC mapping target 5 ns. Nangate45 typical-corner open predictive library pinned in the asset manifest. No foundry signoff claim.
- OpenROAD: same square die for all alpha at each receiver count, density target 0.30, fixed pin layers, 0.1 ns I/O delays, BUF_X1 input drivers, 5 fF output loads, 50 ps clock uncertainty. Global placement, electrical repair, detailed placement, global routing and global-route parasitic estimation. Ideal clock: no clock-tree synthesis, detailed routing, DRC closure, extracted signoff RC or power characterization.
- Two threads. Record cell area, full timing paths, worst slack, route logs, cell counts, and tool/library/source versions. A failed timing/congestion/functional run remains a failed configuration; do not replace it silently with synthesis-only estimates.
- Fixed floorplan deliberately exposes increased input fanout and lane count. It is a generic digital distribution implementation, not a reconstruction of the professor's CNN array. Actual systolic input scheduling, inter-column network and whole-chip clock are separate unresolved constraints.

Whole-accelerator analysis must charge provisioned frontend area even on channel-pruned layers; mux bypass does not remove hardware. Report both equal-area and equal-frequency assumptions when a real MAC baseline is available. Until then, report absolute frontend area and the MAC-area/clock-overhead break-even conditions.

## Pilot correction

The preserved `hardware_frontend` directory contains pilot runs. Alpha 8 / one receiver did not fit the initial pin-only floorplan, and the pilot load was 0.005 fF because Liberty uses fF, not pF. Pilot results are excluded. Version 2 in `hardware_frontend_v2` uses an area-and-pin constrained identical floorplan for all alpha at each receiver count, an actual 5 fF load, and post-global-route electrical repair. Logs retain any residual violations. No claims of DRC or full-chip timing closure follow from this flow.

Icarus mapped simulation at 128 receivers stalled before advancing to the first reported cycle; the debug attempt timed out after 20 seconds and the long attempt was stopped. These are tool failures, not functional passes. For 128 receivers, compile the same gate netlist and independent testbench with Verilator and execute all 300 cycles. Completed smaller Icarus cases are retained. A Liberty-aware structural check is also applied so mapped output pins have known directions.

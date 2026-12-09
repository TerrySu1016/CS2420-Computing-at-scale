# Mapped alpha-1 simulation failure: resolved diagnostic

The complete, unchanged v2 alpha-1 mapped netlist passes Icarus simulation:
495 cycles, 1,224 FP32 results and 612 forwarded FP16 words agree bit for bit
with the independent vectors. The original testbench and generated cell models
were used. This is a mapped simulation check, not a physical timing check.

The original Verilator binary failed at cycle 12 because its generated runtime
code did not recompute the shared reset/configuration expression after the
testbench wrote those inputs through `$fscanf`. The exact three-cell valid
cone alone passes in both simulators. The explicit-assignment testbench in
the v3 flow restores runtime assignments of this shared expression in generated
C++; complete v3 simulation remains a separate check and is not assumed to
pass merely because the generated code changed.

No RTL, mapped gate, expected result, clock edge or input vector was modified
to obtain the independent Icarus pass. The failed original run remains part
of the record. The v3 simulation extension is a tool/testbench workaround,
not an improvement to the compression algorithm or circuit area.

- [Original v2 failure](../validation/results/ws_tile_v2/a1/record.json)
- [Three-cell diagnostic](../validation/results/ws_tile_gate_diagnostic/record.json)
- [Independent complete mapped simulation](../validation/results/ws_tile_gate_crosscheck/record.json)
- [Complete mapped simulation output](../validation/results/ws_tile_gate_crosscheck/simulate.log)
- [Explicit-driver extension](WS_TILE_SIMULATION_EXTENSION.md)

# Connected-tile synthesis adapter correction

The first alpha-1 RTL run passed all 1,224 fused outputs and 612 forwarded
activation words. Yosys then derived a parameterized top-level module name
during hierarchy elaboration and rejected the following synthesis command's
original top name. No synthesis area or timing result was obtained.

The original [attempt](../validation/results/ws_tile/a1/record.json), logs,
source snapshots and vectors are preserved. The second runner adds only
`rename -top fp16_ws_tile` after elaboration, and writes to a new directory.
The RTL, oracle, topology, alpha cases, physical constraints and quality
criteria are unchanged. This is a tool-flow correction, not a circuit search.

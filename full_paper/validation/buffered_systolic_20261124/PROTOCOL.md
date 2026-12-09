# Integrated buffered systolic latency measurement

Declared before executing this continuation. The GPU campaign measures model
quality; it does not measure our CC array's speed. This experiment measures
clocked execution and estimates routed timing of an integrated, small macro.
It makes no promise of a speedup or of fabricated-hardware performance.

## Fixed hardware

Compare dense and three-of-four CC at equal 4 x 12 FP16/FP32 PE count. Both
receive exactly one indexed FP16 source word per accepted cycle. Include the
group-index table, source request/fill controller, 32-token activation banks,
synchronous bank reads, token/row/column schedule, local candidate delays,
vertical links, horizontal accumulation, partial-sum banks and writeback.
Dense uses 12 banks; CC uses 16. Synthesis may remove unused dense storage;
report the difference. The source memory beyond the single-word request
interface is not implemented. One source response per cycle is an explicit
service assumption, and a stalled-response control is also exercised.

The inputs are not freely prepermuted. Each original logical index is installed
through the map port, and each value is requested and transferred through the
same finite source port. Charge map installation, weight/selector installation,
buffer filling, pipeline drain, and inter-tile control. The testbench supplies
tile descriptors, weights and source responses; an outer full-model sequencer,
DRAM controller, host and complete accelerator memory hierarchy are excluded.

## Functional workloads

Use frozen OPT-1.3B one-shot CC endpoints, calibration seeds 23/37, layers
0/11/23. Verify source file and tensor hashes. For each, select four output rows
and the first twelve learned groups (48 original inputs). Dense executes all
48 positions of the same compensated sparse matrix across four tiles; CC
executes the 36 kept coefficients across three tiles. Thus both paths compute
the same function, and dense cannot take advantage of masked zeros. Model
quality relative to original dense weights is separate, inherited GPU evidence.

Sweep 1/8/32 tokens and issue intervals 1/2. Include nonzero incoming partial
sums, reconfiguration, and periodic source-response stalls. An independent exact
FP16 x FP16 + FP32 integer oracle checks every active tile output and final
stored partial sum. Assert observed compute cycles against the fixed schedule,
verify all requested indices, and count each load, accepted source word,
stall, map/weight cycle and total active workload cycle. Padding is unnecessary
at this 12-column geometry. Retain every dense/CC comparison, including losses.

The testbench also charges N clocks for initial partial-sum installation and
N clocks for final four-word-wide result readout. A reset precedes each paired
case and is recorded outside the active-workload count. Debug-port comparisons
between tiles settle combinationally without advancing the clock; they are
verification operations, not data transfers in the execution schedule. The
external source replies to the currently registered index before the next
edge; the stalled control suppresses every fourth source service opportunity,
using one global service counter across all tiles. Thus dense and CC receive
the same 48N accepted words and the same number of source stalls. Each tile's
run segment includes its start and completion/writeback clocks and lasts
(N-1)*II + 18 clocks. These definitions were checked on eight smoke cases
before running the full 72-case sweep. The first smoke compile used a reserved
SystemVerilog block name; its failed log is retained, and only that name was
changed before the successful second smoke run.

## Timing and area

Use unmodified Berkeley HardFloat arithmetic and the same pinned Nangate45
typical library for both circuits. Synthesis target: 10 ns. Common square die
size is set from the larger mapped cell area at 25% utilization. Identical
input/output constraints, placement settings, clock-tree synthesis, and global
routing parasitic estimates. Preserve setup/hold violations and routing failures.
Check functional RTL and mapped netlists against the same vectors.

Only if both integrated designs meet the common 10 ns target can measured
cycles be converted to latency at that common clock. Also report a clearly
labeled timing sensitivity using each design's estimated setup-limited period;
do not call it measured maximum frequency. Report cell area and latency-area
product, which is not a substitute for designing a genuinely equal-area array.
Do not transfer a 48-PE timing ratio unchanged to a 128 x 128 array.

This run is FP16. Qwen BF16 quality results cannot be relabeled as an FP16
hardware-arithmetic validation. Full-model quality under the hardware reduction
order, BF16 circuit validation, detailed routing, signoff timing, power, FPGA
and silicon measurements remain separate tasks.

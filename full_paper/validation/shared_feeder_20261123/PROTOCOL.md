# Shared candidate delivery continuation

Frozen before executing this continuation. This is an engineering test of
conventional one-shot CC, not a claim of a new pruning algorithm. No gradients,
weight changes, grouping changes, or new quality evaluations are introduced.

The existing independent two-choice lanes read six words per three-of-four
group. The new frontend reads the four original words once and delays each
overlapping pair by its physical lane offset. The vertical two-candidate PE
links and per-row selectors are unchanged. A seven-of-eight variant reads eight
words rather than fourteen. Delay registers and valid bits are charged; SRAM
banks, crossbar routing, complete chip area, clock closure and power are not
claimed. The frontend does not make arbitrary indexed memory reads free.

1. Verify source and saved endpoint hashes after the D-drive restoration.
2. Replay actual FP16 weights from both frozen OPT-1.3B seeds, all 24 layers,
   first eight output rows and first two learned groups, on an 8 x 8 connected
   FP16/FP32 RTL tile. Include padding, nonzero initial sums, and issue intervals
   1, 2, and 3 across the fixed cases. Synthetic FP16 inputs isolate mapping.
3. Check seven-of-eight with synthetic exhaustive deletion positions. These are
   functional controls, not measured seven-of-eight model quality.
4. Compare the feeder outputs every active cycle against the independent old
   two-candidate input trace, and every tile result against the exact integer
   FP16 multiply / FP32 accumulate oracle. Any mismatch fails validation.
5. Sweep six existing development model records with dense, RIA and Wanda
   three-of-four CC. Arrays are 64/128/256 square; input service is 0.5/1/1.5/2
   times the column count; token workloads are 1/128/2048. Retain both old and
   shared layouts, all slowdowns, and full source hashes. Loading, group maps,
   weight precision and partial-sum service match the previous model. Total:
   1,080 unique method/layout/model/workload records, including dense once.
6. Synthesize the standalone 128-column feeder for Q=4 and Q=8 using Yosys and
   the existing Nangate45 typical library. Preserve logs and netlist hashes.
   This is extra frontend cell area, not full-array physical timing or silicon.

PPL is inherited from prior GPU dense-GEMM evaluation. This does not measure
whole-model PPL under the hardware arithmetic. BF16 models receive word-level
cycle estimates only; their arithmetic is not validated by the FP16 RTL.

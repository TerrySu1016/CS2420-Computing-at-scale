# Clocked accumulation across matrix tiles

The scheduler now has a separately verified extension with explicit partial-sum
read/write interfaces. It propagates token identifiers through the vertical
candidate links and horizontal accumulator links, carries partial sums between
column tiles, handles multiple output-row tiles, and initializes bias exactly
once. The original frozen schedule code and cost sweep remain unchanged.

Two targeted tests passed: an independent matrix-product oracle across row
and column tiles with bias and restricted partial-sum ports, and an FP16-value /
FP32-accumulator path. Four additional checks used actual first-block FC2
weights and selectors from the cheap CC initializer, with the complete 3,072
input-feature dimension.

| Weight submatrix | Tokens | Physical row/column tile | Accumulator | Relative L2 error | Maximum absolute error |
|---|---:|---|---|---:|---:|
| 136 x 3072 | 4 | 128 x 128 | FP64 | 0 | 0 |
| 136 x 3072 | 4 | 128 x 128 | FP32 | 6.35e-7 | 4.36e-6 |
| 16 x 3072 | 129 | 8 x 64 | FP64 | 0 | 0 |
| 16 x 3072 | 129 | 8 x 64 | FP32 | 6.63e-7 | 7.79e-6 |

Inputs and deployed weights are FP16 values in these checks. The reference is
independent FP64 matrix multiplication plus bias. The larger-row case executes
24 tiles and counts 6,528 partial-sum reads and writes each. The longer-stream
case executes 48 tiles and counts 49,536 reads and writes each; a four-word
read/write-port limit is respected on every cycle. No model quality, training
data labels or sealed confirmation documents are used in this verification.

This verifies indexing, synchronization, arithmetic accumulation and a logical
port contract. It does not measure memory-bank conflicts, SRAM area, energy,
physical timing, nonlinear operations or end-to-end inference. The 128-port
configuration assumes independently banked partial-sum reads and writes;
constructing that interface and charging its cost remain hardware tasks.
Bias/partial-buffer initialization service is not included in the original
static cost sweep. The original sweep must therefore still be described using
its declared ideal-interface assumptions, not as measured complete-array speed.

- [Clocked tiled implementation](../hardware/tiled_weight_stationary.py)
- [Independent unit checks](../tests/test_tiled_weight_stationary.py)
- [Actual-weight verification script](verify_tiled_array_execution.py)
- [Raw results and source hashes](results/tiled_array_execution.json)
- [First schedule study and cost limits](ARRAY_SCHEDULE_REPORT.md)
- [Scheduler-independent service bound](INPUT_SERVICE_BOUND.md)

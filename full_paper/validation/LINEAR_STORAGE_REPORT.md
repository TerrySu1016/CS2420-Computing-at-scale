# FP16 linear-weight encoding at the measured quality frontiers

This is a CPU-only size calculation for a fully stated format. It does not implement a checkpoint encoder, measure memory traffic, or change model quality and tile counts. The selected budgets are exactly the all-seed, both-dataset development frontiers.

## Format contract

- Every stored value uses 16 bits. The tied vocabulary matrix is counted once; OPT-350M input/output projection matrices are also counted.
- Every linear operator has three 32-bit dimensions (m, n, g) and a one-bit packed flag. These equal-size headers are included for both methods.
- A packed alpha-2 operator stores m × g values, a permutation of all n original input indices using n × ceil(log2(n)) bits, and one singleton/pair flag per group.
- Compact row selectors use m × (n-g) bits: one per pair and row, none for singletons. The fixed-selector alternative reserves m × g bits for each packed operator.
- Dense and physically narrowed graph operators need no permutation or selector stream. An entirely dense fallback uses the dense format.
- All streams are ideally bit-packed; only the final partial byte is rounded. Real alignment, padding and decoding costs are not modeled. Biases, normalization parameters, positional embeddings and non-parameter state are excluded; this is not a total checkpoint or working-memory measurement.

All block shapes are independently re-counted and must match the selected integer tile budgets. Ranges preserve the three calibration pipelines, whose mapping metadata can differ. No most-favorable seed is selected.

| Model | PPL limit | Channel MiB | CC compact MiB range | CC fixed-selector MiB range | Channel / CC compact bytes |
|---|---:|---:|---:|---:|---:|
| OPT-125M | +5% | 217.6415 | 218.8221–218.8221 | 219.9471–219.9471 | 0.99460–0.99460 |
| OPT-125M | +10% | 211.2665 | 212.8451–212.8451 | 213.1732–213.1732 | 0.99258–0.99258 |
| OPT-350M | +5% | 627.0955 | 627.0955–627.0955 | 627.0955–627.0955 | 1.00000–1.00000 |
| OPT-350M | +10% | 627.0955 | 572.8693–572.8693 | 577.6193–577.6193 | 1.09466–1.09466 |

A byte ratio above one favors the specified compact CC format. This does not establish latency or energy. Only under a separate assumption of reading all these parameters once, without cache reuse, at equal sustained bandwidth does the ratio describe the parameter-stream component of time.

Compute-limited equal-area screening and parameter-stream size answer different questions. At minimum, a complete latency model must respect compute, parameter and activation supply limits and scheduling dependencies. Selector delivery, input gathering, partial-sum traffic, buffering and the actual memory design remain unimplemented. Do not multiply the separate ideal gains and call the product a measured acceleration.

[Per-seed accounting and source hashes](./results/linear_storage_summary.json) | [Conditional compute/area bounds](./PAYOFF_REPORT.md) | [Input-demand audit](./INPUT_DELIVERY_REPORT.md)

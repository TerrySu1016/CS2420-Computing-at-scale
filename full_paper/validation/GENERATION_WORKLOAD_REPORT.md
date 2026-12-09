# Generation workload accounting on the OPT-350M frontier

The all-token scoring schedule and generation prefill have different vocabulary-head frequencies. This extension also charges attention matrix products. All quality observations are the existing development results.

| Workload | Prompt / total KV length | Input words/cycle | CC retention | Graph retention | Allowed extra area x clock cost, +10% PPL gate |
|---|---:|---:|---:|---:|---:|
| prefill | 128 | 64 | 90.0% | 93.5% | -2.702% |
| prefill | 128 | 128 | 90.0% | 93.5% | -2.268% |
| prefill | 128 | 256 | 90.0% | 93.5% | 3.329% |
| prefill | 2048 | 64 | 100.0% | 93.5% | -4.323% |
| prefill | 2048 | 128 | 100.0% | 93.5% | -3.949% |
| prefill | 2048 | 256 | 90.0% | 93.5% | 2.268% |
| decode | 128 | 64 | 90.0% | 93.5% | 3.194% |
| decode | 128 | 128 | 90.0% | 93.5% | 3.194% |
| decode | 128 | 256 | 90.0% | 93.5% | 3.194% |
| decode | 2048 | 64 | 90.0% | 93.5% | 2.267% |
| decode | 2048 | 128 | 90.0% | 93.5% | 2.267% |
| decode | 2048 | 256 | 90.0% | 93.5% | 2.267% |

A positive margin is a conditional area-delay budget, not a measured speedup. Full square QK/AV products are charged for prefill, followed by masking; this is an unfused mapping and does not model triangular skipping or FlashAttention. Decode includes the current token in total KV length. All methods here retain sixteen heads in each of 24 layers.

Softmax, masks, norms, activations, residuals, memory banks/ports and off-chip transfers are omitted. Equal omitted work would dilute positive relative savings. The new head/FFN baseline must also receive its head-dependent attention and KV reduction; an FFN-only comparison cannot stand in for that control.

Changing a common vocabulary-head term or adding common attention work cannot change which measured point minimizes cycles within one method; it changes the relative cost margin. The original all-seed, two-dataset quality gate and exact group-layout audits remain in force.

[Protocol](GENERATION_WORKLOAD_PROTOCOL.md) | [All calculations](results/generation_workload_cost.json) | [Original quality-matched schedule](SECOND_MODEL_SCHEDULE_REPORT.md)

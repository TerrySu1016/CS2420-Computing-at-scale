# Technical continuation after a native CUDA-driver process failure

Recorded 10 November 2026 before any reserved PPL or downstream predictions.
The original main launch and every numerical source remain unchanged.

The first attempt to construct `opt350m_heads_ffn_r08750_seed5` exited with
Windows status 3221226505 (`0xc0000409`). Its log is empty and its receipt
remains `running`, with no saved endpoint and no quality evaluation. Windows
Application event 1000 identifies `nvcuda64.dll`, version 32.0.15.9608, as the
faulting module at 19:01:40 UTC. The event establishes a native process failure;
it does not identify the ultimate driver/hardware cause. There is no reported
PyTorch out-of-memory exception, and post-failure free memory does not prove
the memory state at the instant of failure.

The failed campaign and dispatch records, empty log and incomplete receipt
are retained with hashes in the continuation launch. The incomplete receipt
is moved, byte-for-byte, to a dedicated failure archive so the original
constructor can create a new receipt at its required path. No numerical
checkpoint from this failed attempt exists or is reused.

The technical retry uses the same interpreter, source closure, model,
calibration, candidate scores, method, budget and seed. Python fault handling
is enabled only to improve diagnostics for another native failure. No
quality-based branching, threshold adjustment, additional seed or replacement
comparator is permitted. The eighteen completed campaign steps are reused,
then the failed step and every pending step run in their original order.
The original development selection and main freeze are not rerun.

The continuation uses its own execution record and log directory. A second
failure stops for explicit review; it is not automatically retried in a loop.
After the original remaining campaign completes, the already frozen main
figure, complete report and break-even analysis run with unchanged sources.
This is a runtime continuation, not a new independent study or a successful
quality observation. Completion of the retry must be established separately.

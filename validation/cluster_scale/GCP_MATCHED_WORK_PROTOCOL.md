# Coupled channel controls at matched static FFN work

Declared 2026-11-21 before these control outcomes. The completed 125M/1.3B
CC results motivated this development comparison; it is not confirmation.

For OPT, equally sized FC1 and FC2 dominate FFN linear work. Keeping 75% of
FC2 alone saves one eighth of their combined MACs. Therefore compare against
`channel_obs_ls` with width=8: remove 12.5% FC2 input channels globally and
compact the corresponding FC1 output rows/bias. The numerical reference leaves
FC1 physically dense and zeros FC2 columns; removing the unused producer values
is algebraically equivalent because the intervening activation is elementwise.
A two-block independent FP32 test verifies this equivalence. This is not a
measured accelerated implementation, and finite-precision reduction order may
change after physical compaction.

At array width 128, every relevant dimension is exactly divisible for the
declared OPT sizes, so the two schemes also match static FC1+FC2 tile products.
This does not match input service, fill/drain, metadata, area, latency or energy.
CC must still pay for its selection/broadcast network. Include unchanged
attention and vocabulary work when presenting total-model savings.

Run catalog indices 0,1,2 (OPT-125M,1.3B,2.7B), seed 11, width 8, 128 x 2048
calibration, complete WikiText validation and the same 64 C4 development
documents. Use the original FP16 scientific release f and the existing shared
channel constrained-LS implementation, damping .01, one fit, zero updates.
Compare to both declared optimized 3:4 CC controls; retain every outcome.
Harvard's submitted width-4 channel configuration is a different budget.

Reuse the already allocated 80 GB worker and its pinned environment/data.
An auxiliary finite process has a 45-minute application timeout, shares the
GPU with the size run, and remains subject to the worker's existing two-hour
hard STOP. This adds no third GPU or longer VM allocation. Runtime numbers
are affected by co-residency and cannot be used as implementation benchmarks.
The parent may finish first and power off; preserve any interrupted endpoint
as incomplete and continue only its missing work in a new bounded attempt.
Synchronize the independent campaign output every minute and at exit.

Quality comparison: paired window NLL for CC minus each coupled control,
with the existing descriptive bootstrap (8-window WikiText blocks, individual
C4 documents). Preserve both datasets and all sizes. Do not call the result
novel, cost-effective or confirmed from a favorable development PPL alone.

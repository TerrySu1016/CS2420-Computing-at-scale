# Resume only the unstarted 2.7B structural frontier

Campaign h completed both 125M and 1.3B endpoints. Its driver exited 1 during
the following synchronization stage; no full-2 directory exists. A background
backup and a foreground backup share a `flock -w 15` lock. The failure is
consistent with lock contention; the driver did not log which backup subcommand
returned 1. The nonzero backup path was incorrectly fatal under `set -e`. The completed model records are
valid; this is an execution failure, not a quality outcome. Preserve the h
driver log/status and do not rerun completed endpoints.

Campaign j runs model index 2 only, importing exactly the original campaign-f
scientific source and the unchanged h auxiliary Python runner. Model, moments,
calibration, evaluation, widths, LS objective, thresholds and dtype are unchanged.
The runner hash and source/data/covariance hashes must match at analysis time.

Backups are retryable during execution. A final backup exit code is recorded
separately from the research exit code. Persistent boot-disk output remains
available if cloud synchronization is incomplete. Keep the existing VM hard
STOP and a 30-minute auxiliary limit; allocate no additional machine. This
continuation makes no scientific or parameter change after outcomes.

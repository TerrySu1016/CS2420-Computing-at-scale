#!/usr/bin/env bash
# Bounded host-only boot: no previous campaign may resume automatically.
set -Eeuo pipefail
WORK=/opt/cc-research/lc-20261201-seed2
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/host.log") 2>&1
systemd-run --unit=lc-seed2-host-deadline --on-active=175m --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
date -u +%FT%TZ
nvidia-smi
test -x /opt/cc-research/cc-grouping-20261121a/venv/bin/python
echo READY_FOR_EXPLICIT_SEED2_WORKER

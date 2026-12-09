#!/usr/bin/env bash
set -Eeuo pipefail
# Bounded idle boot. Work starts only through an explicit, disjoint job queue.
systemd-run --unit=lc-branch-hard-stop --on-active=240m --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
date -u +%FT%TZ
nvidia-smi

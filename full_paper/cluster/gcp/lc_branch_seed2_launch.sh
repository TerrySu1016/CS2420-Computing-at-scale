#!/usr/bin/env bash
set -Eeuo pipefail
WORK=/opt/cc-research/lc-branch-20261201-seed2
mkdir -p "$WORK/source" "$WORK/output"
test ! -e "$WORK/launched"
tar -xzf /opt/cc-research/lc-branch-20261201-small/source.tar.gz -C "$WORK/source"
install -m 644 /tmp/lc_branch_seed2.py "$WORK/source/cluster/gcp/lc_branch_seed2.py"
systemd-run --unit=lc-branch-seed2 --property=RuntimeMaxSec=6900 \
  --property=StandardOutput="append:$WORK/output/worker.log" \
  --property=StandardError="append:$WORK/output/worker.log" \
  /opt/cc-research/cc-grouping-20261121a/venv/bin/python "$WORK/source/cluster/gcp/lc_branch_seed2.py"
date -u +%FT%TZ > "$WORK/launched"

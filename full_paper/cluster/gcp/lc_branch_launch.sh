#!/usr/bin/env bash
set -Eeuo pipefail
SHARD=$1
HASH=$2
[[ "$SHARD" == small || "$SHARD" == large ]]
WORK=/opt/cc-research/lc-branch-20261201-$SHARD
mkdir -p "$WORK/source" "$WORK/output"
test ! -e "$WORK/launched"
gcloud storage cp gs://fcsn-report-cc-research-20261121/inputs/lc-branch-20261201/source.tar.gz "$WORK/source.tar.gz" --quiet
printf '%s  %s\n' "$HASH" "$WORK/source.tar.gz" | sha256sum -c -
tar -xzf "$WORK/source.tar.gz" -C "$WORK/source"
PY=/opt/cc-research/cc-grouping-20261121a/venv/bin/python
cd "$WORK/source"
"$PY" -m pytest -q tests/test_lc.py tests/test_lc_c_methods.py tests/test_lc_branch_adapter.py > "$WORK/output/tests.log" 2>&1
systemd-run --unit="lc-branch-$SHARD" --property=RuntimeMaxSec=13800 \
  --property=StandardOutput="append:$WORK/output/worker.log" \
  --property=StandardError="append:$WORK/output/worker.log" \
  "$PY" "$WORK/source/cluster/gcp/lc_branch_worker.py" --shard "$SHARD"
date -u +%FT%TZ > "$WORK/launched"

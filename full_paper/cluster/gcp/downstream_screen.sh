#!/usr/bin/env bash
set -euo pipefail
BASE=/opt/cc-research/cc-grouping-20261121e
WORK=/opt/cc-research/cc-downstream-20261121m
BUCKET=gs://fcsn-report-cc-research-20261121/runs/cc-downstream-20261121m/output
test ! -e "$WORK/started"
mkdir -p "$WORK/output"
tar -xzf /tmp/cc-downstream-20261121m.tar.gz -C "$WORK"
date -u +%FT%TZ > "$WORK/started"
exec > >(tee -a "$WORK/output/driver.log") 2>&1
sync_results() { flock -w 15 "$WORK/sync.lock" timeout 120 gcloud storage rsync "$WORK/output" "$BUCKET" --recursive --exclude='.*\.tmp$' --quiet; }
finish() {
  code=$?
  trap - EXIT INT TERM
  set +e
  kill "$SYNC_PID"
  printf '{"research_exit_code":%s,"finished_utc":"%s","shared_gpu":true}\n' "$code" "$(date -u +%FT%TZ)" > "$WORK/output/driver-status.json"
  flock -w 120 "$WORK/sync.lock" timeout 180 gcloud storage rsync "$WORK/output" "$BUCKET" --recursive --exclude='.*\.tmp$' --quiet
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/backup-status.json" --quiet || true
  exit "$code"
}
(while true; do sync_results || true; sleep 60; done) &
SYNC_PID=$!
trap finish EXIT
trap 'exit 143' INT TERM
cp /tmp/cc-downstream-20261121m.tar.gz "$WORK/output/frozen-release.tar.gz"
cp "$WORK/code/PROTOCOL.md" "$WORK/output/PROTOCOL.md"
"$BASE/venv/bin/python" -m pip freeze > "$WORK/output/parent-environment-before.txt"
"$BASE/venv/bin/python" -m venv "$WORK/venv"
SITE="$WORK/venv/lib/python3.10/site-packages"
test -d "$SITE"
printf '%s\n' "$BASE/venv/lib/python3.10/site-packages" > "$SITE/readonly_parent.pth"
"$WORK/venv/bin/python" -m pip install lm_eval==0.4.4 transformers==4.42.3 tokenizers==0.19.1 \
  huggingface-hub==0.23.4 peft==0.11.1 accelerate==0.31.0 datasets==2.20.0 evaluate==0.4.2 \
  numpy==1.26.4 pyarrow==16.1.0 > "$WORK/output/install.log" 2>&1
"$BASE/venv/bin/python" -m pip freeze > "$WORK/output/parent-environment-after.txt"
cmp "$WORK/output/parent-environment-before.txt" "$WORK/output/parent-environment-after.txt"
"$WORK/venv/bin/python" -m pip freeze > "$WORK/output/task-environment.txt"
export HF_HOME="$BASE/huggingface" OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
"$WORK/venv/bin/python" -u "$WORK/code/downstream_screen.py" \
  --parent /opt/cc-research/cc-replication-20261121k/output/seed-23 \
  --assets "$WORK/assets" --output "$WORK/output/piqa" > "$WORK/output/evaluation.log" 2>&1

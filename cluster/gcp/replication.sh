#!/usr/bin/env bash
set -euo pipefail
BASE=/opt/cc-research/cc-grouping-20261121e
WORK=/opt/cc-research/cc-replication-20261121k
BUCKET=gs://fcsn-report-cc-research-20261121/runs/cc-replication-20261121k/output
test ! -e "$WORK/started"
mkdir -p "$WORK/output" "$WORK/code" "$WORK/data"
tar -xzf /tmp/cc-replication-20261121k.tar.gz -C "$WORK"
date -u +%FT%TZ > "$WORK/started"
exec > >(tee -a "$WORK/output/driver.log") 2>&1
sync_results() { flock -w 15 "$WORK/sync.lock" timeout 180 gcloud storage rsync "$WORK/output" "$BUCKET" --recursive --exclude='.*\.tmp$' --quiet; }
finish() {
  code=$?
  trap - EXIT INT TERM
  set +e
  kill "$SYNC_PID"
  printf '{"research_exit_code":%s,"finished_utc":"%s","shared_gpu":true}\n' "$code" "$(date -u +%FT%TZ)" > "$WORK/output/driver-status.json"
  flock -w 180 "$WORK/sync.lock" timeout 240 gcloud storage rsync "$WORK/output" "$BUCKET" --recursive --exclude='.*\.tmp$' --quiet
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/backup-status.json" --quiet || true
  exit "$code"
}
(while true; do sync_results || true; sleep 60; done) &
SYNC_PID=$!
trap finish EXIT
trap 'exit 143' INT TERM
source "$BASE/venv/bin/activate"
export HF_HOME="$BASE/huggingface" OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
cd "$BASE/source"
cp "$WORK/code/PROTOCOL.md" "$WORK/output/PROTOCOL.md"
cp "$WORK/data/manifest.json" "$WORK/output/data-manifest.json"
cp /tmp/cc-replication-20261121k.tar.gz "$WORK/output/frozen-release.tar.gz"
sha256sum "$WORK/output/frozen-release.tar.gz" > "$WORK/output/release.sha256"
python -u validation/cluster_scale/prepare.py --data-dir "$BASE/data" --model-index 1 > "$WORK/output/assets.log" 2>&1
python -u "$WORK/code/replication.py" --source "$BASE/source" --data "$WORK/data" --seed 23 \
  --output "$WORK/output/seed-23" > "$WORK/output/seed-23.log" 2>&1
python -u "$WORK/code/replication.py" --source "$BASE/source" --data "$WORK/data" --seed 37 \
  --dense-reference "$WORK/output/seed-23/result.json" --output "$WORK/output/seed-37" > "$WORK/output/seed-37.log" 2>&1

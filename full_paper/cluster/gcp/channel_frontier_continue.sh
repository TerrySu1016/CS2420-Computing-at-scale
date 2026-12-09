#!/usr/bin/env bash
set -euo pipefail
WORK=/opt/cc-research/cc-frontier-20261121j
BASE=/opt/cc-research/cc-grouping-20261121f
PARENT=/opt/cc-research/cc-frontier-20261121h
BUCKET=gs://fcsn-report-cc-research-20261121/runs/cc-frontier-20261121j/output
test ! -e "$WORK/started"
test ! -d "$PARENT/output/full-2"
mkdir -p "$WORK/output"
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
export HF_HOME="$BASE/huggingface" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
cd "$BASE/source"
cp "$PARENT/output/runner.py" "$WORK/output/runner.py"
cp "$PARENT/output/driver-status.json" "$WORK/output/parent-driver-status.json"
cp /tmp/cc-frontier-continuation.md "$WORK/output/EXECUTION_CONTINUATION.md"
cp /tmp/cc-frontier-continue.sh "$WORK/output/driver.sh"
cp "$PARENT/output/PROTOCOL.md" "$WORK/output/PROTOCOL.md"
python -u "$WORK/output/runner.py" --source "$BASE/source" --model-index 2 \
  --data-dir "$BASE/data" --output "$WORK/output/full-2" > "$WORK/output/full-2.log" 2>&1

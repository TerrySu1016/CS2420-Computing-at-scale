#!/usr/bin/env bash
set -Eeuo pipefail
export OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
META=http://metadata.google.internal/computeMetadata/v1/instance/attributes
metadata() { curl --fail --silent --show-error -H 'Metadata-Flavor: Google' "$META/$1"; }
RUN=$(metadata cc-sequential-run-id)
INDEX=$(metadata cc-sequential-model-index)
SOURCE_SHA=$(metadata cc-sequential-source-sha256)
DATA_SHA=$(metadata cc-sequential-data-sha256)
BUCKET=gs://fcsn-report-cc-research-20261121
[[ "$RUN" =~ ^cc-sequential-[0-9a-z-]+$ ]]
[[ "$INDEX" == 0 || "$INDEX" == 4 ]]
WORK=/opt/cc-research/$RUN
BASE=/opt/cc-research/cc-grouping-20261121a
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
SYNC_PID=
sync_results() {
  flock -w 30 "$WORK/backup.lock" timeout 180 gcloud storage rsync "$WORK/output" \
    "$BUCKET/runs/$RUN/output" --recursive --exclude='.*\.tmp$' --quiet
}
finish() {
  code=$?
  trap - EXIT INT TERM
  set +e
  if [[ -n "$SYNC_PID" ]]; then kill "$SYNC_PID"; fi
  printf '{"research_exit_code":%s,"finished_utc":"%s","poweroff_requested":true}\n' \
    "$code" "$(date -u +%FT%TZ)" > "$WORK/output/bootstrap-status.json"
  flock -w 180 "$WORK/backup.lock" timeout 300 gcloud storage rsync "$WORK/output" \
    "$BUCKET/runs/$RUN/output" --recursive --exclude='.*\.tmp$' --quiet
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" \
    "$BUCKET/runs/$RUN/output/backup-status.json" --quiet || true
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' INT TERM
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
(while true; do sync_results || true; sleep 60; done) &
SYNC_PID=$!
test -x "$BASE/venv/bin/python"
for attempt in $(seq 1 30); do
  if nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; then break; fi
  sleep 10
done
nvidia-smi > "$WORK/output/nvidia-smi.txt"
for kind in source data; do
  gcloud storage cp "$BUCKET/inputs/cc-sequential-20261122a/$kind.tar.gz" "$WORK/$kind.tar.gz"
done
printf '%s  %s\n' "$SOURCE_SHA" "$WORK/source.tar.gz" "$DATA_SHA" "$WORK/data.tar.gz" | sha256sum -c -
mkdir "$WORK/source" "$WORK/data"
tar -xzf "$WORK/source.tar.gz" -C "$WORK/source"
tar -xzf "$WORK/data.tar.gz" -C "$WORK/data"
source "$BASE/venv/bin/activate"
export HF_HOME="$BASE/huggingface"
cd "$WORK/source"
cp deployment_source.json "$WORK/output/deployment_source.json"
cp validation/cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md "$WORK/output/PROTOCOL.md"
cp "$WORK/data/manifest.json" "$WORK/output/data-manifest.json"
python -m pip freeze > "$WORK/output/environment.txt"
python - <<'PY' > "$WORK/output/runtime.json"
import json, torch
p = torch.cuda.get_device_properties(0)
assert torch.cuda.device_count() == 1 and 'A100' in p.name and p.total_memory > 35*2**30
print(json.dumps({'gpu': p.name, 'memory_GiB': p.total_memory/2**30, 'torch': torch.__version__}))
PY
timeout 600 python validation/cluster_scale/prepare.py --model-index "$INDEX" --data-dir "$BASE/data" \
  > "$WORK/output/assets.log" 2>&1
UPTIME_SECONDS=$(cut -d. -f1 /proc/uptime)
BUDGET=$((10800-600-UPTIME_SECONDS))
(( BUDGET >= 900 ))
timeout --signal=TERM --kill-after=60 "$BUDGET" python -u cluster/gcp/sequential_scale.py \
  --model-index "$INDEX" --data-dir "$WORK/data" --base-data "$BASE/data" \
  --seconds "$BUDGET" --output "$WORK/output/research" > "$WORK/output/research.log" 2>&1

#!/usr/bin/env bash
set -Eeuo pipefail
META=http://metadata.google.internal/computeMetadata/v1/instance/attributes
getmeta() { curl -fsS -H 'Metadata-Flavor: Google' "$META/$1"; }
RUN=$(getmeta lc-run-id)
SIZE=$(getmeta lc-model)
BUCKET=gs://fcsn-report-cc-research-20261121
BASE=/opt/cc-research/cc-grouping-20261121a
WORK=/opt/cc-research/$RUN
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
sync_results() { flock -w 45 "$WORK/backup.lock" timeout 150 gcloud storage rsync "$WORK/output" "$BUCKET/runs/$RUN/output" --recursive --exclude='.*cache/.*|.*\.tmp$|.*endpoints/.*' --quiet; }
finish() {
  code=$?
  trap - EXIT
  set +e
  test -z "${SYNC_PID:-}" || kill "$SYNC_PID"
  printf '{"exit_code":%s,"finished_utc":"%s"}\n' "$code" "$(date -u +%FT%TZ)" > "$WORK/output/bootstrap-status.json"
  flock -w 180 "$WORK/backup.lock" timeout 600 gcloud storage rsync "$WORK/output" "$BUCKET/runs/$RUN/output" --recursive --exclude='.*cache/.*|.*\.tmp$' --quiet
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/runs/$RUN/output/backup-status.json" --quiet || true
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' INT TERM
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
systemd-run --unit="${RUN}-deadline" --on-active=225m --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
(while true; do sync_results || true; sleep 60; done) &
SYNC_PID=$!
test -x "$BASE/venv/bin/python"
FREE_BYTES=$(df --output=avail -B1 "$WORK" | tail -1 | tr -d ' ')
(( FREE_BYTES >= 40*1024*1024*1024 ))
for attempt in $(seq 1 24); do nvidia-smi && break || sleep 10; done
nvidia-smi > "$WORK/output/nvidia-smi.txt"
gcloud storage cp "$BUCKET/inputs/lc-20261201/source-v2.tar.gz" "$WORK/source.tar.gz" --quiet
printf '%s  %s\n' "$(getmeta lc-source-sha256)" "$WORK/source.tar.gz" | sha256sum -c -
mkdir -p "$WORK/source"
tar -xzf "$WORK/source.tar.gz" -C "$WORK/source"
source "$BASE/venv/bin/activate"
export HF_HOME="$BASE/huggingface"
cd "$WORK/source"
python -m pip freeze > "$WORK/output/environment.txt"
cp deployment_source.json "$WORK/output/deployment_source.json"
cp validation/lc_20261201/PROTOCOL.md "$WORK/output/PROTOCOL.md"
if [[ "$SIZE" == 1.3b && -d /opt/cc-research/lc-20261201-opt13/output/research/cache ]]; then
  mkdir -p "$WORK/output/research"
  ln -s /opt/cc-research/lc-20261201-opt13/output/research/cache "$WORK/output/research/cache"
elif [[ "$SIZE" == 1.3b ]]; then
  mkdir -p "$WORK/output/research/cache"
  gcloud storage rsync "$BUCKET/runs/lc-20261201-opt13/output/research/cache" "$WORK/output/research/cache" --recursive --quiet
fi
python -u validation/lc_20261201/cloud_assets.py --model "$SIZE" > "$WORK/output/assets.log" 2>&1
python -u validation/lc_20261201/campaign.py --model "$SIZE" --output "$WORK/output/research" --seconds 12600

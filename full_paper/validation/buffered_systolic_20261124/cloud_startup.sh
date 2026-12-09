#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
WORK=/opt/cc-hw
BUCKET=gs://fcsn-report-cc-research-20261121
RUN=buffered-systolic-cloud-20261124
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
BACKUP_PID=
sync_results() {
  flock -w 15 "$WORK/sync.lock" timeout 300 gcloud storage rsync "$WORK/output" "$BUCKET/runs/$RUN/output" --recursive --quiet
}
finish() {
  code=$?
  trap - EXIT TERM INT
  set +e
  [[ -z "$BACKUP_PID" ]] || kill "$BACKUP_PID"
  printf '{"exit_code":%s,"finished_utc":"%s","poweroff_requested":true}\n' "$code" "$(date -u +%FT%TZ)" > "$WORK/output/bootstrap-status.json"
  sync_results
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/runs/$RUN/output/backup-status.json" --quiet
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' TERM INT
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
systemd-run --unit=cc-hw-deadline --on-active=115m --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
if ! command -v gcloud; then
  timeout 600 apt-get update
  timeout 600 apt-get install -y --no-install-recommends curl ca-certificates gnupg
  curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | gpg --dearmor -o /usr/share/keyrings/cc-google-cloud.gpg
  printf '%s\n' 'deb [signed-by=/usr/share/keyrings/cc-google-cloud.gpg] https://packages.cloud.google.com/apt cloud-sdk main' > /etc/apt/sources.list.d/cc-google-cloud.list
  timeout 600 apt-get update
  timeout 600 apt-get install -y --no-install-recommends google-cloud-cli
fi
(while true; do sync_results || true; sleep 60; done) &
BACKUP_PID=$!
gcloud storage cp "$BUCKET/inputs/$RUN/input.tar.gz" "$WORK/input.tar.gz" --quiet
SHA=$(curl -fsS -H 'Metadata-Flavor: Google' http://metadata.google.internal/computeMetadata/v1/instance/attributes/cc-input-sha)
printf '%s  %s\n' "$SHA" "$WORK/input.tar.gz" | sha256sum -c -
mkdir -p "$WORK/source"
tar -xzf "$WORK/input.tar.gz" -C "$WORK/source"
cd "$WORK/source"
python3 - <<'PY'
import hashlib,json,pathlib
for name,want in json.loads(pathlib.Path('input-manifest.json').read_text()).items():
    assert hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest()==want,name
print('INPUT HASHES VERIFIED',flush=True)
PY
timeout 600 apt-get update
timeout 900 apt-get install -y --no-install-recommends verilator g++ make ./.cache/proposalc/hardware/openroad_26Q2-1164-g08f67ee5ec_amd64-ubuntu-24.04.deb
timeout --signal=TERM --kill-after=30 6000 python3 -u validation/buffered_systolic_20261124/cloud_run.py > "$WORK/output/research.log" 2>&1

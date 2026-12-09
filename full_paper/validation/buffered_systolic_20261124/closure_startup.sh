#!/usr/bin/env bash
set -euo pipefail
WORK=/opt/cc-hw/closure
BUCKET=gs://fcsn-report-cc-research-20261121
RUN=buffered-systolic-cloud-20261124
DEADLINE=1795504096
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
BACKUP_PID=
sync_results() {
  flock -w 15 "$WORK/sync.lock" timeout 300 gcloud storage rsync "$WORK/output" "$BUCKET/runs/$RUN/closure/output" --recursive --quiet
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
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/runs/$RUN/closure/output/backup-status.json" --quiet
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' TERM INT
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
REMAINING=$((DEADLINE-$(date +%s)))
(( REMAINING >= 1200 ))
systemd-run --unit=cc-hold-deadline --on-active="${REMAINING}s" --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
(while true; do sync_results || true; sleep 60; done) &
BACKUP_PID=$!
gcloud storage cp "$BUCKET/inputs/$RUN/closure.tar.gz" "$WORK/input.tar.gz" --quiet
SHA=$(curl -fsS -H 'Metadata-Flavor: Google' http://metadata.google.internal/computeMetadata/v1/instance/attributes/cc-closure-sha)
printf '%s  %s\n' "$SHA" "$WORK/input.tar.gz" | sha256sum -c -
mkdir -p "$WORK/source"
tar -xzf "$WORK/input.tar.gz" -C "$WORK/source"
timeout --signal=TERM --kill-after=30 "$((REMAINING-180))" python3 -u "$WORK/source/run_closure.py" > "$WORK/output/research.log" 2>&1

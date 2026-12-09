#!/usr/bin/env bash
set -Eeuo pipefail
BASE=/opt/cc-research/cc-grouping-20261121f
WORK=/opt/cc-research/cc-frontier-20261121h
BUCKET=gs://fcsn-report-cc-research-20261121/runs/cc-frontier-20261121h/output
[[ ! -e "$WORK/started" ]]
mkdir -p "$WORK/output"
date -u +%FT%TZ > "$WORK/started"
exec > >(tee -a "$WORK/output/driver.log") 2>&1
sync_results() { flock -w 15 "$WORK/sync.lock" timeout 90 gcloud storage rsync "$WORK/output" "$BUCKET" --recursive --exclude='.*\.tmp$' --quiet; }
finish() {
  code=$?
  trap - EXIT INT TERM
  set +e
  kill "$SYNC_PID"
  printf '{"exit_code":%s,"finished_utc":"%s","shared_gpu":true}\n' "$code" "$(date -u +%FT%TZ)" > "$WORK/output/driver-status.json"
  sync_results
  exit "$code"
}
(while true; do sync_results || true; sleep 60; done) &
SYNC_PID=$!
trap finish EXIT
trap 'exit 143' INT TERM
source "$BASE/venv/bin/activate"
export HF_HOME="$BASE/huggingface" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
cd "$BASE/source"
cp "$BASE/output/deployment_source.json" "$WORK/output/deployment_source.json"
cp /tmp/cc-frontier-protocol.md "$WORK/output/PROTOCOL.md"
cp /tmp/cc-frontier-work.sh "$WORK/output/driver.sh"
cp /tmp/cc-channel-frontier.py "$WORK/output/runner.py"
while [[ ! -f /opt/cc-research/cc-matched-20261121g/output/driver-status.json ]]; do sleep 5; done
python - <<'PY'
import json
from pathlib import Path
r=json.loads(Path('/opt/cc-research/cc-matched-20261121g/output/driver-status.json').read_text())
assert r['exit_code']==0, 'Earlier structural campaign incomplete; do not silently continue'
PY
for index in 0 1 2; do
  python -u /tmp/cc-channel-frontier.py --source "$BASE/source" --model-index "$index" \
    --data-dir "$BASE/data" --output "$WORK/output/full-$index" > "$WORK/output/full-$index.log" 2>&1
  sync_results
done

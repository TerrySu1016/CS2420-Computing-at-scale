#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_WORK=/opt/cc-research/cc-collision-20261122a-large
WORK=$ROOT_WORK/correction
BASE=/opt/cc-research/cc-grouping-20261121a
BUCKET=gs://fcsn-report-cc-research-20261121
mkdir -p "$WORK" "$ROOT_WORK/output/correction"
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
exec > >(tee -a "$ROOT_WORK/output/correction/driver.log") 2>&1
finish() {
  code=$?
  trap - EXIT INT TERM
  set +e
  printf '{"exit_code":%s,"finished_utc":"%s","shared_existing_gpu":true}\n' \
    "$code" "$(date -u +%FT%TZ)" > "$ROOT_WORK/output/correction/driver-status.json"
  timeout 180 gcloud storage rsync "$ROOT_WORK/output/correction" \
    "$BUCKET/runs/cc-collision-20261122a-large/output/correction" --recursive --exclude='.*\.tmp$' --quiet
  exit "$code"
}
trap finish EXIT
trap 'exit 143' INT TERM
for name in runner.py PROTOCOL.md test.py release.json; do
  gcloud storage cp "$BUCKET/inputs/cc-collision-20261122-correction/$name" "$WORK/$name" --quiet
done
source "$BASE/venv/bin/activate"
export HF_HOME="$BASE/huggingface" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false
python - "$WORK" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1])
for name,sha in json.loads((p/'release.json').read_text())['files'].items():
    assert hashlib.sha256((p/name).read_bytes()).hexdigest()==sha,name
PY
cp "$WORK/release.json" "$WORK/PROTOCOL.md" "$ROOT_WORK/output/correction/"
gcloud storage cp "$BUCKET/runs/cc-collision-20261122a-small/output/model/result.json" "$WORK/parent-small.json" --quiet
cp "$ROOT_WORK/output/model/result.json" "$WORK/parent-large.json"
cp "$WORK/parent-small.json" "$WORK/parent-large.json" "$ROOT_WORK/output/correction/"
cd "$ROOT_WORK/source"
python validation/cluster_scale/prepare.py --model-index 0 --data-dir "$BASE/data"
timeout --signal=TERM --kill-after=30 1400 python -u "$WORK/runner.py" \
  --source "$ROOT_WORK/source" --data-dir "$BASE/data" \
  --parents "$WORK/parent-small.json" "$WORK/parent-large.json" \
  --output "$ROOT_WORK/output/correction/models"

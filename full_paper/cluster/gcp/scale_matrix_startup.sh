#!/usr/bin/env bash
# New run metadata must be installed only after checking the stopped VM and
# setting an independent eight-hour Compute Engine STOP. Never auto-retry.
set -Eeuo pipefail
META=http://metadata.google.internal/computeMetadata/v1/instance/attributes
metadata() { curl --fail --silent --show-error -H 'Metadata-Flavor: Google' "$META/$1"; }
RUN_ID=$(metadata cc-run-id)
BUCKET=$(metadata cc-bucket)
SOURCE_SHA=$(metadata cc-source-sha256)
INDEX=$(metadata cc-model-index)
ENV_PATH=$(metadata cc-environment-path)
DATA=$(metadata cc-data-path)
HF_CACHE=$(metadata cc-hf-home)
[[ "$RUN_ID" =~ ^cc-scale-20261123[a-z]?-(opt|qwen)$ ]]
[[ "$BUCKET" == gs://fcsn-report-cc-research-20261121 ]]
[[ "$SOURCE_SHA" =~ ^[0-9a-f]{64}$ ]]
[[ "$INDEX" == 3 || "$INDEX" == 7 ]]
[[ "$ENV_PATH" =~ ^/opt/cc-research/[a-z0-9-]+/venv$ ]]
[[ "$DATA" =~ ^/opt/cc-research/[a-z0-9-]+/data$ ]]
[[ "$HF_CACHE" =~ ^/opt/cc-research/[a-z0-9-]+/huggingface$ ]]
[[ $(metadata cc-hard-stop-verified) == true ]]
WORK=/opt/cc-research/$RUN_ID
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
BACKUP_PID=
sync_results() {
  flock -w 20 "$WORK/sync.lock" timeout 300 gcloud storage rsync "$WORK/output" \
    "$BUCKET/runs/$RUN_ID/output" --recursive --exclude='.*\.tmp$' --quiet
}
finish() {
  code=$?
  trap - EXIT TERM INT
  set +e
  [[ -z "$BACKUP_PID" ]] || kill "$BACKUP_PID"
  printf '{"exit_code":%s,"finished_utc":"%s","poweroff_requested":true}\n' \
    "$code" "$(date -u +%FT%TZ)" > "$WORK/output/bootstrap-status.json"
  sync_results
  backup=$?
  printf '{"final_backup_exit_code":%s}\n' "$backup" > "$WORK/output/backup-status.json"
  timeout 30 gcloud storage cp "$WORK/output/backup-status.json" "$BUCKET/runs/$RUN_ID/output/backup-status.json" --quiet
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' TERM INT
test ! -e "$WORK/started"
date -u +%FT%TZ > "$WORK/started"
systemd-run --unit="cc-deadline-$RUN_ID" --on-active=8h \
  --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
test -x "$ENV_PATH/bin/python"
test -f "$DATA/calibration_pool.jsonl"
test -f "$DATA/c4_development.jsonl"
# Check storage before downloading a new large checkpoint or creating endpoints.
FREE_BYTES=$(df --output=avail -B1 "$WORK" | tail -1 | tr -d ' ')
(( FREE_BYTES >= 85*1024*1024*1024 ))
nvidia-smi > "$WORK/output/nvidia-smi.txt"
gcloud storage cp "$BUCKET/inputs/$RUN_ID/source.tar.gz" "$WORK/source.tar.gz"
printf '%s  %s\n' "$SOURCE_SHA" "$WORK/source.tar.gz" | sha256sum -c -
mkdir -p "$WORK/source"
tar -xzf "$WORK/source.tar.gz" -C "$WORK/source"
cp "$WORK/source/deployment_source.json" "$WORK/output/deployment_source.json"
cp "$WORK/source/validation/scale_systolic_20261123/PROTOCOL.md" "$WORK/output/PROTOCOL.md"
source "$ENV_PATH/bin/activate"
export HF_HOME="$HF_CACHE" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
cd "$WORK/source"
python -m pip freeze > "$WORK/output/environment.txt"
python - <<'PY' > "$WORK/output/runtime-probe.json"
import json,torch,transformers
assert torch.__version__.startswith('2.3.1') and transformers.__version__=='4.42.3'
assert torch.cuda.is_available() and torch.cuda.device_count()==1
p=torch.cuda.get_device_properties(0)
assert 'A100' in p.name and p.total_memory>35*2**30
x=torch.randn(256,256,device='cuda');h=x.T@x+torch.eye(256,device='cuda')
assert torch.isfinite(torch.linalg.cholesky(h)).all()
print(json.dumps(dict(status='passed',research_result=False,gpu=p.name,memory_GiB=p.total_memory/2**30)))
PY
python -m pytest -q tests/test_scale_matrix_methods.py > "$WORK/output/tests.log" 2>&1
(while true; do sync_results || true; sleep 60; done) &
BACKUP_PID=$!
timeout 1800 python -u validation/cluster_scale/prepare.py --data-dir "$DATA" --model-index "$INDEX" \
  > "$WORK/output/assets.log" 2>&1
UPTIME_SECONDS=$(cut -d. -f1 /proc/uptime)
BUDGET=$((28800-900-UPTIME_SECONDS))
(( BUDGET > 25200 )) && BUDGET=25200
(( BUDGET >= 1800 ))
timeout --signal=TERM --kill-after=30 "$BUDGET" python -u cluster/gcp/scale_matrix.py \
  --model-index "$INDEX" --data-dir "$DATA" --output "$WORK/output/model-$INDEX" \
  --budget-seconds "$BUDGET" > "$WORK/output/research.log" 2>&1

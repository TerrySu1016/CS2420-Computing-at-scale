#!/usr/bin/env bash
# Root startup script. Writes only persistent boot disk and the research bucket.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
export OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_DISABLE_TELEMETRY=1
META=http://metadata.google.internal/computeMetadata/v1/instance/attributes
metadata() { curl --fail --silent --show-error -H 'Metadata-Flavor: Google' "$META/$1"; }
RUN_ID=$(metadata cc-run-id)
BUCKET=$(metadata cc-bucket)
SOURCE_SHA=$(metadata cc-source-sha256)
DATA_SHA=$(metadata cc-data-sha256)
MODE=$(metadata cc-mode)
LIMIT=$(metadata cc-runtime-limit-seconds)
PARENT=$(metadata cc-parent-run-id)
export CC_MIN_GPU_GIB=$(metadata cc-min-gpu-gib)
[[ "$RUN_ID" =~ ^cc-grouping-[0-9a-z-]+$ ]]
[[ "$BUCKET" =~ ^gs://fcsn-report-cc-research-[0-9]+$ ]]
[[ "$MODE" == grouping || "$MODE" == controls-scale || "$MODE" == controls-larger || "$MODE" == controls-opt-larger || "$MODE" == qwen-bf16 ]]
[[ "$LIMIT" =~ ^[0-9]+$ ]] && (( LIMIT >= 1800 && LIMIT <= 14400 ))
[[ "$PARENT" == none || "$PARENT" =~ ^cc-grouping-[0-9a-z-]+$ ]]
[[ "$CC_MIN_GPU_GIB" == 35 || "$CC_MIN_GPU_GIB" == 75 ]]
WORK=/opt/cc-research/$RUN_ID
mkdir -p "$WORK/output"
exec > >(tee -a "$WORK/output/bootstrap.log") 2>&1
BACKUP_PID=
sync_results() {
  flock -w 30 "$WORK/backup.lock" timeout 120 gcloud storage rsync \
    "$WORK/output" "$BUCKET/runs/$RUN_ID/output" --recursive --exclude='.*\.tmp$' --quiet
}
finish() {
  code=$?
  trap - EXIT TERM INT
  set +e
  if [[ -n "$BACKUP_PID" ]]; then kill "$BACKUP_PID"; fi
  printf '{"bootstrap_exit_code":%s,"finished_utc":"%s","poweroff_requested":true}\n' \
    "$code" "$(date -u +%FT%TZ)" > "$WORK/output/bootstrap-status.json"
  sync_results
  systemctl poweroff
  exit "$code"
}
trap finish EXIT
trap 'exit 143' TERM INT
if [[ -e "$WORK/started" ]]; then
  echo 'Refusing to repeat a campaign after VM restart.'
  exit 2
fi
date -u +%FT%TZ > "$WORK/started"
command -v gcloud
(
  while true; do sync_results || true; sleep 60; done
) &
BACKUP_PID=$!
for attempt in $(seq 1 60); do
  if nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; then break; fi
  sleep 15
done
nvidia-smi > "$WORK/output/nvidia-smi.txt"
gcloud storage cp "$BUCKET/inputs/$RUN_ID/source.tar.gz" "$WORK/source.tar.gz"
gcloud storage cp "$BUCKET/inputs/$RUN_ID/data.tar.gz" "$WORK/data.tar.gz"
printf '%s  %s\n' "$SOURCE_SHA" "$WORK/source.tar.gz" "$DATA_SHA" "$WORK/data.tar.gz" | sha256sum -c -
mkdir -p "$WORK/source" "$WORK/data"
tar -xzf "$WORK/source.tar.gz" -C "$WORK/source"
tar -xzf "$WORK/data.tar.gz" -C "$WORK/data"
cp "$WORK/source/deployment_source.json" "$WORK/output/deployment_source.json"
cp "$WORK/source/validation/cluster_scale/GCP_GROUPING_PROTOCOL.md" "$WORK/output/PROTOCOL.md"
if [[ "$PARENT" != none && -x "/opt/cc-research/$PARENT/venv/bin/python" ]]; then
  ln -s "/opt/cc-research/$PARENT/venv" "$WORK/venv"
  ln -s "/opt/cc-research/$PARENT/huggingface" "$WORK/huggingface"
else
  timeout 300 apt-get update -qq
  timeout 600 apt-get install -y -qq python3.10-venv
  python3.10 -m venv "$WORK/venv"
  timeout 1800 "$WORK/venv/bin/python" -m pip install --no-cache-dir -r "$WORK/source/requirements-validation.txt"
fi
source "$WORK/venv/bin/activate"
export HF_HOME="$WORK/huggingface"
python -m pip freeze > "$WORK/output/environment.txt"
if [[ "$PARENT" != none ]]; then
  cmp "$WORK/output/environment.txt" "/opt/cc-research/$PARENT/output/environment.txt"
fi
cd "$WORK/source"
python - <<'PY' > "$WORK/output/runtime-probe.json"
import json, os, torch
p = torch.cuda.get_device_properties(0)
assert torch.cuda.device_count() == 1 and 'A100' in p.name
assert p.total_memory > int(os.environ['CC_MIN_GPU_GIB'])*2**30
x = torch.randn(1024, 1024, device='cuda')
h = x.T@x + torch.eye(1024, device='cuda')
c = torch.cholesky_inverse(torch.linalg.cholesky(h))
assert torch.isfinite(c).all()
print(json.dumps({'status':'passed','research_result':False,'gpu':p.name,
 'memory_GiB':p.total_memory/2**30,'torch':torch.__version__,'cuda':torch.version.cuda}))
PY
python -m pytest -q tests/test_nm_assignment.py tests/test_cluster_scale.py tests/test_dual_ls.py tests/test_gcp_control_scale.py tests/test_bf16_evidence.py \
  > "$WORK/output/tests.log" 2>&1
# Leave ten minutes before the independent Compute Engine hard STOP.
UPTIME_SECONDS=$(cut -d. -f1 /proc/uptime)
BUDGET=$((LIMIT-600-UPTIME_SECONDS))
if (( BUDGET > 11400 )); then BUDGET=11400; fi
if (( BUDGET < 1800 )); then echo 'Setup left less than 30 minutes; stopping.'; exit 3; fi
if [[ "$MODE" == qwen-bf16 ]]; then
  cp "$WORK/source/validation/cluster_scale/GCP_PRECISION_CONTINUATION.md" "$WORK/output/PRECISION_CONTINUATION.md"
  python -u cluster/gcp/run_campaign.py --work "$WORK" --budget-seconds "$BUDGET" --mode qwen-bf16
elif [[ "$MODE" == controls-scale || "$MODE" == controls-larger || "$MODE" == controls-opt-larger ]]; then
  cp "$WORK/source/validation/cluster_scale/GCP_CONTROL_SCALE_PROTOCOL.md" "$WORK/output/CONTROL_SCALE_PROTOCOL.md"
  if [[ "$MODE" == controls-larger || "$MODE" == controls-opt-larger ]]; then
    cp "$WORK/source/validation/cluster_scale/GCP_LARGER_SCALE_PROTOCOL.md" "$WORK/output/LARGER_SCALE_PROTOCOL.md"
    cp "$WORK/source/validation/cluster_scale/GCP_PRECISION_CONTINUATION.md" "$WORK/output/PRECISION_CONTINUATION.md"
  fi
  python -u cluster/gcp/run_campaign.py --work "$WORK" --budget-seconds "$BUDGET" \
    --mode "$MODE" --parent-work "/opt/cc-research/$PARENT"
else
  python -u cluster/gcp/run_campaign.py --work "$WORK" --budget-seconds "$BUDGET"
fi

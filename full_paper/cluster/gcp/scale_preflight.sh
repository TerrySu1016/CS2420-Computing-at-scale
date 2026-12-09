#!/usr/bin/env bash
# Read-only guest inventory before a bounded research run. No model is executed.
set -Eeuo pipefail
OUT=/var/tmp/cc-scale-preflight-20261123
mkdir -p "$OUT"
exec > >(tee "$OUT/preflight.log") 2>&1
systemd-run --unit=cc-scale-preflight-deadline --on-active=30m \
  --timer-property=AccuracySec=1s /usr/bin/systemctl poweroff
date -u +%FT%TZ
df -B1 / /opt/cc-research
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
find /opt/cc-research -maxdepth 3 \( -name pyvenv.cfg -o -name manifest.json \) -type f
du -sh /opt/cc-research/*
python3 - <<'PY'
from pathlib import Path
import hashlib,json,shutil
root=Path('/opt/cc-research')
rows=[]
for path in sorted(root.iterdir()):
    if not path.is_dir(): continue
    data=path/'data'; manifest=data/'manifest.json'
    rows.append(dict(path=str(path),venv_python=(path/'venv/bin/python').is_file(),
        calibration=(data/'calibration_pool.jsonl').is_file(),
        development=(data/'c4_development.jsonl').is_file(),
        manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None,
        hf_home=(path/'huggingface').is_dir()))
out=dict(free_bytes=shutil.disk_usage(root).free,runs=rows)
Path('/var/tmp/cc-scale-preflight-20261123/inventory.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
PY
NAME=$(curl -fsS -H 'Metadata-Flavor: Google' http://metadata.google.internal/computeMetadata/v1/instance/name)
gcloud storage cp "$OUT/inventory.json" \
  "gs://fcsn-report-cc-research-20261121/runs/cc-scale-20261123-preflight/$NAME.json" --quiet
echo 'Preflight ready; no experiment started; guest auto-stop remains armed.'

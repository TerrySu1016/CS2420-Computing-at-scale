#!/usr/bin/env bash
set -Eeuo pipefail
mkdir -p /opt/lc-physical/output
systemd-run --unit=lc-physical-deadline --on-active=115m /usr/bin/systemctl poweroff
python3 - <<'PY'
import json,urllib.request
from pathlib import Path
r=urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token',headers={'Metadata-Flavor':'Google'})
token=json.load(urllib.request.urlopen(r))['access_token']
r=urllib.request.Request('https://storage.googleapis.com/fcsn-report-cc-research-20261121/inputs/lc-20261201/physical-cpu/worker.py',headers={'Authorization':'Bearer '+token})
Path('/opt/lc-physical/worker.py').write_bytes(urllib.request.urlopen(r).read())
PY
systemd-run --unit=lc-physical-worker --property=RuntimeMaxSec=6800 /usr/bin/python3 -u /opt/lc-physical/worker.py

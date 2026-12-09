"""Guest-only handoff: use the occupied 40GB card, preserve its hard deadline.

Run as root through the authenticated SSH channel. Original main-job science
is untouched; a final-job barrier prevents its bootstrap from shutting down
before the explicitly bounded follow-up has backed up its output.
"""
import hashlib,json,os,subprocess,time
from pathlib import Path
BASE=Path('/opt/cc-research/cc-grouping-20261121a')
PARENT=Path('/opt/cc-research/lc-20261201-opt350')
BUCKET='gs://fcsn-report-cc-research-20261121'
WORK=PARENT/'followup';OUT=PARENT/'output/followup13'
WORK.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
campaign=json.loads((PARENT/'output/research/campaign.json').read_text())
assert campaign['status']=='running'
assert not any(j['config']['rho']==.8 and j['config']['method']=='lc' for j in campaign['jobs'])
assert not (WORK/'launched.json').exists()
done=WORK/'done.json'
original=PARENT/'source/validation/lc_20261201/run.py'
before=original.read_bytes()
guard=f'''
# Orchestration-only final-job barrier; installed before this job is launched.
if __name__ == '__main__' and '--model' in sys.argv:
    _model = sys.argv[sys.argv.index('--model')+1]
    _rho = float(sys.argv[sys.argv.index('--rho')+1])
    _method = sys.argv[sys.argv.index('--method')+1]
    if _model == '350m' and _rho == .8 and _method == 'lc':
        _until=time.monotonic()+10000
        while not Path({str(done)!r}).exists() and time.monotonic() < _until:
            time.sleep(15)
        if not Path({str(done)!r}).exists():raise TimeoutError('Bounded follow-up barrier expired')
'''
original.write_bytes(before+guard.encode())
(PARENT/'output/handoff_runner.py').write_bytes(original.read_bytes())
subprocess.run(['gcloud','storage','cp',BUCKET+'/inputs/lc-20261201/source-v3.tar.gz',str(WORK/'source.tar.gz'),'--quiet'],check=True)
subprocess.run(['gcloud','storage','cp',BUCKET+'/inputs/lc-20261201/release-v3.json',str(WORK/'release.json'),'--quiet'],check=True)
release=json.loads((WORK/'release.json').read_text())
assert hashlib.sha256((WORK/'source.tar.gz').read_bytes()).hexdigest()==release['source_sha256']
src=WORK/'source';src.mkdir(exist_ok=True)
subprocess.run(['tar','-xzf',str(WORK/'source.tar.gz'),'-C',str(src)],check=True)
(PARENT/'output/handoff.json').write_text(json.dumps(dict(started_unix=time.time(),
    original_runner_sha256=hashlib.sha256(before).hexdigest(),patched_runner_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
    followup_release=release,note='Two jobs may share the existing A100 40GB. Compression wall times are not isolated benchmarks.'),indent=2))
script=f'''#!/usr/bin/env bash
set -Eeuo pipefail
finish() {{
  code=$?
  trap - EXIT
  printf '{{"exit_code":%s,"finished_unix":%s}}\\n' "$code" "$(date +%s)" > {done}
}}
trap finish EXIT
source {BASE}/venv/bin/activate
export HF_HOME={BASE}/huggingface
cd {src}
cp deployment_source.json {OUT}/deployment_source.json
cp validation/lc_20261201/PROTOCOL.md {OUT}/PROTOCOL.md
mkdir -p {OUT}/cache
gcloud storage rsync {BUCKET}/runs/lc-20261201-opt13/output/research/cache {OUT}/cache --recursive --quiet
python -u validation/lc_20261201/cloud_assets.py --model 1.3b > {OUT}/assets.log 2>&1
python -u validation/lc_20261201/campaign.py --model 1.3b --output {OUT} --seconds 8400
python - <<'PY'
import json
from pathlib import Path
p=Path('{OUT}')
assert json.loads((p/'campaign.json').read_text())['status']=='completed'
PY
# Fixed c=1 ablations use the same preparation, after the frozen main matrix.
python -u validation/lc_20261201/cloud_assets.py --model 350m > {OUT}/assets350.log 2>&1
for seed in 0 1 2; do
  python -u validation/lc_20261201/run.py --model 350m --seed "$seed" --rho .75 --points 1 --fresh-moments --batch-rows 16 --output {PARENT}/output/research > {PARENT}/output/research/fixed_seed${{seed}}.log 2>&1
done
for seed in 0 1 2; do
  python -u validation/lc_20261201/run.py --model 1.3b --seed "$seed" --rho .75 --points 1 --fresh-moments --batch-rows 16 --output {OUT} > {OUT}/fixed_seed${{seed}}.log 2>&1
done
'''
path=WORK/'run.sh';path.write_text(script)
subprocess.run(['systemd-run','--unit=lc-followup-20261201','--property=RuntimeMaxSec=9900',
                '--property=StandardOutput=append:'+str(OUT/'bootstrap.log'),
                '--property=StandardError=append:'+str(OUT/'bootstrap.log'),'/bin/bash',str(path)],check=True)
(WORK/'launched.json').write_text(json.dumps(dict(started_unix=time.time(),release=release)))
print('Follow-up launched; existing VM hard STOP is unchanged.')

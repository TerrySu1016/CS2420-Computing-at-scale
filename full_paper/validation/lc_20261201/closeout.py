"""Finite closeout: collect final resource receipts, audit, and rebuild the paper."""
import json,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201'
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'

def cloud(*args):
    return subprocess.run(['powershell','-NoProfile','-File',GCLOUD,*args,'--project=fcsn-report','--quiet'],
                          check=True,capture_output=True,text=True,timeout=240).stdout

def main():
    deadline=time.monotonic()+7200
    while True:
        states={name:json.loads((OUT/name/'result.json').read_text())['status'] for name in ('column_cost','array_postphysical')}
        assert 'failed' not in states.values(),states
        if all(s=='completed' for s in states.values()):break
        if time.monotonic()>deadline:raise TimeoutError(states)
        time.sleep(20)
    cloud('storage','cp','gs://fcsn-report-cc-research-20261121/runs/lc-20261201-physical/output/status.json',str(OUT/'cpu_physical_status.json'))
    assert json.loads((OUT/'cpu_physical_status.json').read_text())['status']=='completed'
    cloud('storage','cp','gs://fcsn-report-cc-research-20261121/runs/lc-20261201-physical/output/timeout_guard.json',str(OUT/'cpu_timeout_guard.json'))
    assert json.loads((OUT/'cpu_timeout_guard.json').read_text())['status']=='completed'
    until=time.monotonic()+600
    names={'research-a100-opt','research-a100-qwen','research-lc-physical'}
    while True:
        raw=json.loads(cloud('compute','instances','list','--format=json'))
        rows=[{k:r[k] for k in ('name','status','zone','machineType','lastStartTimestamp','lastStopTimestamp') if k in r} for r in raw if r['name'] in names]
        assert {r['name'] for r in rows}==names
        (OUT/'cloud_resources.json').write_text(json.dumps(rows,indent=2)+'\n')
        if all(r['status']=='TERMINATED' for r in rows):break
        if time.monotonic()>until:raise TimeoutError('Waiting for worker poweroff')
        time.sleep(20)
    print('ALL THREE CLOUD INSTANCES STOPPED',flush=True)
    for name in ('audit.py','archive_sources.py'):
        subprocess.run([sys.executable,str(ROOT/'validation/lc_20261201'/name)],cwd=ROOT,check=True,timeout=180)
    assert json.loads((OUT/'completion.json').read_text())['status']=='completed'
    subprocess.run(['powershell','-NoProfile','-File',str(ROOT/'paper/lc_20261201/build.ps1')],cwd=ROOT,check=True,timeout=600)
    (OUT/'closeout.json').write_text(json.dumps({'status':'built_pending_visual_and_release_replay',
        'updated_utc':datetime.now(timezone.utc).isoformat(),'cloud_instances_stopped':sorted(names),
        'new_quality_endpoints':72},indent=2)+'\n')
    print('FINAL BUILD READY FOR VISUAL REVIEW AND RELEASE REPLAY',flush=True)

if __name__=='__main__':main()

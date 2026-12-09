"""Verify cloud CPU results, then hand off the stopped local orchestrator."""
import hashlib,json,subprocess,tarfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/column_cost'
STAGE=ROOT/'.cache/lc-deploy-20261201/hardware128';GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'
OLD_PID=1986

def main():
    until=time.monotonic()+6600
    for fmt in (2,3):
        archive=STAGE/f'r128_f{fmt}.tar.gz'
        while True:
            cmd=['powershell','-NoProfile','-File',GCLOUD,'storage','cp',f'gs://fcsn-report-cc-research-20261121/runs/lc-20261201-seed2/output/hardware128/{archive.name}',str(archive),'--project=fcsn-report','--quiet']
            r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
            if r.returncode==0:break
            if time.monotonic()>until:raise TimeoutError(r.stderr.decode(errors='replace'))
            time.sleep(30)
        with tarfile.open(archive) as tar:
            for member in tar:
                assert member.isfile() and member.name.startswith(f'r128_f{fmt}/') and '..' not in Path(member.name).parts
                p=OUT/member.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(tar.extractfile(member).read())
        receipt=json.loads((OUT/f'r128_f{fmt}/receipt.json').read_text())
        for name,digest in receipt['files'].items():assert hashlib.sha256((OUT/f'r128_f{fmt}'/name).read_bytes()).hexdigest()==digest
        print('IMPORTED HARDWARE',fmt,flush=True)
    with tarfile.open(STAGE/'input.tar.gz') as tar:
        (OUT/'parallel_input_manifest.json').write_bytes(tar.extractfile('hardware_input_manifest.json').read())
    check="""from pathlib import Path
import json
p=Path('/proc/1986')
if not p.exists():print(json.dumps({'parent':False,'running_children':False}))
else:
 assert b'validation/lc_20261201/column_cost.py' in (p/'cmdline').read_bytes()
 assert (p/'stat').read_text().split(') ',1)[1].split()[0] in ('T','t')
 ids=(p/'task/1986/children').read_text().split()
 alive=[i for i in ids if (Path('/proc')/i/'stat').exists() and (Path('/proc')/i/'stat').read_text().split(') ',1)[1].split()[0]!='Z']
 print(json.dumps({'parent':True,'running_children':bool(alive)}))
"""
    while True:
        r=subprocess.run(['wsl','-d','Ubuntu','--','python3','-c',check],capture_output=True,check=True)
        state=json.loads(r.stdout)
        if not state['running_children']:break
        if time.monotonic()>until:raise TimeoutError('Local 128-row control still running')
        time.sleep(20)
    assert (OUT/'r128_f1/stat.json').exists() and (OUT/'r128_f1/mapped.v').exists()
    if state['parent']:subprocess.run(['wsl','-d','Ubuntu','--','kill','-KILL',str(OLD_PID)],check=True)
    subprocess.run(['wsl','-d','Ubuntu','--','bash','-lc','cd /mnt/d/CS2420/Project && python3 -u validation/lc_20261201/resume_columns.py'],cwd=ROOT,check=True,timeout=18000)

if __name__=='__main__':main()

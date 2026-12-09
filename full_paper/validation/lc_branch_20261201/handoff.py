"""Wait for the finite small queue, then reuse that stopped VM for seed 2."""
import json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_branch_20261201'
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'
SSH='C:/Windows/System32/OpenSSH/ssh.exe';SCP='C:/Windows/System32/OpenSSH/scp.exe'
KEY=ROOT/'.cache/lc-deploy-20261201/ssh/worker_ed25519'


def cloud(*args):
    return subprocess.run(['powershell','-NoProfile','-File',GCLOUD,*args,'--project=fcsn-report','--quiet'],
                           capture_output=True,text=True,check=True,timeout=300).stdout


def main():
    deadline=time.monotonic()+7200
    while time.monotonic()<deadline:
        p=OUT/'small/campaign.json'
        if p.exists():
            state=json.loads(p.read_text())
            if state['status']=='failed':raise RuntimeError('Original small queue failed')
            if state['status']=='completed':break
        print('Handoff awaiting completed small-model queue',flush=True);time.sleep(45)
    else:raise TimeoutError('Small queue did not complete')
    while time.monotonic()<deadline:
        info=json.loads(cloud('compute','instances','describe','research-a100-opt','--zone=us-central1-c','--format=json(status)'))
        if info['status']=='TERMINATED':break
        time.sleep(15)
    else:raise TimeoutError('Original worker did not stop')
    print('Small queue complete and VM stopped; starting bounded seed-2 follow-up',flush=True)
    cloud('compute','instances','start','research-a100-opt','--zone=us-central1-c')
    info=json.loads(cloud('compute','instances','describe','research-a100-opt','--zone=us-central1-c','--format=json(networkInterfaces,status)'))
    host='cclc@'+info['networkInterfaces'][0]['accessConfigs'][0]['natIP']
    options=['-i',str(KEY),'-o','BatchMode=yes','-o','HostKeyAlias=34.31.139.82','-o','CheckHostIP=no','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10']
    until=time.monotonic()+300
    while time.monotonic()<until:
        if subprocess.run([SSH,*options,host,'true'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:break
        time.sleep(10)
    else:raise TimeoutError('Follow-up SSH unavailable')
    for name in ('lc_branch_seed2.py','lc_branch_seed2_launch.sh'):
        subprocess.run([SCP,*options,str(ROOT/'cluster/gcp'/name),host+':/tmp/'+name],check=True,timeout=90)
    subprocess.run([SSH,*options,host,'sudo bash /tmp/lc_branch_seed2_launch.sh'],check=True,timeout=90)
    (OUT/'handoff_started.json').write_text(json.dumps(dict(status='launched',instance='research-a100-opt',
        zone='us-central1-c',started_unix=time.time(),jobs=[dict(model='1.3b',seed=2,rho=r) for r in (.75,.875,.9)],
        maximum_worker_seconds=6900),indent=2)+'\n')
    print('DELEGATED SEED-2 QUEUE LAUNCHED',flush=True)


if __name__=='__main__':main()

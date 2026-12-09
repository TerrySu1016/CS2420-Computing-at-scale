"""Use the idle local GPU and verified cloud moments for fixed-scale ablations.

Only immutable completed preparation is copied; completed endpoints are returned
to the cloud queue before its later fixed-scale stage, which skips them by key.
"""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
CACHE=Path(os.environ['LOCALAPPDATA'])/'Temp/lc350-moments-20261201'
REMOTE='/opt/cc-research/lc-20261201-opt350/output/research'
KEY=ROOT/'.cache/lc-deploy-20261201/ssh/worker_ed25519'
SSH=['C:/Windows/System32/OpenSSH/ssh.exe','-i',str(KEY),'-o','BatchMode=yes','cclc@136.71.3.211']
SCP=['C:/Windows/System32/OpenSSH/scp.exe','-i',str(KEY),'-o','BatchMode=yes']

def run(cmd,**kw):return subprocess.run(list(map(str,cmd)),check=True,**kw)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()

def main():
    CACHE.mkdir(parents=True,exist_ok=True);(OUT/'cache').mkdir(exist_ok=True)
    state=dict(status='running',source='Exact completed cloud350 dense moments',seeds=[])
    statepath=OUT/'local350_fixed_campaign.json'
    def save():statepath.write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        for seed in (0,1,2):
            name=f'preparation_350m_seed{seed}';dest=CACHE/name
            item=dict(seed=seed,status='copying',started_unix=time.time());state['seeds'].append(item);save()
            if not (dest/'manifest.json').exists():run(SCP+['-r',f'cclc@136.71.3.211:{REMOTE}/cache/{name}',CACHE],timeout=600)
            meta=json.loads((dest/'manifest.json').read_text());assert meta['status']=='completed'
            for layer in meta['moments'].values():assert sha(dest/layer['file'])==layer['sha256']
            item['moment_manifest_sha256']=sha(dest/'manifest.json')
            link=OUT/'cache'/name
            if not link.exists():
                # Both paths are generated within fixed task-specific directories.
                script=f"New-Item -ItemType Junction -Path '{link}' -Target '{dest}' | Out-Null"
                run(['powershell','-NoProfile','-Command',script])
            assert link.resolve()==dest.resolve()
            item['status']='running';save()
            with (OUT/f'fixed350_seed{seed}.log').open('w') as log:
                run([sys.executable,'-u',ROOT/'validation/lc_20261201/run.py','--model','350m','--seed',seed,
                     '--rho','.75','--points','1','--fresh-moments','--batch-rows','8','--output',OUT],
                    cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=1800)
            name=f'opt350m_lc_r0.75_s{seed}_g1';record=json.loads((OUT/f'{name}.json').read_text());assert record['status']=='completed'
            endpoint=OUT/record['endpoint_file'];assert sha(endpoint)==record['endpoint_sha256']
            # Upload temporary names, verify, then install result JSON last.
            run(SCP+[endpoint,f'cclc@136.71.3.211:/tmp/{name}.pt'],timeout=300)
            run(SCP+[OUT/f'{name}.json',f'cclc@136.71.3.211:/tmp/{name}.json'],timeout=60)
            command=f"sudo cp /tmp/{name}.pt {REMOTE}/endpoints/{name}.pt && sudo cp /tmp/{name}.json {REMOTE}/{name}.json"
            run(SSH+[command],timeout=60)
            item.update(status='completed',finished_unix=time.time(),wt_ppl=record['validation']['ppl'],c4_ppl=record['c4_heldout']['ppl']);save()
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e));raise
    finally:save()

if __name__=='__main__':main()

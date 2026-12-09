"""Two finite disjoint imported-LC queues; back up before powering off."""
import argparse,json,os,subprocess,sys,time,traceback
from pathlib import Path
SRC=Path(__file__).resolve().parents[2];sys.path.insert(0,str(SRC))
from validation.lc_branch_20261201.plans import plans
from validation.lc_20261201.run import save,sha
BUCKET='gs://fcsn-report-cc-research-20261121'
PY='/opt/cc-research/cc-grouping-20261121a/venv/bin/python'
ENV={**os.environ,'HF_HOME':'/opt/cc-research/cc-grouping-20261121a/huggingface'}


def run(cmd,**kw):return subprocess.run(list(map(str,cmd)),check=True,env=ENV,**kw)


def main():
    p=argparse.ArgumentParser();p.add_argument('--shard',choices=['small','large'],required=True);a=p.parse_args()
    work=SRC.parent;out=work/'output';out.mkdir(exist_ok=True)
    remote=BUCKET+'/runs/lc-branch-20261201-'+a.shard+'/output'
    state=dict(status='preparing',shard=a.shard,planned=plans(a.shard),jobs=[],started_unix=time.time())
    save(out/'campaign.json',state);started=time.monotonic()
    try:
        if a.shard=='large':
            # Preserve original immutable results; make writable metadata copies
            # while sharing byte-verified moment tensors on the same disk.
            original=Path('/opt/cc-research/lc-20261201-opt350/output/followup13/cache')
            prep=out/'cache';prep.mkdir(exist_ok=True)
            for seed in (0,1,2):
                source=original/f'preparation_1.3b_seed{seed}';target=prep/source.name;target.mkdir(exist_ok=True)
                (target/'manifest.json').write_bytes((source/'manifest.json').read_bytes())
                for f in source.glob('*.pt'):
                    if not (target/f.name).exists():(target/f.name).symlink_to(f)
            # Copy the existing smaller-model preparation for the other worker.
            run(['gcloud','storage','rsync','/opt/cc-research/lc-20261201-opt350/output/research/cache',
                 BUCKET+'/inputs/lc-branch-20261201/preparation350','--recursive','--quiet'],timeout=900)
            ready=out/'preparation350_ready.json';save(ready,dict(status='ready'))
            run(['gcloud','storage','cp',ready,BUCKET+'/inputs/lc-branch-20261201/preparation350_ready.json','--quiet'])
        else:
            target=SRC/'.cache/proposalc/phase3';target.mkdir(parents=True,exist_ok=True)
            run(['gcloud','storage','rsync',BUCKET+'/runs/lc-20261201-local/historical125',target,'--recursive','--quiet'],timeout=900)
            prep=out/'cache';prep.mkdir(exist_ok=True)
        for model in (['1.3b'] if a.shard=='large' else ['125m','350m']):
            run([PY,'validation/lc_20261201/cloud_assets.py','--model',model],cwd=SRC,timeout=600)
        run([PY,'-m','pip','freeze'],stdout=(out/'environment.txt').open('w'))
        state['status']='running';prepared350=False
        for config in state['planned']:
            remaining=13500-(time.monotonic()-started)
            if remaining<180:raise TimeoutError('Finite campaign limit reached')
            if config['model']=='350m' and not prepared350:
                deadline=time.monotonic()+600
                while subprocess.run(['gcloud','storage','ls',BUCKET+'/inputs/lc-branch-20261201/preparation350_ready.json'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
                    if time.monotonic()>deadline:raise TimeoutError('350M preparation transfer')
                    time.sleep(10)
                run(['gcloud','storage','rsync',BUCKET+'/inputs/lc-branch-20261201/preparation350',prep,'--recursive','--quiet'],timeout=900)
                prepared350=True
            key=f"opt{config['model']}_branch_r{config['rho']:g}_s{config['seed']}_{config['c_method']}{config['points']}"
            entry=dict(config=config,status='running',started_unix=time.time());state['jobs'].append(entry);save(out/'campaign.json',state)
            cmd=[PY,'-u','validation/lc_branch_20261201/run.py','--output',out,'--preparation-root',prep,'--batch-rows','4']
            for k,v in config.items():cmd+=['--'+k.replace('_','-'),str(v)]
            with (out/(key+'.log')).open('w') as log:run(cmd,cwd=SRC,stdout=log,stderr=subprocess.STDOUT,timeout=remaining)
            r=json.loads((out/(key+'.json')).read_text());assert r['status']=='completed'
            assert sha(out/r['endpoint_file'])==r['endpoint_sha256']
            run(['gcloud','storage','cp',out/r['endpoint_file'],remote+'/'+r['endpoint_file'],'--quiet'],timeout=600)
            entry.update(status='completed',finished_unix=time.time());save(out/'campaign.json',state)
            run(['gcloud','storage','rsync',out,remote,'--recursive','--exclude=.*cache/.*|.*endpoints/.*','--quiet'],timeout=300)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        state['finished_unix']=time.time();save(out/'campaign.json',state)
        try:run(['gcloud','storage','rsync',out,remote,'--recursive','--exclude=.*cache/.*|.*endpoints/.*','--quiet'],timeout=600)
        finally:subprocess.run(['systemctl','poweroff'])


if __name__=='__main__':main()

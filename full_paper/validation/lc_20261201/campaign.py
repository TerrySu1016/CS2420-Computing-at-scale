"""Bounded resumable experiment queue, no interpretation-based job selection."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--output',required=True)
    p.add_argument('--seconds',type=int,default=13200);p.add_argument('--worker',default='cloud')
    a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    jobs=[]
    def add(seed,rho,method='lc',points=41,refined=False):
        item=dict(seed=seed,rho=rho,method=method,points=points,refined=refined)
        if item not in jobs:jobs.append(item)
    if a.worker=='local':
        # A100 workers own the larger models. No duplicate active jobs.
        add(0,.75)
        for seed in (1,2):add(seed,.75)
        for seed in (0,1,2):add(seed,.875)
        for points in (11,21,81):add(0,.75,points=points)
        add(0,.75,refined=True)
        for rho in (.95,.90,.85,.80):add(0,rho)
        add(0,.75,method='cc')
    else:
        add(0,1.,'dense')
        # Matched controls are repeated on the cloud's recomputed moments.
        rhos=(.75,.875) if a.model=='350m' else (.90,.875,.75)
        for rho in rhos:
            for seed in (0,1,2):
                for method in ('cc','lc'):add(seed,rho,method)
        if a.model=='350m':
            for rho in (.95,.90,.85,.80):
                for method in ('cc','lc'):add(0,rho,method)
    started=time.monotonic();state=dict(status='running',model=a.model,worker=a.worker,planned=jobs,jobs=[])
    def save():
        t=out/'campaign.tmp';t.write_text(json.dumps(state,indent=2));t.replace(out/'campaign.json')
    save()
    for i,c in enumerate(jobs):
        remaining=a.seconds-(time.monotonic()-started)
        if remaining<180:
            state['status']='time_limit';break
        cmd=[sys.executable,'-u',str(ROOT/'validation/lc_20261201/run.py'),'--model',a.model,'--output',str(out)]
        for key in ('seed','rho','method','points'):cmd += ['--'+key,str(c[key])]
        if c['refined']:cmd+=['--refined']
        if a.worker!='local':cmd+=['--fresh-moments','--batch-rows','16']
        record=dict(config=c,status='running',started_unix=time.time());state['jobs'].append(record);save()
        try:
            with (out/f'job_{i:02d}.log').open('a') as f:
                result=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=remaining)
            record.update(status='completed' if result.returncode==0 else 'failed',exit_code=result.returncode)
        except subprocess.TimeoutExpired:record.update(status='timeout')
        record['finished_unix']=time.time();save()
        print('JOB',a.model,i,record,flush=True)
        if record['status']=='timeout':state['status']='time_limit';break
        if record['status']=='failed':
            # Stop on numerical/environment failures rather than waste quota.
            state['status']='failed';break
    else:state['status']='completed'
    state['elapsed_seconds']=time.monotonic()-started;save()

if __name__=='__main__':main()

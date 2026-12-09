"""Finite second-GPU shard: exact existing preparation and no duplicate jobs."""
import hashlib,json,os,subprocess,time,traceback
from pathlib import Path
BASE=Path('/opt/cc-research/lc-20261201-seed2');SRC=BASE/'source';OUT=BASE/'output/research'
PY='/opt/cc-research/cc-grouping-20261121a/venv/bin/python'
BUCKET='gs://fcsn-report-cc-research-20261121'
REMOTE=BUCKET+'/runs/lc-20261201-seed2/output/research'
ENV={**os.environ,'HF_HOME':'/opt/cc-research/cc-grouping-20261121a/huggingface'}

def run(cmd,**kw):return subprocess.run(list(map(str,cmd)),check=True,env=ENV,**kw)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*2**20),b''):h.update(b)
    return h.hexdigest()
def write(p,obj):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2)+'\n');tmp.replace(p)

def main():
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'endpoints').mkdir(exist_ok=True)
    state={'status':'preparing','jobs':[],'started_unix':time.time()};write(OUT/'shard.json',state)
    try:
        prep=OUT/'cache/preparation_1.3b_seed2';prep.mkdir(parents=True,exist_ok=True)
        run(['gcloud','storage','rsync',BUCKET+'/inputs/lc-20261201/seed2-preparation',prep,'--recursive','--quiet'],timeout=900)
        meta=json.loads((prep/'manifest.json').read_text());assert meta['status']=='completed'
        for r in meta['moments'].values():assert sha(prep/r['file'])==r['sha256']
        run([PY,'validation/lc_20261201/cloud_assets.py','--model','1.3b'],cwd=SRC,timeout=900)
        plans=[(.75,'cc',41),(.75,'lc',41),(.875,'cc',41),(.875,'lc',41),(.9,'lc',41),(.75,'lc',1)]
        state['status']='running'
        for rho,method,points in plans:
            if rho==.9:
                # The original card completed this control; fetch its exact fit.
                name='opt1.3b_cc_r0.9_s2_g41'
                run(['gcloud','storage','cp',BUCKET+'/inputs/lc-20261201/seed2-cc90/'+name+'.json',OUT/(name+'.json'),'--quiet'],timeout=120)
                r=json.loads((OUT/(name+'.json')).read_text());assert r['status']=='completed'
                run(['gcloud','storage','cp',BUCKET+'/inputs/lc-20261201/seed2-cc90/'+name+'.pt',OUT/'endpoints'/(name+'.pt'),'--quiet'],timeout=300)
                assert sha(OUT/'endpoints'/(name+'.pt'))==r['endpoint_sha256']
            name=f'opt1.3b_{method}_r{rho:g}_s2_g{points}'
            entry={'name':name,'status':'running','started_unix':time.time()};state['jobs'].append(entry);write(OUT/'shard.json',state)
            with (OUT/(name+'.log')).open('w') as log:
                run([PY,'-u','validation/lc_20261201/run.py','--model','1.3b','--seed','2','--rho',rho,'--method',method,
                     '--points',points,'--fresh-moments','--batch-rows','16','--output',OUT],cwd=SRC,stdout=log,stderr=subprocess.STDOUT,timeout=5400)
            r=json.loads((OUT/(name+'.json')).read_text());assert r['status']=='completed'
            assert sha(OUT/r['endpoint_file'])==r['endpoint_sha256']
            run(['gcloud','storage','cp',OUT/r['endpoint_file'],REMOTE+'/endpoints/'+name+'.pt','--quiet'],timeout=600)
            # Publishing JSON last is the importer's completed-payload signal.
            run(['gcloud','storage','cp',OUT/(name+'.json'),REMOTE+'/'+name+'.json','--quiet'],timeout=120)
            entry.update(status='completed',finished_unix=time.time());write(OUT/'shard.json',state)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        state['finished_unix']=time.time();write(OUT/'shard.json',state)
        try:run(['gcloud','storage','rsync',BASE/'output',BUCKET+'/runs/lc-20261201-seed2/output','--recursive','--exclude=.*cache/.*','--quiet'],timeout=600)
        finally:subprocess.run(['systemctl','poweroff'])

if __name__=='__main__':main()

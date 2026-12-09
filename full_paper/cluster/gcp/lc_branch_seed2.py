"""Reuse the finished small-worker card for exactly three delegated 1.3B fits."""
import json,os,subprocess,sys,time,traceback
from pathlib import Path
SRC=Path(__file__).resolve().parents[2];sys.path.insert(0,str(SRC))
from validation.lc_20261201.run import save,sha
WORK=SRC.parent;OUT=WORK/'output'
PY='/opt/cc-research/cc-grouping-20261121a/venv/bin/python'
REMOTE='gs://fcsn-report-cc-research-20261121/runs/lc-branch-20261201-seed2/output'
ENV={**os.environ,'HF_HOME':'/opt/cc-research/cc-grouping-20261121a/huggingface'}


def run(cmd,**kw):return subprocess.run(list(map(str,cmd)),check=True,env=ENV,**kw)


def main():
    OUT.mkdir(exist_ok=True);state=dict(status='preparing',jobs=[],started_unix=time.time());save(OUT/'campaign.json',state)
    try:
        source=Path('/opt/cc-research/lc-20261201-seed2/output/research/cache/preparation_1.3b_seed2')
        target=OUT/'cache'/source.name;target.mkdir(parents=True,exist_ok=True)
        (target/'manifest.json').write_bytes((source/'manifest.json').read_bytes())
        for p in source.glob('*.pt'):
            if not (target/p.name).exists():(target/p.name).symlink_to(p)
        run([PY,'validation/lc_20261201/cloud_assets.py','--model','1.3b'],cwd=SRC,timeout=600)
        state['status']='running'
        for rho in (.75,.875,.9):
            name=f'opt1.3b_branch_r{rho:g}_s2_grid41';entry=dict(name=name,status='running');state['jobs'].append(entry);save(OUT/'campaign.json',state)
            with (OUT/(name+'.log')).open('w') as log:
                run([PY,'-u','validation/lc_branch_20261201/run.py','--model','1.3b','--seed','2','--rho',rho,
                     '--output',OUT,'--preparation-root',OUT/'cache','--batch-rows','4'],cwd=SRC,stdout=log,stderr=subprocess.STDOUT,timeout=3000)
            p=OUT/(name+'.json');r=json.loads(p.read_text());assert r['status']=='completed'
            assert sha(OUT/r['endpoint_file'])==r['endpoint_sha256']
            run(['gcloud','storage','cp',OUT/r['endpoint_file'],REMOTE+'/'+r['endpoint_file'],'--quiet'],timeout=600)
            run(['gcloud','storage','rsync',OUT/'sources',REMOTE+'/sources','--recursive','--quiet'],timeout=180)
            run(['gcloud','storage','cp',p,REMOTE+'/'+p.name,'--quiet'],timeout=120)
            entry['status']='completed';save(OUT/'campaign.json',state)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        state['finished_unix']=time.time();save(OUT/'campaign.json',state)
        try:run(['gcloud','storage','rsync',OUT,REMOTE,'--recursive','--exclude=.*cache/.*|.*endpoints/.*','--quiet'],timeout=600)
        finally:subprocess.run(['systemctl','poweroff'])


if __name__=='__main__':main()

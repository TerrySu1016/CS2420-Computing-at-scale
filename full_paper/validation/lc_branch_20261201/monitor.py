"""Finite metadata collection and numerical closeout; no new experiment jobs."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_branch_20261201'


def run(name):
    with (OUT/(name.replace('.py','')+'_replay.log')).open('w') as log:
        subprocess.run([sys.executable,str(ROOT/'validation/lc_branch_20261201'/name)],cwd=ROOT,
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)


def main():
    deadline=time.monotonic()+13500;prior=-1
    while time.monotonic()<deadline:
        start=time.monotonic();run('collect.py')
        for shard in ('small','large'):
            p=OUT/shard/'campaign.json'
            if p.exists() and json.loads(p.read_text())['status']=='failed':raise RuntimeError('Cloud shard failed: '+shard)
        count=sum(json.loads(p.read_text()).get('status')=='completed' for p in OUT.glob('*/opt*.json') if p.parent.name in ('small','large'))
        if count!=prior:
            run('summarize.py');prior=count
        tasks=sum(json.loads(p.read_text()).get('status')=='completed' for p in (OUT/'downstream').glob('opt*.json'))
        print(json.dumps({'completed_configurations':count,'planned':34,'downstream_endpoints':tasks,'unix':time.time()}),flush=True)
        if count==34 and tasks==2:
            run('summarize_tasks.py');run('summarize.py');run('audit.py');run('build_paper.py')
            print('NUMERICAL CLOSEOUT AND PAPER BUILD COMPLETE; PDF VISUAL REVIEW REQUIRED',flush=True);return
        time.sleep(max(1,60-(time.monotonic()-start)))
    raise TimeoutError('Finite collection deadline reached')


if __name__=='__main__':main()

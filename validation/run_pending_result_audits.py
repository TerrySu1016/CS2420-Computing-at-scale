"""Run CPU audits only after their complete prerequisite families finish."""
import argparse,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--suite',choices=['hardware','opt350'],required=True)
args=parser.parse_args()
def read_ready(path):
    if not path.exists():return False
    try:r=json.loads(path.read_text())
    except json.JSONDecodeError:return False
    if r['status'].endswith('failed'):raise RuntimeError('Inspect prerequisite failure: '+str(path))
    return r['status']=='completed'
while True:
    if args.suite=='hardware':
        ready=all(read_ready(ROOT/f'validation/results/connected_predecode_hold/k{k}_a{a}/record.json') for k in [4,8] for a in [1,2])
    else:
        p=ROOT/'validation/results/opt350_batch_transfer.jsonl'
        ready=False
        if p.exists():
            try:rows=list(map(json.loads,p.read_text().splitlines()))
            except json.JSONDecodeError:rows=[]
            if any(r['status']=='failed' for r in rows):raise RuntimeError('Inspect batch transfer failure')
            ready=len(rows)==3 and all(r['status']=='completed' for r in rows)
    if ready:break
    time.sleep(20)
jobs=['validation/summarize_implementation_frontier.py'] if args.suite=='hardware' else [
    'validation/summarize_opt350_extended_quality.py','validation/run_opt350_extended_schedule.py']
directory=ROOT/'validation/logs/pending_audits';directory.mkdir(exist_ok=True)
for job in jobs:
    log=directory/(Path(job).stem+'.log')
    if log.exists():raise RuntimeError('Preserve audit log '+str(log))
    with log.open('w',encoding='utf8') as stream:
        r=subprocess.run([sys.executable,'-X','utf8','-u',job],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError('Inspect audit failure '+job)
    print('AUDIT COMPLETED',job,flush=True)

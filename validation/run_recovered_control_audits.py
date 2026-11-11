"""Wait for complete ledgers, then audit without running new model evaluations."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def complete(name,count):
    p=ROOT/f'validation/results/{name}.jsonl'
    if not p.exists():return False
    raw=list(map(json.loads,p.read_text().splitlines()))
    if any(r['status']=='failed' for r in raw):raise RuntimeError('Inspect failed '+name)
    return sum(r['status']=='completed' for r in raw)==count


def audit(suite):
    path=ROOT/f'validation/logs/{suite}_strong_controls_audit.log'
    if path.exists():raise RuntimeError('Preserve audit log')
    with path.open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u','validation/summarize_recovered_controls.py',
            '--suite',suite],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect audit failure '+suite)
    print('CONTROL SUMMARY COMPLETE',suite,flush=True)


while not (complete('teacher_recovery',4) and complete('head_recovery',1) and complete('slice_recovery',1)):
    time.sleep(20)
audit('teacher')
while True:
    branch=ROOT/'validation/results/context_control_branch.json'
    if branch.exists():
        result=json.loads(branch.read_text())
        if result['status']=='not_triggered':
            print('CONTEXT AUDIT NOT REQUIRED: NO PROMOTED PILOT',flush=True);break
        if result['status']=='completed':
            assert complete('context_controls',4);audit('context');break
    complete('context_recovery',2);complete('context_controls',4)
    time.sleep(20)

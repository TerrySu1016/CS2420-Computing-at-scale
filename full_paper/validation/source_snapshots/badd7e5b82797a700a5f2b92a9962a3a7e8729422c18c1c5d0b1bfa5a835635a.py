"""Conditional GPU continuation; no control is launched after a failed pilot."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
decision_path=ROOT/'validation/results/context_recovery_summary.json'
while not decision_path.exists():
    p=ROOT/'validation/results/context_recovery.jsonl'
    if p.exists() and any(r['status']=='failed' for r in map(json.loads,p.read_text().splitlines())):
        raise RuntimeError('Inspect failed pilot before continuing')
    time.sleep(20)
decision=json.loads(decision_path.read_text());assert decision['status']=='audited'
selected=decision['selected_for_equal_control_branch']
out=ROOT/'validation/results/context_control_branch.json'
if out.exists():raise RuntimeError('Preserve branch decision')
if selected is None:
    out.write_text(json.dumps({'status':'not_triggered','reason':'Neither context pilot passes both +10% development gates.'},indent=2)+'\n')
    print('CONTEXT CONTROL BRANCH NOT TRIGGERED',flush=True)
else:
    logs=ROOT/'validation/logs/context_controls';logs.mkdir()
    jobs=[('freeze',['validation/prepare_context_controls.py'])]
    jobs += [(mode,['validation/run_context_controls.py','--context',str(selected['context']),'--updates',str(selected['updates']),'--mode',mode])
        for mode in ['graph_fine','graph_kl','graph_heads','slice512']]
    for name,args in jobs:
        with (logs/f'{name}.log').open('w',encoding='utf8') as stream:
            p=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        if p.returncode:raise RuntimeError('Inspect failed context control '+name)
        print('CONTEXT CONTROL STAGE DONE',name,flush=True)
    out.write_text(json.dumps({'status':'completed','selected_context':selected['context'],'updates':selected['updates'],
        'controls':['graph_fine','graph_kl','graph_heads','slice512'],'audit_pending':True},indent=2)+'\n')

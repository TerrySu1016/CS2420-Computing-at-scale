"""Compact read-only status for the long, serialized numerical queue."""
import json,re
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def obj(path):return json.loads(path.read_text()) if path.exists() else {}
status={'utc':datetime.now(timezone.utc).isoformat(),'directions':{}}
for d in [*'abcd','c4','c_cost','c_kl']:
    p=ROOT/f'validation/results/direction_{d}.jsonl'
    rows=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
    latest={json.dumps(r['config'],sort_keys=True):r for r in rows}
    status['directions'][d]={'completed':sum(r['status']=='completed' for r in latest.values()),
        'infeasible':sum(r['status']=='infeasible' for r in latest.values()),
        'failed':sum(r['status']=='failed' for r in latest.values())}
    if d!='a':
        status['directions'][d]['quality']=[{'config':r['config'],'wt':r.get('after',r).get('validation',{}).get('ppl'),
            'c4':r.get('after',r).get('c4_heldout',{}).get('ppl')} for r in latest.values() if r['status']=='completed' and (d!='b' or r['config']['recipe']!='prepare')]
directory=ROOT/'.cache/proposalc/directions_opt13_batched/seed0'
meta=obj(directory/'manifest.json');sens=obj(directory/'sensitivity.json')
status['b_preparation']={'calibrated_layers':len(meta.get('layers',[])),'calibration_complete':meta.get('complete',False),
    'graph_sensitivities':len(sens.get('graph',{})),'cc_sensitivities':len(sens.get('cc',{})),'sensitivity_complete':sens.get('complete',False)}
status['recovery_steps']={}
for mode in ['graph','cc','hybrid']:
    p=ROOT/f'validation/logs/directions_cd/c_{mode}.log'
    matches=re.findall(r'RECOVERY '+mode+r' (\d+) loss',p.read_text(errors='replace')[-12000:]) if p.exists() else []
    status['recovery_steps'][mode]=int(matches[-1]) if matches else None
candidates=obj(ROOT/'.cache/proposalc/direction_d/candidates_seed0.json')
status['recovery4_steps']={}
for mode in ['graph','cc','hybrid']:
    p=ROOT/f'validation/logs/direction_c4/{mode}.log'
    matches=re.findall(r'RECOVERY4 '+mode+r' (\d+) loss',p.read_text(errors='replace')[-16000:]) if p.exists() else []
    status['recovery4_steps'][mode]=int(matches[-1]) if matches else None
status['d_candidate_layers']=len(candidates.get('lists',[]))
p=ROOT/'validation/results/direction_d_fine_graph.jsonl'
fine=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
status['d_fine_graph_completed']=sum(r['status']=='completed' for r in fine)
status['hardware']={}
for family in ['shared_selection_hw','predecode_control_hw']:
    cases={}
    for out in (ROOT/'validation/results'/family).glob('a*_k*'):
        rec=obj(out/'record.json')
        if rec:cases[out.name]=rec['status']
        else:cases[out.name]='gate_compile' if (out/'gate_compile.log').exists() else 'synthesis' if (out/'synth.log').exists() else 'rtl'
    status['hardware'][family]=cases
print(json.dumps(status))

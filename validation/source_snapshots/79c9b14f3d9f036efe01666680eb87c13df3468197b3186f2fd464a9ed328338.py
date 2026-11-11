"""Freeze the four controls only after the pilot's predeclared selection."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

dest=ROOT/'validation/context_control_launch.json'
if dest.exists():raise RuntimeError('Preserve control launch')
decision_path=ROOT/'validation/results/context_recovery_summary.json'
decision=json.loads(decision_path.read_text());assert decision['status']=='audited'
selected=decision['selected_for_equal_control_branch'];assert selected is not None
assert selected['quality_gate_pass'] and not decision['confirmation_opened']
pilot=json.loads((ROOT/'validation/context_recovery_launch.json').read_text())
head=json.loads((ROOT/'validation/head_recovery_launch.json').read_text())
sliced=json.loads((ROOT/'validation/slice_recovery_launch.json').read_text())
sources={};assets={}
for launch in [pilot,head,sliced]:
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    sources.update(launch['source_sha256']);assets.update(launch['asset_sha256'])
teacher_path=ROOT/'validation/results/teacher_recovery.jsonl'
teacher=[r for r in map(json.loads,teacher_path.read_text().splitlines()) if r['status']=='completed']
initial={r['config']['mode']:r['before'] for r in teacher if r['config']['mode'].startswith('graph')}
assert set(initial)=={'graph_fine','graph_kl'}
initial['graph_heads']=head['head_parent']['after'];initial['slice512']=sliced['slice_parent']['after']
files=['validation/run_context_controls.py','validation/prepare_context_controls.py','validation/CONTEXT_CONTROL_PROTOCOL.md',
    'validation/run_context_control_queue.py','tests/test_context_control_loop.py']
sources.update(snapshot([ROOT/p for p in files]))
for p in [decision_path,teacher_path,ROOT/'validation/context_recovery_launch.json',
          ROOT/'validation/head_recovery_launch.json',ROOT/'validation/slice_recovery_launch.json']:
    assets[str(p.relative_to(ROOT))]=digest(p)
record={**pilot,'created_utc':datetime.now(timezone.utc).isoformat(),'selected_pilot':selected,
    'plans':[{'mode':m,'context':selected['context'],'objective':'kl','updates':selected['updates']} for m in
        ['graph_fine','graph_kl','graph_heads','slice512']],
    'head_parent':head['head_parent'],'slice_parent':sliced['slice_parent'],'initial_quality':initial,
    'source_sha256':sources,'asset_sha256':assets,'confirmation_opened':False}
dest.write_text(json.dumps(record,indent=2)+'\n');print('CONTEXT CONTROLS FROZEN',digest(dest),flush=True)

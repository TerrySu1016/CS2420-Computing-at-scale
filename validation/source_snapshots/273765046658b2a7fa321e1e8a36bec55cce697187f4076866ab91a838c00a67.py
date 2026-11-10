"""The large-model no-op fast path preserves actual parameter/module identity."""
import json,sys
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.run_direction_b import compact_if_needed

torch.manual_seed(242067)
a=torch.nn.Linear(4,8);b=torch.nn.Linear(8,4);groups=[[0,1],[2,3],[4,5],[6,7]]
keep=torch.zeros((4,8),dtype=torch.bool);keep[::2,::2]=True;keep[1::2,1::2]=True
with torch.no_grad():b.weight.mul_(keep)
block=SimpleNamespace(fc1=a,fc2=b,activation_fn=torch.relu)
before_a=a.weight.detach().clone();before_b=b.weight.detach().clone()
record=compact_if_needed(block,groups,keep)
assert record['identity_noop'] and block.fc1 is a and block.fc2 is b
assert torch.equal(a.weight,before_a) and torch.equal(b.weight,before_b)
try:compact_if_needed(block,[[0,1],[0,3],[4,5],[6,7]],keep)
except AssertionError:pass
else:raise AssertionError('Malformed partition accepted')
report={'passed':True,'identity_path_unchanged':True,'invalid_partition_rejected':True}
(ROOT/'validation/results/identity_compaction_unit.json').write_text(json.dumps(report));print(report)

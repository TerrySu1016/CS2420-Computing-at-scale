"""Adapt only topology/assets; use the identical common KL training engine."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation import run_teacher_recovery as engine
from validation.slice_endpoints import restore_slice_state
from validation.prepare_phase3 import digest


@torch.no_grad()
def build(model,mode,launch):
    assert mode=='slice512';parent=launch['slice_parent'];path=ROOT/parent['endpoint_path']
    assert digest(path)==parent['endpoint_sha256']
    saved=torch.load(path,map_location='cpu',weights_only=True)
    restore_slice_state(model,saved['state_dict'],512)
    masks={n:torch.ones_like(p,dtype=torch.bool) for n,p in model.named_parameters()
           if n.startswith('model.decoder.layers.') and p.ndim==2}
    assert sum(n.endswith('_shortcut_Q') for n in masks)==24
    return masks,[{'upstream_topology_restored':True,'parent_sha256':parent['endpoint_sha256']}],parent['hardware']


if __name__=='__main__':
    engine.build=build;engine.LAUNCH=ROOT/'validation/slice_recovery_launch.json'
    engine.LEDGER=ROOT/'validation/results/slice_recovery.jsonl';engine.main()

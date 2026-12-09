"""Run the unchanged teacher recovery engine on a compact head/FFN endpoint."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.recovery_endpoints import restore_decoder_state
from validation import run_teacher_recovery as engine


@torch.no_grad()
def build(model,mode,launch):
    assert mode=='graph_heads'
    parent=launch['head_parent']
    path=ROOT/parent['endpoint_path']
    assert digest(path)==parent['endpoint_sha256']
    state=torch.load(path,map_location='cpu',weights_only=True)
    shapes=restore_decoder_state(model,state['decoder_state'])
    assert shapes['heads_per_block']==parent['hardware']['heads_per_block']
    masks={f'model.decoder.layers.{i}.{n}.weight':torch.ones_like(m.weight,dtype=torch.bool)
           for i,b in enumerate(model.model.decoder.layers)
           for n,m in b.named_modules() if isinstance(m,torch.nn.Linear)}
    return masks,[{'restored_topology':shapes,'parent_sha256':parent['endpoint_sha256']}],parent['hardware']


if __name__=='__main__':
    engine.build=build
    engine.LAUNCH=ROOT/'validation/head_recovery_launch.json'
    engine.LEDGER=ROOT/'validation/results/head_recovery.jsonl'
    engine.main()

"""Actual FC2 weights across column tiles, with counted partial-sum ports."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.tiled_weight_stationary import execute_matrix
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/results/tiled_array_execution.json'
if out.exists():raise RuntimeError('Preserve execution checks')
torch.set_num_threads(2)
p=json.loads((ROOT/'validation/cheap_recovery_launch.json').read_text())['parent']
assert digest(ROOT/p['endpoint_path'])==p['endpoint_sha256']
item=torch.load(ROOT/p['endpoint_path'],map_location='cpu',weights_only=True)['0.fc2']
dense_path=ROOT/'.cache/proposalc/opt-125m/pytorch_model.bin'
bias=torch.load(dense_path,map_location='cpu',weights_only=True)['model.decoder.layers.0.fc2.bias'].half().numpy()
checks=[]
for rows,tokens,row_tile,column_tile,bw,partial_ports in [(136,4,128,128,128,128),(16,129,8,64,64,4)]:
    w=item['weights'][:rows].numpy();keep=item['keep'][:rows].numpy();groups=item['groups']
    x=np.random.default_rng(242115).normal(size=(tokens,w.shape[1])).astype(np.float16)
    expected=x.astype(np.float64)@w.astype(np.float64).T+bias[:rows].astype(np.float64)
    for dtype in [np.float64,np.float32]:
        actual,records=execute_matrix(w,keep,groups,x,bias[:rows],row_tile,column_tile,bw,partial_ports,dtype)
        absolute=float(np.max(np.abs(actual-expected)))
        relative=float(np.linalg.norm(actual-expected)/np.linalg.norm(expected))
        assert relative < (1e-12 if dtype==np.float64 else 1e-5)
        assert absolute < (1e-10 if dtype==np.float64 else 1e-3)
        checks.append({'shape':list(w.shape),'tokens':tokens,'row_tile':row_tile,'column_tile':column_tile,
                       'input_ports':bw,'partial_ports':partial_ports,'accumulator_dtype':np.dtype(dtype).name,
                       'max_abs_error':absolute,'relative_l2_error':relative,'tiles':len(records),
                       'partial_sum_reads':sum(r['partial_sum_reads'] for r in records),
                       'partial_sum_writes':sum(r['partial_sum_writes'] for r in records),
                       'compute_cycles':sum(r['cycles'] for r in records),
                       'peak_partial_reads':max(r['peak_partial_reads'] for r in records),
                       'peak_partial_writes':max(r['peak_partial_writes'] for r in records)})
        print('TILED ARRAY PASS',checks[-1],flush=True)
report={'status':'passed','parent_endpoint_sha256':p['endpoint_sha256'],'checks':checks,
        'source_sha256':snapshot([Path(__file__),ROOT/'hardware/tiled_weight_stationary.py',
                                  ROOT/'hardware/weight_stationary_schedule.py',ROOT/'tests/test_tiled_weight_stationary.py']),
        'scope':'Clocked full-input-width FC2 submatrices, bias and inter-tile partial-sum transfer; ideal independently banked ports.',
        'unmeasured':['SRAM implementation/area','bank conflicts','physical clock/timing','nonlinear operations','whole-model latency']}
out.write_text(json.dumps(report,indent=2)+'\n')
